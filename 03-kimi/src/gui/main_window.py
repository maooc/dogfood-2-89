#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
主窗口 - 完整版
"""

import sys
from pathlib import Path
from typing import Optional, List, Dict, Any

import pandas as pd
import numpy as np

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QMenuBar, QToolBar, QStatusBar, QFileDialog,
    QMessageBox, QDockWidget, QTabWidget, QLabel,
    QProgressBar, QSplitter, QPushButton, QComboBox,
    QLineEdit, QFormLayout, QGroupBox, QDialog,
    QDialogButtonBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QTreeWidget, QTreeWidgetItem,
    QApplication, QListWidget, QListWidgetItem
)
from PySide6.QtCore import Qt, QSettings, QSize, QTimer, Slot
from PySide6.QtGui import QAction, QIcon, QKeySequence

from ..core.data_model import DataManager, DataSource, ColumnMapping
from ..importers.importer_factory import DataImporter, ImporterFactory
from ..processors.cleaning import (
    handle_missing_values, remove_outliers, smooth_data,
    convert_units, align_time, remove_duplicates,
    filter_by_range, normalize_columns
)
from ..processors.mapping import FieldMapper, FieldMapping
from ..analyzers.statistics import StatisticsAnalyzer, IntervalStats
from ..plotting.plot_widget import PlotPanel, CurveConfig
from ..reporters.exporters import ReportExporter
from ..utils.async_worker import get_task_manager, Worker
from ..utils.data_preview import DataPreviewWidget
from ..utils.thumbnail_preview import ThumbnailPreviewWidget, DataOverviewWidget
from .dialogs import CleaningDialog, PlotSetupDialog, IntervalStatsDialog


class ImportDialog(QDialog):
    """导入对话框 - 异步预览版"""
    
    def __init__(self, file_path: str, task_manager=None, parent=None):
        super().__init__(parent)
        self.file_path = file_path
        self._importer = DataImporter()
        self._task_manager = task_manager
        self._file_info = None
        self._preview_df = None
        
        self.setWindowTitle("数据导入")
        self.setMinimumSize(800, 600)
        self._setup_ui()
        self._load_preview_async()
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        # 文件信息
        info_group = QGroupBox("文件信息")
        info_layout = QFormLayout(info_group)
        self._lbl_file_name = QLabel("加载中...")
        self._lbl_file_size = QLabel("加载中...")
        self._lbl_row_count = QLabel("加载中...")
        self._lbl_col_count = QLabel("加载中...")
        info_layout.addRow("文件名:", self._lbl_file_name)
        info_layout.addRow("文件大小:", self._lbl_file_size)
        info_layout.addRow("行数:", self._lbl_row_count)
        info_layout.addRow("列数:", self._lbl_col_count)
        layout.addWidget(info_group)
        
        # 预览表格
        preview_group = QGroupBox("数据预览 (前10行)")
        preview_layout = QVBoxLayout(preview_group)
        self._preview_table = QTableWidget()
        self._preview_table.setSelectionBehavior(QTableWidget.SelectItems)
        preview_layout.addWidget(self._preview_table)
        layout.addWidget(preview_group)
        
        # 数据源名称
        name_layout = QHBoxLayout()
        name_layout.addWidget(QLabel("数据源名称:"))
        self._txt_source_name = QLineEdit()
        name_layout.addWidget(self._txt_source_name)
        layout.addLayout(name_layout)
        
        # 进度条
        self._progress_bar = QProgressBar()
        self._progress_bar.setVisible(False)
        layout.addWidget(self._progress_bar)
        
        # 按钮
        self._button_box = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        self._button_box.accepted.connect(self.accept)
        self._button_box.rejected.connect(self.reject)
        self._button_box.button(QDialogButtonBox.Ok).setEnabled(False)
        layout.addWidget(self._button_box)
        
    def _load_preview_async(self):
        """异步加载预览"""
        self._progress_bar.setVisible(True)
        self._progress_bar.setRange(0, 0)  # 无限进度
        
        if self._task_manager:
            # 使用异步任务管理器
            self._task_manager.submit_task(
                f"preview_{self.file_path}",
                self._load_preview_task,
                self.file_path
            )
        else:
            # 同步加载（备用）
            try:
                self._load_preview_sync()
            except Exception as e:
                QMessageBox.critical(self, "错误", f"无法加载文件预览: {e}")
                
    def _load_preview_task(self, file_path: str, progress_callback=None) -> dict:
        """后台加载预览任务"""
        try:
            # 获取文件信息
            file_info = self._importer.get_file_info(file_path)
            
            if progress_callback:
                progress_callback(50, 100, "正在加载预览数据...")
            
            # 加载预览数据
            preview_df = self._importer.get_preview(file_path, rows=10)
            
            if progress_callback:
                progress_callback(100, 100, "预览加载完成")
            
            return {
                'file_info': file_info,
                'preview_df': preview_df
            }
        except Exception as e:
            return {'error': str(e)}
            
    def _on_preview_loaded(self, result: dict):
        """预览加载完成回调"""
        self._progress_bar.setVisible(False)
        
        if 'error' in result:
            QMessageBox.critical(self, "错误", f"无法加载文件预览: {result['error']}")
            return
            
        self._file_info = result['file_info']
        self._preview_df = result['preview_df']
        
        # 更新UI
        self._lbl_file_name.setText(self._file_info.get('file_name', ''))
        size = self._file_info.get('file_size', 0)
        self._lbl_file_size.setText(f"{size / 1024 / 1024:.2f} MB")
        self._lbl_row_count.setText(f"{self._file_info.get('row_count', 0):,}")
        self._lbl_col_count.setText(str(self._file_info.get('column_count', 0)))
        
        # 设置默认名称
        default_name = Path(self.file_path).stem
        self._txt_source_name.setText(default_name)
        
        # 更新预览表格
        self._update_preview_table()
        
        # 启用确定按钮
        self._button_box.button(QDialogButtonBox.Ok).setEnabled(True)
        
    def _load_preview_sync(self):
        """同步加载预览（备用）"""
        # 获取文件信息
        self._file_info = self._importer.get_file_info(self.file_path)
        
        self._lbl_file_name.setText(self._file_info.get('file_name', ''))
        size = self._file_info.get('file_size', 0)
        self._lbl_file_size.setText(f"{size / 1024 / 1024:.2f} MB")
        self._lbl_row_count.setText(f"{self._file_info.get('row_count', 0):,}")
        self._lbl_col_count.setText(str(self._file_info.get('column_count', 0)))
        
        # 设置默认名称
        default_name = Path(self.file_path).stem
        self._txt_source_name.setText(default_name)
        
        # 加载预览数据
        self._preview_df = self._importer.get_preview(self.file_path, rows=10)
        self._update_preview_table()
        
        self._progress_bar.setVisible(False)
        self._button_box.button(QDialogButtonBox.Ok).setEnabled(True)
            
    def _update_preview_table(self):
        """更新预览表格"""
        if self._preview_df is None:
            return
            
        df = self._preview_df
        self._preview_table.setColumnCount(len(df.columns))
        self._preview_table.setRowCount(len(df))
        self._preview_table.setHorizontalHeaderLabels(df.columns)
        
        for i, row in df.iterrows():
            for j, value in enumerate(row):
                item = QTableWidgetItem(str(value))
                self._preview_table.setItem(i, j, item)
                
        self._preview_table.resizeColumnsToContents()
        
    def get_source_name(self) -> str:
        """获取数据源名称"""
        return self._txt_source_name.text()
        
    def get_file_info(self) -> dict:
        """获取文件信息"""
        return self._file_info


class MainWindow(QMainWindow):
    """主窗口 - 完整版"""
    
    def __init__(self):
        super().__init__()
        
        self.setWindowTitle("实验数据分析工具")
        self.setMinimumSize(1400, 900)
        
        # 初始化组件
        self._data_manager = DataManager()
        self._importer = DataImporter()
        self._analyzer = StatisticsAnalyzer()
        self._exporter = ReportExporter()
        self._task_manager = get_task_manager()
        
        # 当前数据源
        self._current_df: Optional[pd.DataFrame] = None
        self._pending_operations: Dict[str, Any] = {}
        
        self._setup_ui()
        self._setup_menu()
        self._setup_toolbar()
        self._setup_statusbar()
        self._connect_signals()
        
    def _setup_ui(self):
        """设置 UI"""
        # 中央部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # 分割器
        splitter = QSplitter(Qt.Vertical)
        
        # 上部：图表区域
        self._plot_panel = PlotPanel()
        splitter.addWidget(self._plot_panel)
        
        # 中部：标签页
        self._tab_widget = QTabWidget()
        
        # 数据预览标签页
        self._data_preview = DataPreviewWidget()
        self._tab_widget.addTab(self._data_preview, "数据预览")
        
        # 缩略图预览标签页
        self._thumbnail_preview = ThumbnailPreviewWidget()
        self._thumbnail_preview.thumbnail_selected.connect(self._on_thumbnail_selected)
        self._thumbnail_preview.add_to_plot_requested.connect(self._on_add_to_plot_requested)
        self._tab_widget.addTab(self._thumbnail_preview, "缩略图预览")
        
        # 数据概览标签页
        self._data_overview = DataOverviewWidget()
        self._tab_widget.addTab(self._data_overview, "数据概览")
        
        # 统计结果标签页
        self._stats_table = QTableWidget()
        self._stats_table.setSelectionBehavior(QTableWidget.SelectItems)
        self._tab_widget.addTab(self._stats_table, "统计结果")
        
        # 区间统计标签页
        self._interval_table = QTableWidget()
        self._interval_table.setSelectionBehavior(QTableWidget.SelectItems)
        self._tab_widget.addTab(self._interval_table, "区间统计")
        
        # 操作日志标签页
        self._log_table = QTableWidget()
        self._log_table.setColumnCount(3)
        self._log_table.setHorizontalHeaderLabels(["时间", "操作", "状态"])
        self._tab_widget.addTab(self._log_table, "操作日志")
        
        splitter.addWidget(self._tab_widget)
        splitter.setSizes([500, 300])
        
        layout.addWidget(splitter)
        
        # 左侧面板：数据源列表
        self._dock_sources = QDockWidget("数据源", self)
        self._tree_sources = QTreeWidget()
        self._tree_sources.setHeaderLabel("数据源")
        self._dock_sources.setWidget(self._tree_sources)
        self.addDockWidget(Qt.LeftDockWidgetArea, self._dock_sources)
        
        # 右侧面板：列信息
        self._dock_columns = QDockWidget("列信息", self)
        self._tree_columns = QTreeWidget()
        self._tree_columns.setHeaderLabels(["列名", "类型"])
        self._dock_columns.setWidget(self._tree_columns)
        self.addDockWidget(Qt.RightDockWidgetArea, self._dock_columns)
        
    def _setup_menu(self):
        """设置菜单"""
        menubar = self.menuBar()
        
        # 文件菜单
        file_menu = menubar.addMenu("文件")
        
        action_import = QAction("导入数据", self)
        action_import.setShortcut(QKeySequence.Open)
        action_import.triggered.connect(self._on_import)
        file_menu.addAction(action_import)
        
        action_export = QAction("导出数据", self)
        action_export.triggered.connect(self._on_export_data)
        file_menu.addAction(action_export)
        
        file_menu.addSeparator()
        
        action_exit = QAction("退出", self)
        action_exit.setShortcut(QKeySequence.Quit)
        action_exit.triggered.connect(self.close)
        file_menu.addAction(action_exit)
        
        # 处理菜单
        process_menu = menubar.addMenu("处理")
        
        action_clean = QAction("数据清洗", self)
        action_clean.triggered.connect(self._on_clean_data)
        process_menu.addAction(action_clean)
        
        action_map = QAction("字段映射", self)
        action_map.triggered.connect(self._on_field_mapping)
        process_menu.addAction(action_map)
        
        # 分析菜单
        analyze_menu = menubar.addMenu("分析")
        
        action_stats = QAction("描述统计", self)
        action_stats.triggered.connect(self._on_descriptive_stats)
        analyze_menu.addAction(action_stats)
        
        action_interval = QAction("区间统计", self)
        action_interval.triggered.connect(self._on_interval_stats)
        analyze_menu.addAction(action_interval)
        
        # 报告菜单
        report_menu = menubar.addMenu("报告")
        
        action_export_report = QAction("导出报告", self)
        action_export_report.triggered.connect(self._on_export_report)
        report_menu.addAction(action_export_report)
        
    def _setup_toolbar(self):
        """设置工具栏"""
        toolbar = QToolBar()
        self.addToolBar(toolbar)
        
        btn_import = QPushButton("导入")
        btn_import.clicked.connect(self._on_import)
        toolbar.addWidget(btn_import)
        
        btn_plot = QPushButton("绘图")
        btn_plot.clicked.connect(self._on_plot)
        toolbar.addWidget(btn_plot)
        
        btn_clean = QPushButton("清洗")
        btn_clean.clicked.connect(self._on_clean_data)
        toolbar.addWidget(btn_clean)
        
        btn_clear = QPushButton("清空图表")
        btn_clear.clicked.connect(self._on_clear_plot)
        toolbar.addWidget(btn_clear)
        
        toolbar.addSeparator()
        
        btn_stats = QPushButton("统计")
        btn_stats.clicked.connect(self._on_descriptive_stats)
        toolbar.addWidget(btn_stats)
        
    def _setup_statusbar(self):
        """设置状态栏"""
        self._statusbar = QStatusBar()
        self.setStatusBar(self._statusbar)
        
        self._lbl_status = QLabel("就绪")
        self._statusbar.addWidget(self._lbl_status)
        
        self._progress_bar = QProgressBar()
        self._progress_bar.setMaximumWidth(200)
        self._progress_bar.setVisible(False)
        self._statusbar.addPermanentWidget(self._progress_bar)
        
    def _connect_signals(self):
        """连接信号"""
        self._data_manager.data_loaded.connect(self._on_data_loaded)
        self._data_manager.data_changed.connect(self._on_data_changed)
        
        self._task_manager.task_progress.connect(self._on_task_progress)
        self._task_manager.task_finished.connect(self._on_task_finished)
        self._task_manager.task_error.connect(self._on_task_error)
        
        self._tree_sources.itemClicked.connect(self._on_source_selected)
        
    def _add_log(self, operation: str, status: str):
        """添加操作日志"""
        row = self._log_table.rowCount()
        self._log_table.insertRow(row)
        
        from datetime import datetime
        time_str = datetime.now().strftime("%H:%M:%S")
        
        self._log_table.setItem(row, 0, QTableWidgetItem(time_str))
        self._log_table.setItem(row, 1, QTableWidgetItem(operation))
        self._log_table.setItem(row, 2, QTableWidgetItem(status))
        
    def _on_import(self):
        """导入数据 - 异步预览版"""
        file_filter = ImporterFactory.get_file_filter()
        file_path, _ = QFileDialog.getOpenFileName(
            self, "导入数据", "", file_filter
        )
        
        if not file_path:
            return
            
        # 显示导入对话框（支持异步预览）
        dialog = ImportDialog(file_path, self._task_manager, self)
        
        # 连接预览加载完成的信号
        if self._task_manager:
            # 临时连接信号来处理预览加载完成
            def on_preview_task_finished(task_id: str, result):
                if task_id == f"preview_{file_path}":
                    dialog._on_preview_loaded(result)
                    
            self._task_manager.task_finished.connect(on_preview_task_finished)
        
        if dialog.exec() != QDialog.Accepted:
            return
            
        source_name = dialog.get_source_name()
        file_info = dialog.get_file_info()
        
        # 检查数据源名称是否已存在
        if source_name in self._data_manager.list_sources():
            QMessageBox.warning(self, "警告", f"数据源 '{source_name}' 已存在")
            return
        
        # 异步导入
        self._lbl_status.setText(f"正在导入: {source_name}...")
        self._progress_bar.setVisible(True)
        self._progress_bar.setValue(0)
        
        # 保存导入信息
        self._pending_operations[f"import_{source_name}"] = {
            'type': 'import',
            'name': source_name,
            'file_path': file_path,
            'file_type': Path(file_path).suffix.lower()[1:]
        }
        
        self._task_manager.submit_task(
            f"import_{source_name}",
            self._importer.import_file,
            file_path
        )
        
    def _on_data_loaded(self, name: str):
        """数据加载完成"""
        self._update_sources_tree()
        self._add_log(f"加载数据: {name}", "成功")
        
    def _on_data_changed(self, name: str):
        """数据变化"""
        self._load_data(name)
        self._add_log(f"数据更新: {name}", "成功")
        
    def _on_source_selected(self, item):
        """选择数据源"""
        source_name = item.text(0)
        self._data_manager.set_active_source(source_name)
        self._load_data(source_name)
        
    def _load_data(self, name: str):
        """加载数据"""
        source = self._data_manager.get_source(name)
        if source and source.df is not None:
            self._current_df = source.df
            self._data_preview.set_dataframe(source.df)
            self._thumbnail_preview.set_dataframe(source.df)
            self._data_overview.set_dataframe(source.df)
            self._update_columns_tree(source.df)
            self._lbl_status.setText(f"已加载: {name} ({len(source.df):,} 行, {len(source.df.columns)} 列)")
            
    def _update_sources_tree(self):
        """更新数据源树"""
        self._tree_sources.clear()
        for name in self._data_manager.list_sources():
            item = QTreeWidgetItem([name])
            self._tree_sources.addTopLevelItem(item)
            
    def _update_columns_tree(self, df: pd.DataFrame):
        """更新列信息树"""
        self._tree_columns.clear()
        for col in df.columns:
            dtype = str(df[col].dtype)
            item = QTreeWidgetItem([col, dtype])
            self._tree_columns.addTopLevelItem(item)
            
    def _on_task_progress(self, task_id: str, current: int, total: int, message: str):
        """任务进度"""
        if total > 0:
            self._progress_bar.setValue(int(current / total * 100))
        self._lbl_status.setText(message)
        
    def _on_task_finished(self, task_id: str, result):
        """任务完成"""
        self._progress_bar.setVisible(False)
        
        if task_id in self._pending_operations:
            op = self._pending_operations[task_id]
            
            if op['type'] == 'import':
                # 导入完成
                df = result
                if df is not None:
                    source = DataSource(
                        name=op['name'],
                        file_path=op['file_path'],
                        file_type=op['file_type'],
                        df=df
                    )
                    self._data_manager.add_source(source)
                    self._lbl_status.setText(f"导入完成: {op['name']}")
                    self._add_log(f"导入数据: {op['name']}", "成功")
                    
            elif op['type'] == 'clean':
                # 清洗完成
                df = result
                if df is not None:
                    self._data_manager.set_dataframe(df)
                    self._current_df = df
                    self._data_preview.set_dataframe(df)
                    self._thumbnail_preview.set_dataframe(df)
                    self._data_overview.set_dataframe(df)
                    self._update_columns_tree(df)
                    self._lbl_status.setText("数据清洗完成")
                    self._add_log("数据清洗", "成功")
                    QMessageBox.information(self, "完成", "数据清洗完成")
                    
            elif op['type'] == 'stats':
                # 统计完成
                stats_df = result
                if stats_df is not None and not stats_df.empty:
                    self._display_stats(stats_df)
                    self._lbl_status.setText("统计完成")
                    self._add_log("描述统计", "成功")
                    
            elif op['type'] == 'interval_stats':
                # 区间统计完成
                interval_stats = result
                if interval_stats:
                    self._display_interval_stats(interval_stats)
                    self._lbl_status.setText("区间统计完成")
                    self._add_log("区间统计", "成功")
                    
            elif op['type'] == 'export_report':
                # 导出完成
                success = result
                if success:
                    self._lbl_status.setText("报告导出成功")
                    self._add_log(f"导出报告: {op.get('file_path', '')}", "成功")
                    QMessageBox.information(self, "完成", "报告导出成功")
                else:
                    self._add_log(f"导出报告: {op.get('file_path', '')}", "失败")
                    QMessageBox.critical(self, "错误", "报告导出失败")
                    
            del self._pending_operations[task_id]
        
    def _on_task_error(self, task_id: str, error: str):
        """任务错误"""
        self._progress_bar.setVisible(False)
        self._lbl_status.setText(f"任务失败: {task_id}")
        self._add_log(f"任务: {task_id}", "失败")
        QMessageBox.critical(self, "错误", f"任务执行失败:\n{error}")
        
        if task_id in self._pending_operations:
            del self._pending_operations[task_id]
        
    def _on_clean_data(self):
        """数据清洗 - 异步版"""
        if self._current_df is None:
            QMessageBox.warning(self, "警告", "请先导入数据")
            return
            
        dialog = CleaningDialog(self._current_df.columns.tolist(), self)
        if dialog.exec() != QDialog.Accepted:
            return
            
        settings = dialog.get_settings()
        
        # 提交异步清洗任务
        self._lbl_status.setText("正在执行数据清洗...")
        self._progress_bar.setVisible(True)
        self._progress_bar.setValue(0)
        
        task_id = f"clean_{self._data_manager.get_active_source()}"
        self._pending_operations[task_id] = {'type': 'clean'}
        
        self._task_manager.submit_task(
            task_id,
            self._execute_cleaning,
            self._current_df.copy(),
            settings
        )
        
    def _execute_cleaning(self, df: pd.DataFrame, settings: dict, progress_callback=None) -> pd.DataFrame:
        """执行清洗操作"""
        result = df.copy()
        total_steps = sum([
            settings['missing']['enabled'],
            settings['outlier']['enabled'],
            settings['smooth']['enabled'],
            settings['unit']['enabled'],
            settings['time']['enabled']
        ])
        current_step = 0
        
        # 缺失值处理
        if settings['missing']['enabled']:
            if progress_callback:
                progress_callback(current_step, total_steps, "处理缺失值...")
            result = handle_missing_values(
                result,
                columns=settings['missing']['columns'],
                method=settings['missing']['method'],
                fill_value=settings['missing']['fill_value']
            )
            current_step += 1
            
        # 异常值处理
        if settings['outlier']['enabled']:
            if progress_callback:
                progress_callback(current_step, total_steps, "处理异常值...")
            result = remove_outliers(
                result,
                columns=settings['outlier']['columns'],
                method=settings['outlier']['method'],
                threshold=settings['outlier']['threshold']
            )
            current_step += 1
            
        # 平滑处理
        if settings['smooth']['enabled']:
            if progress_callback:
                progress_callback(current_step, total_steps, "平滑数据...")
            result = smooth_data(
                result,
                columns=settings['smooth']['columns'],
                method=settings['smooth']['method'],
                window=settings['smooth']['window']
            )
            current_step += 1
            
        # 单位换算
        if settings['unit']['enabled']:
            if progress_callback:
                progress_callback(current_step, total_steps, "单位换算...")
            for conv in settings['unit']['conversions']:
                result = convert_units(
                    result,
                    column=conv['column'],
                    from_unit=conv['from'],
                    to_unit=conv['to']
                )
            current_step += 1
            
        # 时间对齐
        if settings['time']['enabled']:
            if progress_callback:
                progress_callback(current_step, total_steps, "时间对齐...")
            time_col = settings['time']['time_column']
            if time_col is None:
                # 自动检测时间列
                for col in result.columns:
                    if 'time' in col.lower() or '时间' in col:
                        time_col = col
                        break
            if time_col and time_col in result.columns:
                result = align_time(
                    result,
                    time_col=time_col,
                    target_interval=settings['time']['interval'],
                    method=settings['time']['method']
                )
            current_step += 1
            
        if progress_callback:
            progress_callback(total_steps, total_steps, "清洗完成")
            
        return result
        
    def _on_field_mapping(self):
        """字段映射"""
        if self._current_df is None:
            QMessageBox.warning(self, "警告", "请先导入数据")
            return
            
        # 自动检测映射
        mapper = FieldMapper()
        mappings = mapper.auto_detect_mappings(self._current_df)
        
        if mappings:
            # 应用映射
            df = mapper.apply_mappings(self._current_df, mappings)
            self._data_manager.set_dataframe(df)
            self._current_df = df
            self._data_preview.set_dataframe(df)
            self._update_columns_tree(df)
            
            msg = "已自动映射以下字段:\n"
            for target, mapping in mappings.items():
                msg += f"  {mapping.source_field} -> {target}\n"
            QMessageBox.information(self, "字段映射", msg)
            self._add_log("字段映射", f"映射了 {len(mappings)} 个字段")
        else:
            QMessageBox.information(self, "字段映射", "未检测到可映射的字段")
            
    def _on_descriptive_stats(self):
        """描述统计 - 异步版"""
        if self._current_df is None:
            QMessageBox.warning(self, "警告", "请先导入数据")
            return
            
        self._lbl_status.setText("正在计算统计...")
        self._progress_bar.setVisible(True)
        
        task_id = f"stats_{self._data_manager.get_active_source()}"
        self._pending_operations[task_id] = {'type': 'stats'}
        
        self._task_manager.submit_task(
            task_id,
            self._analyzer.descriptive_stats,
            self._current_df
        )
        
    def _display_stats(self, stats_df: pd.DataFrame):
        """显示统计结果"""
        self._stats_table.clear()
        self._stats_table.setColumnCount(len(stats_df.columns))
        self._stats_table.setRowCount(len(stats_df))
        self._stats_table.setHorizontalHeaderLabels(stats_df.columns)
        
        for i, row in stats_df.iterrows():
            for j, value in enumerate(row):
                if pd.isna(value):
                    text = ""
                elif isinstance(value, float):
                    text = f"{value:.6g}"
                else:
                    text = str(value)
                item = QTableWidgetItem(text)
                self._stats_table.setItem(i, j, item)
                
        self._stats_table.resizeColumnsToContents()
        self._tab_widget.setCurrentWidget(self._stats_table)
        
    def _on_interval_stats(self):
        """区间统计 - 异步版"""
        if self._current_df is None:
            QMessageBox.warning(self, "警告", "请先导入数据")
            return
            
        dialog = IntervalStatsDialog(self._current_df.columns.tolist(), self._current_df, self)
        if dialog.exec() != QDialog.Accepted:
            return
            
        settings = dialog.get_settings()
        
        self._lbl_status.setText("正在计算区间统计...")
        self._progress_bar.setVisible(True)
        
        task_id = f"interval_stats_{self._data_manager.get_active_source()}"
        self._pending_operations[task_id] = {
            'type': 'interval_stats',
            'settings': settings
        }
        
        self._task_manager.submit_task(
            task_id,
            self._analyzer.interval_statistics,
            self._current_df,
            settings['x_column'],
            settings['y_column'],
            None,  # intervals
            settings['interval_count']
        )
        
    def _display_interval_stats(self, interval_stats: List[IntervalStats]):
        """显示区间统计结果"""
        if not interval_stats:
            QMessageBox.information(self, "区间统计", "无区间统计结果")
            return
            
        self._interval_table.clear()
        headers = ['区间起点', '区间终点', '数量', '均值', '标准差', 
                  '最小值', '最大值', '中位数', 'Q25', 'Q75']
        self._interval_table.setColumnCount(len(headers))
        self._interval_table.setRowCount(len(interval_stats))
        self._interval_table.setHorizontalHeaderLabels(headers)
        
        for i, stat in enumerate(interval_stats):
            values = [
                stat.start, stat.end, stat.count, stat.mean, stat.std,
                stat.min, stat.max, stat.median, stat.q25, stat.q75
            ]
            for j, value in enumerate(values):
                if isinstance(value, float):
                    text = f"{value:.6g}"
                else:
                    text = str(value)
                item = QTableWidgetItem(text)
                self._interval_table.setItem(i, j, item)
                
        self._interval_table.resizeColumnsToContents()
        self._tab_widget.setCurrentWidget(self._interval_table)
        
    def _on_plot(self):
        """绘图 - 增强版"""
        if self._current_df is None:
            QMessageBox.warning(self, "警告", "请先导入数据")
            return
            
        # 显示绘图设置对话框
        dialog = PlotSetupDialog(self._current_df.columns.tolist(), self._current_df, self)
        if dialog.exec() != QDialog.Accepted:
            return
            
        settings = dialog.get_settings()
        
        if not settings['y_columns']:
            QMessageBox.warning(self, "警告", "请至少选择一个 Y 轴列")
            return
            
        x_col = settings['x_column']
        y_cols = settings['y_columns']
        
        # 清除现有曲线
        self._plot_panel.clear()
        
        # 添加曲线
        colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd', 
                 '#8c564b', '#e377c2', '#7f7f7f', '#bcbd22', '#17becf']
        
        for i, col in enumerate(y_cols):
            config = CurveConfig(
                name=col,
                x_column=x_col,
                y_column=col,
                color=colors[i % len(colors)],
                line_width=1.5,
                y_axis='left',
                visible=True
            )
            
            x_data = self._current_df[x_col].values
            y_data = self._current_df[col].values
            
            # 处理非数值数据
            if not np.issubdtype(x_data.dtype, np.number):
                try:
                    x_data = pd.to_numeric(x_data, errors='coerce')
                except:
                    continue
                    
            # 移除 NaN
            mask = ~(np.isnan(x_data) | np.isnan(y_data))
            x_data = x_data[mask]
            y_data = y_data[mask]
            
            if len(x_data) > 0:
                self._plot_panel.add_curve(config, x_data, y_data)
                
        # 设置标签
        self._plot_panel.plot_widget.set_labels(
            x_label=x_col,
            y_label_left="数值"
        )
        
        self._add_log("绘图", f"绘制了 {len(y_cols)} 条曲线")
        
    def _on_clear_plot(self):
        """清空图表"""
        self._plot_panel.clear()
        self._add_log("清空图表", "成功")
        
    def _on_export_data(self):
        """导出数据"""
        if self._current_df is None:
            QMessageBox.warning(self, "警告", "请先导入数据")
            return
            
        file_path, _ = QFileDialog.getSaveFileName(
            self, "导出数据", "", 
            "Excel 文件 (*.xlsx);;CSV 文件 (*.csv)"
        )
        
        if not file_path:
            return
            
        ext = Path(file_path).suffix.lower()
        
        if ext == '.xlsx':
            success = self._exporter.export_to_excel(
                file_path, {'数据': self._current_df}
            )
        elif ext == '.csv':
            success = self._exporter.export_to_csv(file_path, self._current_df)
        else:
            QMessageBox.warning(self, "警告", "不支持的文件格式")
            return
            
        if success:
            self._add_log(f"导出数据: {file_path}", "成功")
            QMessageBox.information(self, "完成", "数据导出成功")
        else:
            QMessageBox.critical(self, "错误", "数据导出失败")
            
    def _on_export_report(self):
        """导出报告 - 完全异步版"""
        if self._current_df is None:
            QMessageBox.warning(self, "警告", "请先导入数据")
            return
            
        file_path, _ = QFileDialog.getSaveFileName(
            self, "导出报告", "",
            "Excel 文件 (*.xlsx);;HTML 文件 (*.html)"
        )
        
        if not file_path:
            return
            
        self._lbl_status.setText("正在准备报告数据...")
        self._progress_bar.setVisible(True)
        
        task_id = f"export_report_{pd.Timestamp.now().strftime('%Y%m%d%H%M%S')}"
        self._pending_operations[task_id] = {
            'type': 'export_report',
            'file_path': file_path
        }
        
        # 提交异步任务，包含统计计算
        self._task_manager.submit_task(
            task_id,
            self._execute_export_report,
            self._current_df.copy(),
            file_path,
            self._data_manager.get_active_source()
        )
        
    def _execute_export_report(self, df: pd.DataFrame, file_path: str, source_name: str, progress_callback=None) -> bool:
        """执行报告导出（在后台线程中）"""
        try:
            if progress_callback:
                progress_callback(10, 100, "正在计算描述统计...")
            
            # 生成统计
            stats_df = self._analyzer.descriptive_stats(df)
            
            if progress_callback:
                progress_callback(40, 100, "正在计算区间统计...")
            
            # 获取区间统计
            cols = df.columns.tolist()
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
            interval_stats = None
            if len(cols) >= 2 and len(numeric_cols) >= 1:
                x_col = cols[0]
                y_col = numeric_cols[0] if numeric_cols[0] != x_col else numeric_cols[1] if len(numeric_cols) > 1 else numeric_cols[0]
                interval_stats = self._analyzer.interval_statistics(
                    df, x_col, y_col, interval_count=10
                )
            
            if progress_callback:
                progress_callback(70, 100, "正在生成报告文件...")
            
            metadata = {
                '生成时间': pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S'),
                '数据源': source_name or 'Unknown',
                '行数': len(df),
                '列数': len(df.columns)
            }
            
            # 导出报告
            result = self._exporter.export_statistics_report(
                file_path,
                stats_df,
                interval_stats,
                metadata
            )
            
            if progress_callback:
                progress_callback(100, 100, "报告导出完成")
            
            return result
            
        except Exception as e:
            print(f"导出报告失败: {e}")
            return False
        
    def _on_thumbnail_selected(self, column: str):
        """缩略图选中事件"""
        self._lbl_status.setText(f"选中列: {column}")
        
    def _on_add_to_plot_requested(self, column: str):
        """添加列到图表"""
        if self._current_df is None:
            return
            
        # 自动选择 X 轴列（优先选择时间列或第一列）
        x_col = None
        for col in self._current_df.columns:
            if 'time' in col.lower() or '时间' in col:
                x_col = col
                break
        if x_col is None:
            x_col = self._current_df.columns[0]
            
        # 检查列是否已经在图表中
        if column in self._plot_panel.plot_widget.get_curve_names():
            return
            
        # 创建曲线配置
        colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd', 
                 '#8c564b', '#e377c2', '#7f7f7f', '#bcbd22', '#17becf']
        existing_count = len(self._plot_panel.plot_widget.get_curve_names())
        
        config = CurveConfig(
            name=column,
            x_column=x_col,
            y_column=column,
            color=colors[existing_count % len(colors)],
            line_width=1.5,
            y_axis='left',
            visible=True
        )
        
        x_data = self._current_df[x_col].values
        y_data = self._current_df[column].values
        
        # 处理非数值数据
        if not np.issubdtype(x_data.dtype, np.number):
            try:
                x_data = pd.to_numeric(x_data, errors='coerce')
            except:
                return
                
        # 移除 NaN
        mask = ~(np.isnan(x_data) | np.isnan(y_data))
        x_data = x_data[mask]
        y_data = y_data[mask]
        
        if len(x_data) > 0:
            self._plot_panel.add_curve(config, x_data, y_data)
            self._add_log("添加曲线", f"{column}")
            
    def closeEvent(self, event):
        """关闭事件"""
        self._task_manager.wait_for_done()
        event.accept()
