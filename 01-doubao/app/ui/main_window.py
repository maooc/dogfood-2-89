#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
主窗口模块
整合所有功能模块
"""
import pandas as pd
from typing import Optional, Dict, List, Any
from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                               QTabWidget, QStatusBar, QMenuBar, QMenu,
                               QFileDialog, QMessageBox, QLabel, QProgressBar,
                               QSplitter, QFrame)
from PySide6.QtGui import QAction
from PySide6.QtCore import Qt, Slot, QSize
from PySide6.QtGui import QIcon, QCloseEvent

from app.widgets.data_import_widget import DataImportWidget
from app.widgets.field_mapping_widget import FieldMappingWidget
from app.widgets.data_processing_widget import DataProcessingWidget
from app.widgets.chart_widget import ChartWidget
from app.widgets.analysis_report_widget import AnalysisReportWidget
from app.utils.helpers import show_question_message, show_error_message

class MainWindow(QMainWindow):
    """主窗口"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_data: Optional[pd.DataFrame] = None
        self._processed_data: Optional[pd.DataFrame] = None
        self._init_ui()
        self._setup_menu()
        self._setup_connections()
    
    def _init_ui(self):
        """初始化UI"""
        self.setWindowTitle("实验数据分析工具")
        self.setMinimumSize(1200, 800)
        self.resize(1400, 900)
        
        # 中心部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # 标签页
        self._tab_widget = QTabWidget()
        self._tab_widget.setTabPosition(QTabWidget.North)
        self._tab_widget.setDocumentMode(True)
        
        # 创建各标签页
        self._import_widget = DataImportWidget()
        self._tab_widget.addTab(self._import_widget, "数据导入")
        
        self._mapping_widget = FieldMappingWidget()
        self._tab_widget.addTab(self._mapping_widget, "字段映射")
        
        self._processing_widget = DataProcessingWidget()
        self._tab_widget.addTab(self._processing_widget, "数据处理")
        
        self._chart_widget = ChartWidget()
        self._tab_widget.addTab(self._chart_widget, "图表展示")
        
        self._analysis_widget = AnalysisReportWidget()
        self._tab_widget.addTab(self._analysis_widget, "分析报告")
        
        main_layout.addWidget(self._tab_widget)
        
        # 状态栏
        self._status_bar = QStatusBar()
        self.setStatusBar(self._status_bar)
        
        # 状态信息标签
        self._status_label = QLabel("就绪")
        self._status_bar.addWidget(self._status_label)
        
        # 数据信息标签
        self._data_info_label = QLabel("未加载数据")
        self._status_bar.addPermanentWidget(self._data_info_label)
    
    def _setup_menu(self):
        """设置菜单栏"""
        menu_bar = self.menuBar()
        
        # 文件菜单
        file_menu = menu_bar.addMenu("文件")
        
        # 导入动作
        import_action = QAction("导入数据...", self)
        import_action.setShortcut("Ctrl+O")
        import_action.triggered.connect(self._on_import_data)
        file_menu.addAction(import_action)
        
        file_menu.addSeparator()
        
        # 导出动作
        export_menu = file_menu.addMenu("导出")
        
        export_csv_action = QAction("导出为CSV...", self)
        export_csv_action.triggered.connect(lambda: self._on_export_data('csv'))
        export_menu.addAction(export_csv_action)
        
        export_excel_action = QAction("导出为Excel...", self)
        export_excel_action.triggered.connect(lambda: self._on_export_data('excel'))
        export_menu.addAction(export_excel_action)
        
        file_menu.addSeparator()
        
        # 退出动作
        exit_action = QAction("退出", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        # 视图菜单
        view_menu = menu_bar.addMenu("视图")
        
        # 全屏动作
        fullscreen_action = QAction("全屏", self)
        fullscreen_action.setCheckable(True)
        fullscreen_action.triggered.connect(self._toggle_fullscreen)
        view_menu.addAction(fullscreen_action)
        
        # 工具菜单
        tools_menu = menu_bar.addMenu("工具")
        
        # 清空数据
        clear_action = QAction("清空所有数据", self)
        clear_action.triggered.connect(self._clear_all_data)
        tools_menu.addAction(clear_action)
        
        # 帮助菜单
        help_menu = menu_bar.addMenu("帮助")
        
        about_action = QAction("关于", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)
    
    def _setup_connections(self):
        """设置信号连接"""
        # 数据导入完成
        self._import_widget.data_imported.connect(self._on_data_imported)
        self._import_widget.data_previewed.connect(self._on_data_previewed)
        
        # 字段映射
        self._mapping_widget.mapping_applied.connect(self._on_mapping_applied)
        
        # 数据处理
        self._processing_widget.data_processed.connect(self._on_data_processed)
        
        # 图表区域分析
        self._chart_widget.region_analyzed.connect(self._analysis_widget.add_region_analysis)
    
    @Slot()
    def _on_import_data(self):
        """导入数据"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择数据文件",
            "",
            "数据文件 (*.csv *.xlsx *.xls);;所有文件 (*)"
        )
        if file_path:
            # 切换到导入标签页
            self._tab_widget.setCurrentWidget(self._import_widget)
            # 直接调用导入部件的文件加载
            self._import_widget._load_file(file_path)
    
    @Slot(object)
    def _on_data_imported(self, data: pd.DataFrame):
        """数据导入完成"""
        self._current_data = data
        self._processed_data = data.copy()
        
        # 更新其他部件
        self._mapping_widget.set_data(data)
        self._processing_widget.set_original_data(data)
        self._chart_widget.set_data(data)
        self._analysis_widget.set_data(data)
        
        self._update_status(f"已导入 {len(data)} 行数据")
        self._update_data_info()
    
    @Slot(object)
    def _on_data_previewed(self, data: pd.DataFrame):
        """数据预览"""
        self._update_status(f"预览 {len(data)} 行数据")
    
    @Slot(object)
    def _on_mapping_applied(self, mapping):
        """字段映射应用"""
        if self._current_data is not None:
            mapped_data = mapping.apply(self._current_data)
            self._processed_data = mapped_data
            
            # 更新处理和图表部件
            self._processing_widget.set_original_data(mapped_data)
            self._chart_widget.set_data(mapped_data)
            self._analysis_widget.set_data(mapped_data)
            
            self._update_status("字段映射已应用")
    
    @Slot(object)
    def _on_data_processed(self, data: pd.DataFrame):
        """数据处理完成"""
        self._processed_data = data
        
        # 更新图表和分析部件
        self._chart_widget.set_data(data)
        self._analysis_widget.set_data(data)
        
        self._update_status(f"数据处理完成，剩余 {len(data)} 行")
    
    def _on_export_data(self, format_type: str):
        """导出数据"""
        if self._processed_data is None:
            show_error_message(self, "错误", "没有可导出的数据")
            return
        
        if format_type == 'csv':
            file_path, _ = QFileDialog.getSaveFileName(
                self,
                "导出为CSV",
                "exported_data.csv",
                "CSV文件 (*.csv)"
            )
            if file_path:
                self._processed_data.to_csv(file_path, index=False, encoding='utf-8-sig')
        elif format_type == 'excel':
            file_path, _ = QFileDialog.getSaveFileName(
                self,
                "导出为Excel",
                "exported_data.xlsx",
                "Excel文件 (*.xlsx)"
            )
            if file_path:
                self._processed_data.to_excel(file_path, index=False)
        
        if file_path:
            self._update_status(f"数据已导出到: {file_path}")
            show_error_message(self, "导出成功", f"数据已成功导出到:\n{file_path}")
    
    @Slot(bool)
    def _toggle_fullscreen(self, fullscreen: bool):
        """切换全屏"""
        if fullscreen:
            self.showFullScreen()
        else:
            self.showNormal()
    
    @Slot()
    def _clear_all_data(self):
        """清空所有数据"""
        if show_question_message(self, "确认", "确定要清空所有数据吗？"):
            self._current_data = None
            self._processed_data = None
            self._update_status("所有数据已清空")
            self._update_data_info()
    
    @Slot()
    def _show_about(self):
        """显示关于对话框"""
        QMessageBox.about(
            self,
            "关于 实验数据分析工具",
            "<h3>实验数据分析工具 v1.0</h3>"
            "<p>面向测试工程师的专业数据分析工具</p>"
            "<p>支持:</p>"
            "<ul>"
            "<li>CSV/Excel数据导入</li>"
            "<li>字段映射配置</li>"
            "<li>数据清洗处理</li>"
            "<li>高级图表展示</li>"
            "<li>区间统计分析</li>"
            "<li>报告导出功能</li>"
            "</ul>"
            "<p>技术栈: Python + PySide6 + pandas + pyqtgraph</p>"
        )
    
    def _update_status(self, message: str):
        """更新状态信息"""
        self._status_label.setText(message)
    
    def _update_data_info(self):
        """更新数据信息"""
        if self._processed_data is not None:
            rows = len(self._processed_data)
            cols = len(self._processed_data.columns)
            self._data_info_label.setText(f"数据: {rows} 行 × {cols} 列")
        else:
            self._data_info_label.setText("未加载数据")
    
    def closeEvent(self, event: QCloseEvent):
        """关闭事件"""
        if self._current_data is not None:
            if show_question_message(self, "确认退出", "确定要退出程序吗？"):
                event.accept()
            else:
                event.ignore()
        else:
            event.accept()
