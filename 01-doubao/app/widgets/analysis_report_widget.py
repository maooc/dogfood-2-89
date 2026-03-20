#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
分析报告部件 - 区间统计和报告导出
"""
import os
import pandas as pd
import numpy as np
from typing import Optional, Dict, List, Any
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
                               QLabel, QGroupBox, QFormLayout, QComboBox,
                               QCheckBox, QScrollArea, QFrame, QTableWidget,
                               QTableWidgetItem, QHeaderView, QProgressBar,
                               QMessageBox, QFileDialog, QDoubleSpinBox,
                               QTextEdit, QSplitter, QSpinBox, QLineEdit)
from PySide6.QtCore import Qt, Signal, Slot, QThread, QTimer
from PySide6.QtGui import QColor, QFont, QTextCursor

from app.core.data_processor import DataProcessor
from app.core.report_exporter import ReportExporter, ReportData
from app.widgets.chart_widget import ChartWidget

class StatisticsTableWidget(QTableWidget):
    """统计结果表格部件"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
    
    def _setup_ui(self):
        """设置UI界面"""
        self.setEditTriggers(QTableWidget.NoEditTriggers)
        self.setAlternatingRowColors(True)
        self.setStyleSheet("""
            QTableWidget {
                alternate-background-color: #f5f5f5;
                gridline-color: #e0e0e0;
            }
        """)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.verticalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    
    def set_statistics(self, stats: Dict[str, Dict[str, float]]):
        """设置统计数据"""
        if not stats:
            self.setRowCount(0)
            self.setColumnCount(0)
            return
        
        # 获取所有指标名称
        metrics = list(next(iter(stats.values())).keys())
        columns = list(stats.keys())
        
        self.setRowCount(len(metrics))
        self.setColumnCount(len(columns))
        self.setHorizontalHeaderLabels(columns)
        self.setVerticalHeaderLabels(metrics)
        
        # 填充数据
        for col_idx, col_name in enumerate(columns):
            for row_idx, metric in enumerate(metrics):
                value = stats[col_name].get(metric, np.nan)
                if isinstance(value, (float, np.floating)):
                    if np.isnan(value):
                        text = "NaN"
                    else:
                        text = f"{value:.6f}"
                else:
                    text = str(value)
                
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.setItem(row_idx, col_idx, item)

class IntervalStatisticsWidget(QWidget):
    """区间统计部件"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._data: Optional[pd.DataFrame] = None
        self._current_region: Optional[tuple] = None
        self._x_column: str = ""
        self._setup_ui()
    
    def _setup_ui(self):
        """设置UI界面"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        
        # 统计指标选择
        metrics_group = QGroupBox("统计指标")
        metrics_layout = QHBoxLayout(metrics_group)
        
        self.metrics_checks: Dict[str, QCheckBox] = {}
        metrics = ['count', 'mean', 'std', 'min', 'max', 'median', 'sum']
        metric_labels = ['计数', '均值', '标准差', '最小值', '最大值', '中位数', '总和']
        
        for metric, label in zip(metrics, metric_labels):
            check = QCheckBox(label)
            check.setChecked(metric in ['mean', 'std', 'min', 'max'])
            self.metrics_checks[metric] = check
            metrics_layout.addWidget(check)
        
        layout.addWidget(metrics_group)
        
        # 统计结果表格
        result_group = QGroupBox("统计结果")
        result_layout = QVBoxLayout(result_group)
        
        self.stats_table = StatisticsTableWidget()
        result_layout.addWidget(self.stats_table)
        
        layout.addWidget(result_group, 1)
    
    def set_data(self, data: pd.DataFrame, x_column: str = ""):
        """设置数据"""
        self._data = data
        self._x_column = x_column
        self._update_statistics()
    
    def set_region(self, start: float, end: float):
        """设置统计区间"""
        self._current_region = (start, end)
        self._update_statistics()
    
    def _get_selected_metrics(self) -> List[str]:
        """获取选中的统计指标"""
        return [m for m, check in self.metrics_checks.items() if check.isChecked()]
    
    def _update_statistics(self):
        """更新统计结果"""
        if self._data is None:
            self.stats_table.set_statistics({})
            return
        
        # 筛选区间数据
        region_data = self._data
        if self._current_region and self._x_column:
            start, end = self._current_region
            if self._x_column in self._data.columns:
                mask = (self._data[self._x_column] >= start) & (self._data[self._x_column] <= end)
                region_data = self._data[mask]
        
        # 计算统计值
        selected_metrics = self._get_selected_metrics()
        if not selected_metrics:
            self.stats_table.set_statistics({})
            return
        
        # 只对数值列进行统计
        numeric_columns = region_data.select_dtypes(include=[np.number]).columns
        stats = {}
        
        for col in numeric_columns:
            col_stats = {}
            data = region_data[col].dropna()
            
            for metric in selected_metrics:
                if metric == 'count':
                    col_stats[metric] = len(data)
                elif metric == 'mean':
                    col_stats[metric] = data.mean()
                elif metric == 'std':
                    col_stats[metric] = data.std()
                elif metric == 'min':
                    col_stats[metric] = data.min()
                elif metric == 'max':
                    col_stats[metric] = data.max()
                elif metric == 'median':
                    col_stats[metric] = data.median()
                elif metric == 'sum':
                    col_stats[metric] = data.sum()
            
            stats[col] = col_stats
        
        self.stats_table.set_statistics(stats)

class AnalysisReportWidget(QWidget):
    """分析报告部件"""
    
    # 信号
    export_started = Signal()
    export_finished = Signal(str)  # 导出完成，返回文件路径
    export_progress = Signal(int)
    export_error = Signal(str)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._data: Optional[pd.DataFrame] = None
        self._chart_widget: Optional[ChartWidget] = None
        self._current_region: Optional[tuple] = None
        self._exporter = ReportExporter()
        self._setup_ui()
        self._connect_signals()
    
    def _setup_ui(self):
        """设置UI界面"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(10)
        
        # 创建分割器
        splitter = QSplitter(Qt.Vertical)
        
        # 上部：区间设置和统计
        top_panel = QWidget()
        top_layout = QVBoxLayout(top_panel)
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(10)
        
        # 1. 区间选择
        interval_group = QGroupBox("区间选择")
        interval_layout = QFormLayout(interval_group)
        
        self.interval_start = QDoubleSpinBox()
        self.interval_start.setRange(-1e18, 1e18)
        self.interval_start.setDecimals(6)
        interval_layout.addRow("起始X:", self.interval_start)
        
        self.interval_end = QDoubleSpinBox()
        self.interval_end.setRange(-1e18, 1e18)
        self.interval_end.setDecimals(6)
        interval_layout.addRow("结束X:", self.interval_end)
        
        self.analysis_x_combo = QComboBox()
        interval_layout.addRow("分析X轴:", self.analysis_x_combo)
        
        self.analysis_y_combo = QComboBox()
        interval_layout.addRow("分析Y轴:", self.analysis_y_combo)
        
        self.apply_interval_btn = QPushButton("应用区间")
        self.apply_interval_btn.clicked.connect(self._apply_interval)
        interval_layout.addRow(self.apply_interval_btn)
        
        top_layout.addWidget(interval_group)
        
        # 2. 统计显示
        self._stats_widget = IntervalStatisticsWidget()
        top_layout.addWidget(self._stats_widget)
        
        splitter.addWidget(top_panel)
        
        # 下部：报告编辑和导出
        bottom_panel = QWidget()
        bottom_layout = QVBoxLayout(bottom_panel)
        bottom_layout.setContentsMargins(0, 0, 0, 0)
        bottom_layout.setSpacing(10)
        
        # 报告内容编辑
        report_group = QGroupBox("报告内容")
        report_layout = QVBoxLayout(report_group)
        
        self.report_title = QLineEdit("实验数据分析报告")
        report_layout.addWidget(QLabel("报告标题:"))
        report_layout.addWidget(self.report_title)
        
        self.report_content = QTextEdit()
        self.report_content.setPlaceholderText("在此输入报告描述内容...")
        self.report_content.setMaximumHeight(100)
        report_layout.addWidget(self.report_content)
        
        # 报告选项
        options_layout = QHBoxLayout()
        self.include_chart_check = QCheckBox("包含图表")
        self.include_chart_check.setChecked(True)
        self.include_stats_check = QCheckBox("包含统计数据")
        self.include_stats_check.setChecked(True)
        self.include_raw_check = QCheckBox("包含原始数据摘要")
        self.include_raw_check.setChecked(False)
        
        options_layout.addWidget(self.include_chart_check)
        options_layout.addWidget(self.include_stats_check)
        options_layout.addWidget(self.include_raw_check)
        report_layout.addLayout(options_layout)
        
        bottom_layout.addWidget(report_group)
        
        # 导出按钮
        export_layout = QHBoxLayout()
        export_layout.addStretch()
        
        self.export_format_combo = QComboBox()
        self.export_format_combo.addItems(["HTML", "PDF", "Excel", "CSV"])
        export_layout.addWidget(QLabel("导出格式:"))
        export_layout.addWidget(self.export_format_combo)
        
        self.export_btn = QPushButton("导出报告")
        self.export_btn.clicked.connect(self._export_report)
        export_layout.addWidget(self.export_btn)
        
        bottom_layout.addLayout(export_layout)
        
        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        bottom_layout.addWidget(self.progress_bar)
        
        splitter.addWidget(bottom_panel)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        
        main_layout.addWidget(splitter)
    
    def _connect_signals(self):
        """连接信号"""
        self._exporter.export_started.connect(self._on_export_started)
        self._exporter.export_finished.connect(self._on_export_finished)
        self._exporter.export_progress.connect(self._on_export_progress)
        self._exporter.export_error.connect(self._on_export_error)
        
        # 统计指标改变时更新统计
        for check in self._stats_widget.metrics_checks.values():
            check.toggled.connect(self._on_metrics_changed)
    
    def set_chart_widget(self, chart_widget: ChartWidget):
        """关联图表部件，实现区间同步"""
        self._chart_widget = chart_widget
        chart_widget.region_selected.connect(self._on_region_updated)
        chart_widget.x_axis_combo.currentTextChanged.connect(self._on_x_axis_changed)
    
    def set_data(self, data: pd.DataFrame):
        """设置数据"""
        self._data = data
        
        # 更新列选择
        columns = list(data.columns)
        numeric_columns = [col for col in columns if pd.api.types.is_numeric_dtype(data[col])]
        
        self.analysis_x_combo.clear()
        self.analysis_y_combo.clear()
        
        self.analysis_x_combo.addItems(numeric_columns)
        self.analysis_y_combo.addItems(numeric_columns)
        
        # 默认选择
        if numeric_columns:
            self.analysis_x_combo.setCurrentIndex(0)
            if len(numeric_columns) > 1:
                self.analysis_y_combo.setCurrentIndex(1)
        
        # 更新统计部件
        x_col = self.analysis_x_combo.currentText()
        self._stats_widget.set_data(data, x_col)
    
    @Slot(float, float)
    def _on_region_updated(self, start: float, end: float):
        """图表区间更新处理"""
        self._current_region = (start, end)
        
        # 更新输入框
        self.interval_start.setValue(start)
        self.interval_end.setValue(end)
        
        # 更新统计结果
        self._stats_widget.set_region(start, end)
    
    @Slot(str)
    def _on_x_axis_changed(self, x_column: str):
        """X轴改变处理"""
        self.analysis_x_combo.setCurrentText(x_column)
        self._stats_widget.set_data(self._data, x_column)
    
    @Slot()
    def _on_metrics_changed(self):
        """统计指标改变处理"""
        self._stats_widget._update_statistics()
    
    @Slot()
    def _apply_interval(self):
        """应用区间设置"""
        start = self.interval_start.value()
        end = self.interval_end.value()
        
        if start >= end:
            QMessageBox.warning(self, "警告", "起始值必须小于结束值")
            return
        
        # 更新图表区间
        if self._chart_widget:
            self._chart_widget._chart_manager.set_region(start, end)
        
        # 更新统计
        self._stats_widget.set_region(start, end)
    
    @Slot()
    def _export_report(self):
        """导出报告"""
        if self._data is None:
            QMessageBox.warning(self, "警告", "没有可导出的数据")
            return
        
        # 获取导出路径
        fmt = self.export_format_combo.currentText().lower()
        filters = {
            'html': "HTML文件 (*.html)",
            'pdf': "PDF文件 (*.pdf)",
            'excel': "Excel文件 (*.xlsx)",
            'csv': "CSV文件 (*.csv)"
        }
        
        file_path, _ = QFileDialog.getSaveFileName(
            self, "导出报告", "", filters.get(fmt, "所有文件 (*)")
        )
        
        if not file_path:
            return
        
        # 准备报告数据
        report_data = ReportData(
            title=self.report_title.text(),
            content=self.report_content.toPlainText(),
            data=self._data,
            include_chart=self.include_chart_check.isChecked(),
            include_stats=self.include_stats_check.isChecked(),
            include_raw=self.include_raw_check.isChecked(),
            region=self._get_current_region(),
            selected_metrics=self._stats_widget._get_selected_metrics()
        )
        
        # 添加图表截图（如果需要）
        if self.include_chart_check.isChecked() and self._chart_widget:
            # 获取当前图表配置
            chart_data = self._chart_widget.get_visible_data()
            report_data.chart_data = chart_data
        
        # 开始导出
        self._exporter.export_async(report_data, file_path, fmt)
    
    def _get_current_region(self) -> Optional[tuple]:
        """获取当前选中的区间"""
        if self._chart_widget:
            return self._chart_widget.get_current_region()
        return None
    
    @Slot()
    def _on_export_started(self):
        """导出开始"""
        self.export_started.emit()
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.export_btn.setEnabled(False)
    
    @Slot(str)
    def _on_export_finished(self, file_path: str):
        """导出完成"""
        self.export_finished.emit(file_path)
        self.progress_bar.setValue(100)
        self.export_btn.setEnabled(True)
        
        QMessageBox.information(
            self, "导出成功",
            f"报告已成功导出到：\n{file_path}\n\n是否打开文件？",
            QMessageBox.Yes | QMessageBox.No
        )
        
        QTimer.singleShot(2000, lambda: self.progress_bar.setVisible(False))
    
    @Slot(int)
    def _on_export_progress(self, progress: int):
        """导出进度更新"""
        self.progress_bar.setValue(progress)
        self.export_progress.emit(progress)
    
    @Slot(str)
    def _on_export_error(self, error: str):
        """导出错误"""
        self.export_error.emit(error)
        self.progress_bar.setVisible(False)
        self.export_btn.setEnabled(True)
        
        QMessageBox.critical(self, "导出失败", f"报告导出失败：\n{error}")
