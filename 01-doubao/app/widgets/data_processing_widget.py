#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据处理部件
提供数据清洗、转换等功能
"""
import pandas as pd
import numpy as np
from typing import Optional, Dict, List, Any
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, 
                               QLabel, QTableWidget, QTableWidgetItem, QHeaderView,
                               QGroupBox, QFormLayout, QSpinBox, QComboBox,
                               QCheckBox, QScrollArea, QFrame, QProgressBar,
                               QDoubleSpinBox, QLineEdit, QListWidget, QListWidgetItem,
                               QDialog, QDialogButtonBox)
from PySide6.QtCore import Qt, Signal, Slot
from PySide6.QtGui import QColor

from app.core.data_processor import DataProcessor
from app.utils.helpers import (show_error_message, show_warning_message,
                               detect_time_column, detect_numeric_columns)

class ProcessingPipelineWidget(QWidget):
    """处理管道部件 - 显示已添加的处理步骤"""
    step_removed = Signal(int)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._steps: List[Dict[str, Any]] = []
        self._init_ui()
    
    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(5)
        
        self._list_widget = QListWidget()
        self._list_widget.setSelectionMode(QListWidget.SingleSelection)
        layout.addWidget(self._list_widget)
        
        btn_layout = QHBoxLayout()
        self._remove_btn = QPushButton("移除选中步骤")
        self._remove_btn.clicked.connect(self._remove_selected_step)
        self._clear_btn = QPushButton("清空所有步骤")
        self._clear_btn.clicked.connect(self._clear_steps)
        btn_layout.addWidget(self._remove_btn)
        btn_layout.addWidget(self._clear_btn)
        layout.addLayout(btn_layout)
    
    def add_step(self, step_type: str, params: Dict[str, Any], description: str):
        """添加处理步骤"""
        step = {
            'type': step_type,
            'params': params,
            'description': description
        }
        self._steps.append(step)
        self._update_list()
    
    def get_steps(self) -> List[Dict[str, Any]]:
        """获取所有处理步骤"""
        return [{'type': s['type'], 'params': s['params']} for s in self._steps]
    
    def _update_list(self):
        """更新列表显示"""
        self._list_widget.clear()
        for i, step in enumerate(self._steps):
            item = QListWidgetItem(f"{i+1}. {step['description']}")
            item.setData(Qt.UserRole, i)
            self._list_widget.addItem(item)
    
    def _remove_selected_step(self):
        """移除选中的步骤"""
        current_row = self._list_widget.currentRow()
        if current_row >= 0:
            del self._steps[current_row]
            self._update_list()
            self.step_removed.emit(current_row)
    
    def _clear_steps(self):
        """清空所有步骤"""
        self._steps.clear()
        self._update_list()

class DataProcessingWidget(QWidget):
    """数据处理主部件"""
    data_processed = Signal(pd.DataFrame)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._data_processor = DataProcessor()
        self._original_data: Optional[pd.DataFrame] = None
        self._processed_data: Optional[pd.DataFrame] = None
        self._init_ui()
        self._setup_connections()
    
    def _init_ui(self):
        """初始化UI"""
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)
        
        # 左侧：处理操作面板
        left_panel = QScrollArea()
        left_panel.setWidgetResizable(True)
        left_panel.setFrameShape(QFrame.NoFrame)
        left_content = QWidget()
        left_layout = QVBoxLayout(left_content)
        left_layout.setSpacing(15)
        
        # 1. 缺失值处理
        missing_group = QGroupBox("缺失值处理")
        missing_layout = QFormLayout(missing_group)
        
        self._missing_strategy = QComboBox()
        self._missing_strategy.addItems([
            ('drop', '删除包含缺失值的行'),
            ('fill', '填充缺失值'),
            ('interpolate', '线性插值')
        ])
        missing_layout.addRow("处理策略:", self._missing_strategy)
        
        self._missing_columns = QLineEdit()
        self._missing_columns.setPlaceholderText("留空表示所有列，多列用逗号分隔")
        missing_layout.addRow("目标列:", self._missing_columns)
        
        self._missing_fill_value = QLineEdit()
        self._missing_fill_value.setPlaceholderText("数值列默认用均值，非数值列默认用众数")
        missing_layout.addRow("填充值:", self._missing_fill_value)
        
        self._add_missing_btn = QPushButton("添加到处理管道")
        missing_layout.addRow(self._add_missing_btn)
        left_layout.addWidget(missing_group)
        
        # 2. 异常值过滤
        outlier_group = QGroupBox("异常值过滤")
        outlier_layout = QFormLayout(outlier_group)
        
        self._outlier_method = QComboBox()
        self._outlier_method.addItems([
            ('iqr', '四分位距法 (IQR)'),
            ('zscore', 'Z分数法'),
            ('std', '标准差法')
        ])
        outlier_layout.addRow("过滤方法:", self._outlier_method)
        
        self._outlier_threshold = QDoubleSpinBox()
        self._outlier_threshold.setRange(0.1, 10.0)
        self._outlier_threshold.setValue(1.5)
        self._outlier_threshold.setSingleStep(0.1)
        outlier_layout.addRow("阈值:", self._outlier_threshold)
        
        self._outlier_columns = QLineEdit()
        self._outlier_columns.setPlaceholderText("留空表示所有数值列")
        outlier_layout.addRow("目标列:", self._outlier_columns)
        
        self._add_outlier_btn = QPushButton("添加到处理管道")
        outlier_layout.addRow(self._add_outlier_btn)
        left_layout.addWidget(outlier_group)
        
        # 3. 数据平滑
        smooth_group = QGroupBox("数据平滑")
        smooth_layout = QFormLayout(smooth_group)
        
        self._smooth_method = QComboBox()
        self._smooth_method.addItems([
            ('savgol', 'Savitzky-Golay滤波'),
            ('rolling', '滚动平均'),
            ('ewm', '指数加权平均')
        ])
        smooth_layout.addRow("平滑方法:", self._smooth_method)
        
        self._smooth_window = QSpinBox()
        self._smooth_window.setRange(3, 101)
        self._smooth_window.setValue(5)
        self._smooth_window.setSingleStep(2)
        smooth_layout.addRow("窗口大小:", self._smooth_window)
        
        self._smooth_columns = QLineEdit()
        self._smooth_columns.setPlaceholderText("留空表示所有数值列")
        smooth_layout.addRow("目标列:", self._smooth_columns)
        
        self._add_smooth_btn = QPushButton("添加到处理管道")
        smooth_layout.addRow(self._add_smooth_btn)
        left_layout.addWidget(smooth_group)
        
        # 4. 单位换算
        unit_group = QGroupBox("单位换算")
        unit_layout = QFormLayout(unit_group)
        
        self._unit_column = QComboBox()
        unit_layout.addRow("目标列:", self._unit_column)
        
        self._unit_factor = QDoubleSpinBox()
        self._unit_factor.setRange(-1000, 1000)
        self._unit_factor.setValue(1.0)
        self._unit_factor.setSingleStep(0.1)
        unit_layout.addRow("转换系数:", self._unit_factor)
        
        self._unit_new_name = QLineEdit()
        self._unit_new_name.setPlaceholderText("留空表示覆盖原列")
        unit_layout.addRow("新列名:", self._unit_new_name)
        
        self._add_unit_btn = QPushButton("添加到处理管道")
        unit_layout.addRow(self._add_unit_btn)
        left_layout.addWidget(unit_group)
        
        # 5. 时间对齐
        time_group = QGroupBox("时间对齐")
        time_layout = QFormLayout(time_group)
        
        self._time_column = QComboBox()
        time_layout.addRow("时间列:", self._time_column)
        
        self._time_freq = QComboBox()
        self._time_freq.addItems([
            ('100ms', '100毫秒'),
            ('500ms', '500毫秒'),
            ('1S', '1秒'),
            ('5S', '5秒'),
            ('10S', '10秒'),
            ('1T', '1分钟'),
            ('5T', '5分钟')
        ])
        time_layout.addRow("采样频率:", self._time_freq)
        
        self._add_time_btn = QPushButton("添加到处理管道")
        time_layout.addRow(self._add_time_btn)
        left_layout.addWidget(time_group)
        
        # 6. 列选择和重命名
        column_group = QGroupBox("列操作")
        column_layout = QFormLayout(column_group)
        
        self._select_columns = QLineEdit()
        self._select_columns.setPlaceholderText("输入要保留的列名，用逗号分隔")
        column_layout.addRow("选择列:", self._select_columns)
        
        self._rename_columns = QLineEdit()
        self._rename_columns.setPlaceholderText("格式: 旧名1=新名1,旧名2=新名2")
        column_layout.addRow("重命名:", self._rename_columns)
        
        self._add_column_btn = QPushButton("添加到处理管道")
        column_layout.addRow(self._add_column_btn)
        left_layout.addWidget(column_group)
        
        left_layout.addStretch()
        left_panel.setWidget(left_content)
        
        # 中间：处理管道和执行按钮
        mid_layout = QVBoxLayout()
        
        pipeline_group = QGroupBox("处理管道")
        pipeline_layout = QVBoxLayout(pipeline_group)
        
        self._pipeline_widget = ProcessingPipelineWidget()
        pipeline_layout.addWidget(self._pipeline_widget)
        
        mid_layout.addWidget(pipeline_group)
        
        # 执行按钮
        self._execute_btn = QPushButton("执行处理")
        self._execute_btn.setStyleSheet("height: 40px; font-weight: bold;")
        self._execute_btn.setEnabled(False)
        mid_layout.addWidget(self._execute_btn)
        
        self._reset_btn = QPushButton("重置为原始数据")
        mid_layout.addWidget(self._reset_btn)
        
        # 进度条
        self._progress_bar = QProgressBar()
        self._progress_bar.setVisible(False)
        mid_layout.addWidget(self._progress_bar)
        
        # 右侧：处理前后数据对比
        right_layout = QVBoxLayout()
        
        # 数据统计
        stats_group = QGroupBox("数据统计")
        stats_layout = QFormLayout(stats_group)
        
        self._original_rows_label = QLabel("0")
        self._original_cols_label = QLabel("0")
        self._processed_rows_label = QLabel("0")
        self._processed_cols_label = QLabel("0")
        
        stats_layout.addRow("原始数据行数:", self._original_rows_label)
        stats_layout.addRow("原始数据列数:", self._original_cols_label)
        stats_layout.addRow("处理后行数:", self._processed_rows_label)
        stats_layout.addRow("处理后列数:", self._processed_cols_label)
        
        right_layout.addWidget(stats_group)
        
        # 数据预览表格
        preview_group = QGroupBox("处理后数据预览")
        preview_layout = QVBoxLayout(preview_group)
        
        self._preview_table = QTableWidget()
        self._preview_table.setAlternatingRowColors(True)
        self._preview_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        preview_layout.addWidget(self._preview_table)
        
        right_layout.addWidget(preview_group)
        
        # 组装主布局
        main_layout.addWidget(left_panel, 1)
        main_layout.addLayout(mid_layout, 1)
        main_layout.addLayout(right_layout, 2)
    
    def _setup_connections(self):
        """设置信号连接"""
        self._add_missing_btn.clicked.connect(self._add_missing_step)
        self._add_outlier_btn.clicked.connect(self._add_outlier_step)
        self._add_smooth_btn.clicked.connect(self._add_smooth_step)
        self._add_unit_btn.clicked.connect(self._add_unit_step)
        self._add_time_btn.clicked.connect(self._add_time_step)
        self._add_column_btn.clicked.connect(self._add_column_step)
        
        self._execute_btn.clicked.connect(self._execute_processing)
        self._reset_btn.clicked.connect(self._reset_data)
    
    def set_original_data(self, data: pd.DataFrame):
        """设置原始数据"""
        self._original_data = data
        self._processed_data = data.copy()
        
        # 更新UI
        self._original_rows_label.setText(str(len(data)))
        self._original_cols_label.setText(str(len(data.columns)))
        self._processed_rows_label.setText(str(len(data)))
        self._processed_cols_label.setText(str(len(data.columns)))
        
        # 更新列选择下拉框
        columns = data.columns.tolist()
        self._unit_column.clear()
        self._unit_column.addItems(columns)
        
        self._time_column.clear()
        time_col = detect_time_column(data)
        if time_col:
            self._time_column.addItem(time_col)
        self._time_column.addItems([c for c in columns if c != time_col])
        
        self._show_preview_data(data)
        self._execute_btn.setEnabled(True)
    
    def _show_preview_data(self, df: pd.DataFrame, max_rows: int = 100):
        """显示预览数据"""
        display_df = df.head(max_rows)
        self._preview_table.clear()
        self._preview_table.setRowCount(len(display_df))
        self._preview_table.setColumnCount(len(display_df.columns))
        
        # 设置表头
        headers = [str(col) for col in display_df.columns]
        self._preview_table.setHorizontalHeaderLabels(headers)
        
        # 填充数据
        for row in range(len(display_df)):
            for col in range(len(display_df.columns)):
                value = display_df.iloc[row, col]
                item = QTableWidgetItem(str(value))
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                self._preview_table.setItem(row, col, item)
        
        self._preview_table.resizeColumnsToContents()
    
    def _parse_columns(self, columns_text: str) -> Optional[List[str]]:
        """解析列名字符串"""
        if not columns_text.strip():
            return None
        return [col.strip() for col in columns_text.split(',') if col.strip()]
    
    @Slot()
    def _add_missing_step(self):
        """添加缺失值处理步骤"""
        strategy, _ = self._missing_strategy.currentData() or self._missing_strategy.currentText()
        columns = self._parse_columns(self._missing_columns.text())
        fill_value = self._missing_fill_value.text().strip()
        
        params = {'strategy': strategy, 'columns': columns}
        if fill_value:
            try:
                params['fill_value'] = float(fill_value)
            except:
                params['fill_value'] = fill_value
        
        description = f"缺失值处理: {strategy}"
        if columns:
            description += f" (列: {', '.join(columns[:3])})"
        
        self._pipeline_widget.add_step('handle_missing', params, description)
    
    @Slot()
    def _add_outlier_step(self):
        """添加异常值过滤步骤"""
        method, _ = self._outlier_method.currentData() or self._outlier_method.currentText()
        threshold = self._outlier_threshold.value()
        columns = self._parse_columns(self._outlier_columns.text())
        
        params = {'method': method, 'threshold': threshold, 'columns': columns}
        
        description = f"异常值过滤: {method} (阈值: {threshold})"
        if columns:
            description += f" (列: {', '.join(columns[:3])})"
        
        self._pipeline_widget.add_step('filter_outliers', params, description)
    
    @Slot()
    def _add_smooth_step(self):
        """添加数据平滑步骤"""
        method, _ = self._smooth_method.currentData() or self._smooth_method.currentText()
        window = self._smooth_window.value()
        columns = self._parse_columns(self._smooth_columns.text())
        
        params = {'method': method, 'window_size': window, 'columns': columns}
        
        description = f"数据平滑: {method} (窗口: {window})"
        if columns:
            description += f" (列: {', '.join(columns[:3])})"
        
        self._pipeline_widget.add_step('smooth', params, description)
    
    @Slot()
    def _add_unit_step(self):
        """添加单位换算步骤"""
        column = self._unit_column.currentText()
        factor = self._unit_factor.value()
        new_column = self._unit_new_name.text().strip() or None
        
        params = {'column': column, 'conversion_factor': factor, 'new_column': new_column}
        
        description = f"单位换算: {column} × {factor}"
        if new_column:
            description += f" → {new_column}"
        
        self._pipeline_widget.add_step('convert_units', params, description)
    
    @Slot()
    def _add_time_step(self):
        """添加时间对齐步骤"""
        time_column = self._time_column.currentText()
        freq, _ = self._time_freq.currentData() or self._time_freq.currentText()
        
        params = {'time_column': time_column, 'freq': freq}
        
        description = f"时间对齐: {time_column} (频率: {freq})"
        
        self._pipeline_widget.add_step('align_time', params, description)
    
    @Slot()
    def _add_column_step(self):
        """添加列操作步骤"""
        select_columns = self._parse_columns(self._select_columns.text())
        rename_text = self._rename_columns.text().strip()
        
        if select_columns:
            params = {'columns': select_columns}
            description = f"选择列: {', '.join(select_columns[:3])}"
            if len(select_columns) > 3:
                description += "..."
            self._pipeline_widget.add_step('select_columns', params, description)
        
        if rename_text:
            mapping = {}
            for pair in rename_text.split(','):
                if '=' in pair:
                    old, new = pair.split('=', 1)
                    mapping[old.strip()] = new.strip()
            if mapping:
                params = {'mapping': mapping}
                description = f"重命名列: {len(mapping)} 个"
                self._pipeline_widget.add_step('rename_columns', params, description)
    
    @Slot()
    def _execute_processing(self):
        """执行数据处理"""
        if self._original_data is None:
            show_warning_message(self, "警告", "请先导入数据")
            return
        
        steps = self._pipeline_widget.get_steps()
        if not steps:
            show_warning_message(self, "警告", "请先添加处理步骤")
            return
        
        self._progress_bar.setVisible(True)
        self._progress_bar.setRange(0, 0)
        self._execute_btn.setEnabled(False)
        
        self._data_processor.process_async(
            self._original_data,
            steps,
            callback=self._on_processing_finished,
            error_callback=self._on_processing_error
        )
    
    @Slot(object)
    def _on_processing_finished(self, result: pd.DataFrame):
        """处理完成"""
        self._progress_bar.setVisible(False)
        self._execute_btn.setEnabled(True)
        
        self._processed_data = result
        self._processed_rows_label.setText(str(len(result)))
        self._processed_cols_label.setText(str(len(result.columns)))
        self._show_preview_data(result)
        
        self.data_processed.emit(result)
        
        show_error_message(
            self,
            "处理完成",
            f"数据处理完成，剩余 {len(result)} 行数据"
        )
    
    @Slot(str)
    def _on_processing_error(self, error_msg: str):
        """处理错误"""
        self._progress_bar.setVisible(False)
        self._execute_btn.setEnabled(True)
        
        show_error_message(
            self,
            "处理失败",
            f"错误信息: {error_msg}"
        )
    
    @Slot()
    def _reset_data(self):
        """重置为原始数据"""
        if self._original_data is not None:
            self._processed_data = self._original_data.copy()
            self._processed_rows_label.setText(str(len(self._original_data)))
            self._processed_cols_label.setText(str(len(self._original_data.columns)))
            self._show_preview_data(self._original_data)
            self.data_processed.emit(self._original_data)
    
    def get_processed_data(self) -> Optional[pd.DataFrame]:
        """获取处理后的数据"""
        return self._processed_data
