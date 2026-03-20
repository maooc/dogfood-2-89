#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
主窗口模块 - 实验数据分析系统
"""
import os
import sys
from typing import Optional, Dict, List, Any
from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                               QTabWidget, QStatusBar, QMenuBar, QMenu, QToolBar,
                               QProgressBar, QLabel, QMessageBox, QFileDialog,
                               QSplitter, QApplication)
from PySide6.QtCore import Qt, Signal, Slot, QSize, QThread, QTimer
from PySide6.QtGui import QAction, QIcon, QCloseEvent

# 导入自定义部件
from app.widgets.import_widget import ImportWidget
from app.widgets.processing_widget import ProcessingWidget
from app.widgets.chart_widget import ChartWidget
from app.widgets.analysis_report_widget import AnalysisReportWidget

# 导入核心模块
from app.core.data_importer import DataImporter
from app.core.data_processor import DataProcessor

class MainWindow(QMainWindow):
    """主窗口类"""
    
    # 信号
    data_loaded = Signal(object)  # 数据加载完成信号
    data_processed = Signal(object)  # 数据处理完成信号
    
    def __init__(self):
        super().__init__()
        self._current_data: Optional[Any] = None
        self._processed_data: Optional[Any] = None
        self._data_importer = DataImporter()
        self._data_processor = DataProcessor()
        self._setup_ui()
        self._setup_menubar()
        self._setup_toolbar()
        self._setup_statusbar()
        self._connect_signals()
        self.setWindowTitle("实验数据分析系统")
        self.resize(1400, 900)
    
    def _setup_ui(self):
        """设置UI界面"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # 创建标签页
        self.tab_widget = QTabWidget()
        self.tab_widget.setTabPosition(QTabWidget.North)
        
        # 1. 数据导入标签页
        self.import_widget = ImportWidget()
        self.tab_widget.addTab(self.import_widget, "📁 数据导入")
        
        # 2. 数据处理标签页
        self.processing_widget = ProcessingWidget()
        self.tab_widget.addTab(self.processing_widget, "⚙️ 数据处理")
        
        # 3. 图表展示标签页
        self.chart_widget = ChartWidget()
        self.tab_widget.addTab(self.chart_widget, "📈 图表展示")
        
        # 4. 分析报告标签页 - 关联图表部件实现区间同步
        self.analysis_widget = AnalysisReportWidget()
        self.analysis_widget.set_chart_widget(self.chart_widget)
        self.tab_widget.addTab(self.analysis_widget, "📊 分析报告")
        
        main_layout.addWidget(self.tab_widget)
    
    def _setup_menubar(self):
        """设置菜单栏"""
        menubar = self.menuBar()
        
        # 文件菜单
        file_menu = menubar.addMenu("文件")
        
        # 导入数据
        import_action = QAction("导入数据...", self)
        import_action.setShortcut("Ctrl+I")
        import_action.triggered.connect(self._import_data)
        file_menu.addAction(import_action)
        
        file_menu.addSeparator()
        
        # 保存处理后的数据
        save_action = QAction("保存数据...", self)
        save_action.setShortcut("Ctrl+S")
        save_action.triggered.connect(self._save_data)
        file_menu.addAction(save_action)
        
        file_menu.addSeparator()
        
        # 退出
        exit_action = QAction("退出", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        # 视图菜单
        view_menu = menubar.addMenu("视图")
        
        # 全屏切换
        fullscreen_action = QAction("全屏切换", self)
        fullscreen_action.setShortcut("F11")
        fullscreen_action.triggered.connect(self._toggle_fullscreen)
        view_menu.addAction(fullscreen_action)
        
        # 帮助菜单
        help_menu = menubar.addMenu("帮助")
        
        # 关于
        about_action = QAction("关于", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)
    
    def _setup_toolbar(self):
        """设置工具栏"""
        toolbar = QToolBar("主工具栏")
        toolbar.setIconSize(QSize(24, 24))
        toolbar.setMovable(False)
        self.addToolBar(toolbar)
        
        # 导入按钮
        import_action = QAction("导入数据", self)
        import_action.triggered.connect(self._import_data)
        toolbar.addAction(import_action)
        
        toolbar.addSeparator()
        
        # 切换标签页按钮
        self.prev_tab_action = QAction("上一页", self)
        self.prev_tab_action.triggered.connect(self._prev_tab)
        toolbar.addAction(self.prev_tab_action)
        
        self.next_tab_action = QAction("下一页", self)
        self.next_tab_action.triggered.connect(self._next_tab)
        toolbar.addAction(self.next_tab_action)
        
        toolbar.addSeparator()
        
        # 快速处理按钮
        quick_process_action = QAction("快速处理", self)
        quick_process_action.triggered.connect(self._quick_process)
        toolbar.addAction(quick_process_action)
        
        toolbar.addSeparator()
        
        # 导出报告按钮
        export_report_action = QAction("导出报告", self)
        export_report_action.triggered.connect(self._export_report)
        toolbar.addAction(export_report_action)
    
    def _setup_statusbar(self):
        """设置状态栏"""
        self.statusbar = QStatusBar()
        self.setStatusBar(self.statusbar)
        
        # 数据状态标签
        self.data_status_label = QLabel("就绪")
        self.statusbar.addWidget(self.data_status_label)
        
        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.statusbar.addPermanentWidget(self.progress_bar)
        
        # 内存使用标签
        self.memory_label = QLabel("内存: 0 MB")
        self.statusbar.addPermanentWidget(self.memory_label)
    
    def _connect_signals(self):
        """连接信号"""
        # 数据导入完成
        self.import_widget.import_finished.connect(self._on_import_finished)
        self.import_widget.import_progress.connect(self._on_import_progress)
        self.import_widget.import_error.connect(self._on_import_error)
        
        # 数据处理完成
        self.processing_widget.processing_finished.connect(self._on_processing_finished)
        self.processing_widget.processing_progress.connect(self._on_processing_progress)
        self.processing_widget.processing_error.connect(self._on_processing_error)
        
        # 报告导出信号
        self.analysis_widget.export_started.connect(self._on_export_started)
        self.analysis_widget.export_finished.connect(self._on_export_finished)
        self.analysis_widget.export_progress.connect(self._on_export_progress)
        self.analysis_widget.export_error.connect(self._on_export_error)
        
        # 标签页切换
        self.tab_widget.currentChanged.connect(self._on_tab_changed)
    
    @Slot()
    def _import_data(self):
        """导入数据"""
        self.tab_widget.setCurrentIndex(0)
        self.import_widget.start_import()
    
    @Slot(object)
    def _on_import_finished(self, data):
        """数据导入完成处理"""
        self._current_data = data
        self.data_loaded.emit(data)
        
        # 更新数据处理部件
        self.processing_widget.set_data(data)
        
        # 更新状态
        row_count = len(data) if data is not None else 0
        col_count = len(data.columns) if data is not None else 0
        self.data_status_label.setText(f"已导入: {row_count:,} 行 × {col_count} 列")
        
        # 计算内存使用
        if data is not None:
            memory_usage = data.memory_usage(deep=True).sum() / (1024 * 1024)
            self.memory_label.setText(f"内存: {memory_usage:.2f} MB")
        
        # 自动切换到数据处理标签
        QTimer.singleShot(500, lambda: self.tab_widget.setCurrentIndex(1))
        
        QMessageBox.information(self, "成功", f"数据导入完成！\n共 {row_count:,} 行 × {col_count} 列")
    
    @Slot(int)
    def _on_import_progress(self, progress):
        """导入进度更新"""
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(progress)
        if progress >= 100:
            QTimer.singleShot(1000, lambda: self.progress_bar.setVisible(False))
    
    @Slot(str)
    def _on_import_error(self, error):
        """导入错误处理"""
        self.progress_bar.setVisible(False)
        QMessageBox.critical(self, "导入错误", f"数据导入失败：\n{error}")
    
    @Slot(object)
    def _on_processing_finished(self, processed_data):
        """数据处理完成处理"""
        self._processed_data = processed_data
        self.data_processed.emit(processed_data)
        
        # 更新图表部件
        self.chart_widget.set_data(processed_data)
        
        # 更新分析报告部件
        self.analysis_widget.set_data(processed_data)
        
        # 更新状态
        row_count = len(processed_data) if processed_data is not None else 0
        self.data_status_label.setText(f"处理完成: {row_count:,} 行")
        
        # 自动切换到图表展示标签
        QTimer.singleShot(500, lambda: self.tab_widget.setCurrentIndex(2))
        
        QMessageBox.information(self, "成功", f"数据处理完成！\n共 {row_count:,} 行")
    
    @Slot(int)
    def _on_processing_progress(self, progress):
        """处理进度更新"""
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(progress)
        if progress >= 100:
            QTimer.singleShot(1000, lambda: self.progress_bar.setVisible(False))
    
    @Slot(str)
    def _on_processing_error(self, error):
        """处理错误处理"""
        self.progress_bar.setVisible(False)
        QMessageBox.critical(self, "处理错误", f"数据处理失败：\n{error}")
    
    @Slot()
    def _on_export_started(self):
        """导出开始"""
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.data_status_label.setText("正在导出报告...")
    
    @Slot(str)
    def _on_export_finished(self, path):
        """导出完成"""
        self.progress_bar.setValue(100)
        self.data_status_label.setText(f"报告已导出: {os.path.basename(path)}")
        QTimer.singleShot(2000, lambda: self.progress_bar.setVisible(False))
    
    @Slot(int)
    def _on_export_progress(self, progress):
        """导出进度更新"""
        self.progress_bar.setValue(progress)
    
    @Slot(str)
    def _on_export_error(self, error):
        """导出错误"""
        self.progress_bar.setVisible(False)
        self.data_status_label.setText("导出失败")
    
    @Slot(int)
    def _on_tab_changed(self, index):
        """标签页切换处理"""
        # 根据当前标签页更新工具栏按钮状态
        self.prev_tab_action.setEnabled(index > 0)
        self.next_tab_action.setEnabled(index < self.tab_widget.count() - 1)
        
        # 如果切换到图表或分析标签且有处理后的数据
        if index == 2 and self._processed_data is not None:
            self.chart_widget.set_data(self._processed_data)
        elif index == 3 and self._processed_data is not None:
            self.analysis_widget.set_data(self._processed_data)
    
    @Slot()
    def _prev_tab(self):
        """切换到上一标签页"""
        current = self.tab_widget.currentIndex()
        if current > 0:
            self.tab_widget.setCurrentIndex(current - 1)
    
    @Slot()
    def _next_tab(self):
        """切换到下一标签页"""
        current = self.tab_widget.currentIndex()
        if current < self.tab_widget.count() - 1:
            self.tab_widget.setCurrentIndex(current + 1)
    
    @Slot()
    def _quick_process(self):
        """快速处理数据"""
        if self._current_data is None:
            QMessageBox.warning(self, "警告", "请先导入数据")
            return
        
        self.tab_widget.setCurrentIndex(1)
        
        # 使用默认配置快速处理
        default_operations = [
            {'type': 'handle_missing', 'params': {'strategy': 'interpolate'}},
            {'type': 'filter_outliers', 'params': {'method': 'iqr', 'threshold': 1.5}},
            {'type': 'smooth', 'params': {'method': 'savgol', 'window_size': 5}}
        ]
        
        self.processing_widget.start_processing(default_operations)
    
    @Slot()
    def _save_data(self):
        """保存处理后的数据"""
        if self._processed_data is None:
            QMessageBox.warning(self, "警告", "没有可保存的数据")
            return
        
        file_path, _ = QFileDialog.getSaveFileName(
            self, "保存数据", "", "CSV文件 (*.csv);;Excel文件 (*.xlsx)"
        )
        
        if not file_path:
            return
        
        try:
            if file_path.endswith('.csv'):
                self._processed_data.to_csv(file_path, index=False, encoding='utf-8-sig')
            elif file_path.endswith('.xlsx'):
                self._processed_data.to_excel(file_path, index=False)
            
            QMessageBox.information(self, "成功", f"数据已保存到:\n{file_path}")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"保存失败：\n{str(e)}")
    
    @Slot()
    def _export_report(self):
        """导出报告"""
        if self._processed_data is None:
            QMessageBox.warning(self, "警告", "请先处理数据再导出报告")
            return
        
        self.tab_widget.setCurrentIndex(3)
        self.analysis_widget._export_report()
    
    @Slot()
    def _toggle_fullscreen(self):
        """切换全屏状态"""
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()
    
    @Slot()
    def _show_about(self):
        """显示关于对话框"""
        QMessageBox.about(
            self,
            "关于 实验数据分析系统",
            """<h3>实验数据分析系统 v1.0</h3>
            <p>面向测试工程师的专业数据分析工具</p>
            <p>功能特性：</p>
            <ul>
                <li>• 多格式数据导入（CSV、Excel）</li>
                <li>• 强大的数据清洗功能</li>
                <li>• 交互式图表展示</li>
                <li>• 区间统计分析</li>
                <li>• 专业报告导出</li>
            </ul>
            <p>技术栈：Python + PySide6 + pandas + pyqtgraph</p>
            """
        )
    
    def closeEvent(self, event: QCloseEvent):
        """关闭事件处理"""
        # 取消所有正在进行的任务
        self._data_processor.cancel_all()
        
        # 确认退出
        reply = QMessageBox.question(
            self,
            "确认退出",
            "确定要退出实验数据分析系统吗？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            event.accept()
        else:
            event.ignore()
