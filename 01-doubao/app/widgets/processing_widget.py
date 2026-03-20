#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据处理部件 - 数据清洗、转换
"""
import pandas as pd
import numpy as np
from typing import Optional, Dict, List, Any
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
                               QLabel, QGroupBox, QFormLayout, QComboBox,
                               QCheckBox, QScrollArea, QFrame, QTableWidget,
                               QTableWidgetItem, QHeaderView, QProgressBar,
                               QMessageBox, QSpinBox, QDoubleSpinBox,
                               QListWidget, QListWidgetItem, QButtonGroup,
                               QRadioButton, QLineEdit, QGridLayout, QSplitter)
from PySide6.QtCore import Qt, Signal, Slot, QThread, QTimer
from PySide6.QtGui import QColor, QFont, QBrush

from app.core.data_processor import DataProcessor

class ProcessingOperationItem(QWidget):
    """处理操作列表项"""
    
    removed = Signal(int)  # 移除信号，携带索引
    
    def __init__(self, op_type: str, op_params: Dict[str, Any], index: int, parent=None):
        super().__init__(parent)
        self.op_type = op_type
        self.op_params = op_params
        self.index = index
        self._setup_ui()
    
    def _setup_ui(self):
        """设置UI界面"""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(5, 2, 5, 2)
        layout.setSpacing(8)
        
        # 操作类型标签
        type_labels = {
            'handle_missing': '缺失值处理',
            'filter_outliers': '异常值过滤',
            'smooth': '数据平滑',
            'convert_units': '单位换算',
            'align_time': '时间对齐',
            'select_columns': '选择列',
            'rename_columns': '重命名列',
            'drop_duplicates': '删除重复'
        }
        type_label = QLabel(type_labels.get(self.op_type, self.op_type))
        type_label.setFont(QFont("", 9, QFont.Bold))
        layout.addWidget(type_label, 1)
        
        # 参数摘要
        params_text = self._get_params_summary()
        params_label = QLabel(params_text)
        params_label.setStyleSheet("color: #666; font-size: 8pt;")
        layout.addWidget(params_label, 2)
        
        # 移除按钮
        remove_btn = QPushButton("×")
        remove_btn.setFixedSize(20, 20)
        remove_btn.setStyleSheet("""
            QPushButton {
                color: #ff4444;
                border: none;
                font-weight: bold;
                font-size: 14px;
            }
            QPushButton:hover {
                color: #cc0000;
            }
        """)
        remove_btn.clicked.connect(lambda: self.removed.emit(self.index))
        layout.addWidget(remove_btn)
    
    def _get_params_summary(self) -> str:
        """获取参数摘要文本"""
        if self.op_type == 'handle_missing':
            strategy = self.op_params.get('strategy', 'drop')
            return f"策略: {strategy}"
        elif self.op_type == 'filter_outliers':
            method = self.op_params.get('method', 'iqr')
            threshold = self.op_params.get('threshold', 1.5)
            return f"方法: {method}, 阈值: {threshold}"
        elif self.op_type == 'smooth':
            method = self.op_params.get('method', 'savgol')
            window = self.op_params.get('window_size', 5)
            return f"方法: {method}, 窗口: {window}"
        elif self.op_type == 'convert_units':
            factor = self.op_params.get('conversion_factor', 1.0)
            return f"系数: {factor}"
        return ""

class ProcessingWidget(QWidget):
    """数据处理部件"""
    
    # 信号
    processing_started = Signal()
    processing_finished = Signal(object)  # 处理完成，返回处理后的DataFrame
    processing_progress = Signal(int)
    processing_error = Signal(str)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._data: Optional[pd.DataFrame] = None
        self._processor = DataProcessor()
        self._operations: List[Dict[str, Any]] = []
        self._setup_ui()
        self._connect_signals()
    
    def _setup_ui(self):
        """设置UI界面"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(10)
        
        # 创建分割器
        splitter = QSplitter(Qt.Horizontal)
        
        # 左侧：处理操作配置
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(10)
        
        # 1. 缺失值处理
        missing_group = QGroupBox("缺失值处理")
        missing_layout = QFormLayout(missing_group)
        
        self.missing_strategy = QComboBox()
        self.missing_strategy.addItems(['drop', 'fill', 'interpolate'])
        self.missing_strategy.setItemText(0, '删除行')
        self.missing_strategy.setItemText(1, '填充值')
        self.missing_strategy.setItemText(2, '插值')
        missing_layout.addRow("处理策略:", self.missing_strategy)
        
        self.add_missing_btn = QPushButton("添加到处理队列")
        self.add_missing_btn.clicked.connect(self._add_missing_operation)
        missing_layout.addRow(self.add_missing_btn)
        
        left_layout.addWidget(missing_group)
        
        # 2. 异常值过滤
        outlier_group = QGroupBox("异常值过滤")
        outlier_layout = QFormLayout(outlier_group)
        
        self.outlier_method = QComboBox()
        self.outlier_method.addItems(['iqr', 'zscore', 'std'])
        self.outlier_method.setItemText(0, 'IQR四分位法')
        self.outlier_method.setItemText(1, 'Z-Score法')
        self.outlier_method.setItemText(2, '标准差法')
        outlier_layout.addRow("检测方法:", self.outlier_method)
        
        self.outlier_threshold = QDoubleSpinBox()
        self.outlier_threshold.setRange(0.1, 10.0)
        self.outlier_threshold.setValue(1.5)
        self.outlier_threshold.setSingleStep(0.1)
        outlier_layout.addRow("阈值:", self.outlier_threshold)
        
        self.add_outlier_btn = QPushButton("添加到处理队列")
        self.add_outlier_btn.clicked.connect(self._add_outlier_operation)
        outlier_layout.addRow(self.add_outlier_btn)
        
        left_layout.addWidget(outlier_group)
        
        # 3. 数据平滑
        smooth_group = QGroupBox("数据平滑")
        smooth_layout = QFormLayout(smooth_group)
        
        self.smooth_method = QComboBox()
        self.smooth_method.addItems(['savgol', 'rolling', 'ewm'])
        self.smooth_method.setItemText(0, 'Savitzky-Golay')
        self.smooth_method.setItemText(1, '移动平均')
        self.smooth_method.setItemText(2, '指数加权')
        smooth_layout.addRow("平滑方法:", self.smooth_method)
        
        self.smooth_window = QSpinBox()
        self.smooth_window.setRange(3, 101)
        self.smooth_window.setValue(5)
        self.smooth_window.setSingleStep(2)
        smooth_layout.addRow("窗口大小:", self.smooth_window)
        
        self.add_smooth_btn = QPushButton("添加到处理队列")
        self.add_smooth_btn.clicked.connect(self._add_smooth_operation)
        smooth_layout.addRow(self.add_smooth_btn)
        
        left_layout.addWidget(smooth_group)
        
        # 4. 快速处理按钮
        quick_group = QGroupBox("快速处理")
        quick_layout = QVBoxLayout(quick_group)
        
        self.quick_process_btn = QPushButton("一键清洗（推荐）")
        self.quick_process_btn.clicked.connect(self._quick_clean)
        quick_layout.addWidget(self.quick_process_btn)
        
        left_layout.addWidget(quick_group)
        
        left_layout.addStretch()
        
        # 右侧：处理队列和预览
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(10)
        
        # 处理队列
        queue_group = QGroupBox("处理队列")
        queue_layout = QVBoxLayout(queue_group)
        
        self.operation_list = QListWidget()
        queue_layout.addWidget(self.operation_list)
        
        # 队列操作按钮
        queue_btn_layout = QHBoxLayout()
        self.clear_queue_btn = QPushButton("清空队列")
        self.clear_queue_btn.clicked.connect(self._clear_queue)
        queue_btn_layout.addWidget(self.clear_queue_btn)
        queue_btn_layout.addStretch()
        
        self.process_btn = QPushButton("执行处理")
        self.process_btn.clicked.connect(self._execute_processing)
        self.process_btn.setEnabled(False)
        queue_btn_layout.addWidget(self.process_btn)
        
        queue_layout.addLayout(queue_btn_layout)
        right_layout.addWidget(queue_group)
        
        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        right_layout.addWidget(self.progress_bar)
        
        # 数据预览
        preview_group = QGroupBox("数据预览")
        preview_layout = QVBoxLayout(preview_group)
        
        self.preview_table = QTableWidget()
        self.preview_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.preview_table.setAlternatingRowColors(True)
        self.preview_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        preview_layout.addWidget(self.preview_table)
        
        right_layout.addWidget(preview_group, 1)
        
        # 添加到分割器
        splitter.addWidget(left_panel)
        splitter.addWidget(right_panel)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 2)
        
        main_layout.addWidget(splitter)
    
    def _connect_signals(self):
        """连接信号"""
        self._processor.processing_started.connect(self._on_processing_started)
        self._processor.processing_finished.connect(self._on_processing_finished)
        self._processor.processing_progress.connect(self._on_processing_progress)
        self._processor.processing_error.connect(self._on_processing_error)
    
    def set_data(self, data: pd.DataFrame):
        """设置待处理数据"""
        self._data = data
        self._update_preview(data)
        self.process_btn.setEnabled(len(self._operations) > 0)
    
    def _update_preview(self, data: pd.DataFrame, max_rows: int = 50):
        """更新数据预览"""
        if data is None or data.empty:
            self.preview_table.setRowCount(0)
            self.preview_table.setColumnCount(0)
            return
        
        preview_data = data.head(max_rows)
        
        self.preview_table.setRowCount(len(preview_data))
        self.preview_table.setColumnCount(len(data.columns))
        self.preview_table.setHorizontalHeaderLabels(data.columns)
        
        for row in range(len(preview_data)):
            for col in range(len(data.columns)):
                value = preview_data.iloc[row, col]
                item = QTableWidgetItem(str(value))
                item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                self.preview_table.setItem(row, col, item)
    
    def _add_operation(self, op_type: str, params: Dict[str, Any]):
        """添加处理操作"""
        operation = {'type': op_type, 'params': params}
        self._operations.append(operation)
        self._update_operation_list()
        self.process_btn.setEnabled(True)
    
    def _update_operation_list(self):
        """更新操作列表显示"""
        self.operation_list.clear()
        
        for i, op in enumerate(self._operations):
            item = QListWidgetItem(self.operation_list)
            widget = ProcessingOperationItem(op['type'], op['params'], i)
            widget.removed.connect(self._remove_operation)
            
            item.setSizeHint(widget.sizeHint())
            self.operation_list.setItemWidget(item, widget)
    
    @Slot(int)
    def _remove_operation(self, index: int):
        """移除指定操作"""
        if 0 <= index < len(self._operations):
            del self._operations[index]
            self._update_operation_list()
            self.process_btn.setEnabled(len(self._operations) > 0)
    
    @Slot()
    def _clear_queue(self):
        """清空处理队列"""
        self._operations.clear()
        self._update_operation_list()
        self.process_btn.setEnabled(False)
    
    @Slot()
    def _add_missing_operation(self):
        """添加缺失值处理操作"""
        params = {
            'strategy': self.missing_strategy.currentText()
        }
        self._add_operation('handle_missing', params)
    
    @Slot()
    def _add_outlier_operation(self):
        """添加异常值过滤操作"""
        params = {
            'method': self.outlier_method.currentText(),
            'threshold': self.outlier_threshold.value()
        }
        self._add_operation('filter_outliers', params)
    
    @Slot()
    def _add_smooth_operation(self):
        """添加数据平滑操作"""
        params = {
            'method': self.smooth_method.currentText(),
            'window_size': self.smooth_window.value()
        }
        self._add_operation('smooth', params)
    
    @Slot()
    def _quick_clean(self):
        """一键清洗：应用推荐的处理流程"""
        if self._data is None:
            QMessageBox.warning(self, "警告", "请先导入数据")
            return
        
        self._operations = [
            {'type': 'handle_missing', 'params': {'strategy': 'interpolate'}},
            {'type': 'filter_outliers', 'params': {'method': 'iqr', 'threshold': 1.5}},
            {'type': 'smooth', 'params': {'method': 'savgol', 'window_size': 5}}
        ]
        self._update_operation_list()
        self.process_btn.setEnabled(True)
        
        QMessageBox.information(self, "提示", "已添加推荐的清洗步骤：\n1. 缺失值插值\n2. IQR异常值过滤\n3. Savitzky-Golay平滑")
    
    @Slot()
    def _execute_processing(self):
        """执行数据处理"""
        if self._data is None:
            QMessageBox.warning(self, "警告", "请先导入数据")
            return
        
        if not self._operations:
            QMessageBox.warning(self, "警告", "请先添加处理操作")
            return
        
        # 开始异步处理
        self._processor.process_async(
            data=self._data,
            operations=self._operations,
            callback=self._on_processing_success,
            error_callback=self._on_processing_failed
        )
    
    def start_processing(self, operations: Optional[List[Dict[str, Any]]] = None):
        """开始处理数据（供外部调用）"""
        if operations:
            self._operations = operations
            self._update_operation_list()
        
        self._execute_processing()
    
    @Slot()
    def _on_processing_started(self):
        """处理开始"""
        self.processing_started.emit()
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.process_btn.setEnabled(False)
        self.clear_queue_btn.setEnabled(False)
    
    @Slot(object)
    def _on_processing_finished(self, result):
        """处理完成"""
        self._update_preview(result)
        self.processing_finished.emit(result)
        
        self.progress_bar.setValue(100)
        self.process_btn.setEnabled(True)
        self.clear_queue_btn.setEnabled(True)
        
        QTimer.singleShot(2000, lambda: self.progress_bar.setVisible(False))
    
    @Slot(int)
    def _on_processing_progress(self, progress):
        """处理进度更新"""
        self.progress_bar.setValue(progress)
        self.processing_progress.emit(progress)
    
    @Slot(str)
    def _on_processing_error(self, error):
        """处理错误"""
        self.processing_error.emit(error)
        
        self.progress_bar.setVisible(False)
        self.process_btn.setEnabled(True)
        self.clear_queue_btn.setEnabled(True)
        
        QMessageBox.critical(self, "处理错误", f"数据处理失败：\n{error}")
    
    @Slot(object)
    def _on_processing_success(self, result):
        """处理成功回调"""
        pass
    
    @Slot(str)
    def _on_processing_failed(self, error):
        """处理失败回调"""
        pass
