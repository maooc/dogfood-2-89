#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
对话框组件 - 数据清洗、单位换算、时间对齐等
"""

from typing import List, Optional, Dict, Tuple
import pandas as pd
import numpy as np

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
    QComboBox, QLineEdit, QPushButton, QFormLayout,
    QGroupBox, QDialogButtonBox, QTableWidget, QTableWidgetItem,
    QTabWidget, QWidget, QSpinBox, QDoubleSpinBox,
    QCheckBox, QGridLayout, QHeaderView, QAbstractItemView,
    QMessageBox, QListWidget, QListWidgetItem, QSplitter
)
from PySide6.QtCore import Qt, Signal


class CleaningDialog(QDialog):
    """数据清洗对话框 - 完整版"""
    
    def __init__(self, columns: List[str], parent=None):
        super().__init__(parent)
        self.columns = columns
        self.setWindowTitle("数据清洗")
        self.setMinimumSize(600, 500)
        self._setup_ui()
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        # 创建标签页
        tabs = QTabWidget()
        
        # ===== 缺失值处理标签页 =====
        missing_tab = QWidget()
        missing_layout = QFormLayout(missing_tab)
        
        self._combo_missing_method = QComboBox()
        self._combo_missing_method.addItems([
            "不处理", "删除行", "填充", "前向填充", "后向填充", "插值"
        ])
        missing_layout.addRow("处理方法:", self._combo_missing_method)
        
        self._txt_fill_value = QLineEdit()
        self._txt_fill_value.setPlaceholderText("填充值 (仅填充方法使用)")
        missing_layout.addRow("填充值:", self._txt_fill_value)
        
        self._chk_missing_columns = self._create_column_checkboxes()
        missing_layout.addRow("处理列:", self._chk_missing_columns)
        
        tabs.addTab(missing_tab, "缺失值处理")
        
        # ===== 异常值处理标签页 =====
        outlier_tab = QWidget()
        outlier_layout = QFormLayout(outlier_tab)
        
        self._combo_outlier_method = QComboBox()
        self._combo_outlier_method.addItems([
            "不处理", "IQR 方法", "Z-Score 方法", "修正 Z-Score"
        ])
        outlier_layout.addRow("检测方法:", self._combo_outlier_method)
        
        self._spin_outlier_threshold = QDoubleSpinBox()
        self._spin_outlier_threshold.setRange(1.0, 10.0)
        self._spin_outlier_threshold.setValue(3.0)
        self._spin_outlier_threshold.setSingleStep(0.5)
        outlier_layout.addRow("阈值:", self._spin_outlier_threshold)
        
        self._chk_outlier_columns = self._create_column_checkboxes()
        outlier_layout.addRow("处理列:", self._chk_outlier_columns)
        
        tabs.addTab(outlier_tab, "异常值处理")
        
        # ===== 平滑处理标签页 =====
        smooth_tab = QWidget()
        smooth_layout = QFormLayout(smooth_tab)
        
        self._combo_smooth_method = QComboBox()
        self._combo_smooth_method.addItems([
            "不处理", "移动平均", "Savitzky-Golay", "高斯滤波"
        ])
        smooth_layout.addRow("平滑方法:", self._combo_smooth_method)
        
        self._spin_smooth_window = QSpinBox()
        self._spin_smooth_window.setRange(3, 101)
        self._spin_smooth_window.setValue(5)
        self._spin_smooth_window.setSingleStep(2)
        smooth_layout.addRow("窗口大小:", self._spin_smooth_window)
        
        self._chk_smooth_columns = self._create_column_checkboxes()
        smooth_layout.addRow("处理列:", self._chk_smooth_columns)
        
        tabs.addTab(smooth_tab, "平滑处理")
        
        # ===== 单位换算标签页 =====
        unit_tab = QWidget()
        unit_layout = QVBoxLayout(unit_tab)
        
        unit_info = QLabel("选择要换算的列，设置源单位和目标单位")
        unit_layout.addWidget(unit_info)
        
        self._unit_table = QTableWidget()
        self._unit_table.setColumnCount(4)
        self._unit_table.setHorizontalHeaderLabels(["列名", "源单位", "目标单位", "启用"])
        self._unit_table.horizontalHeader().setStretchLastSection(True)
        self._setup_unit_table()
        unit_layout.addWidget(self._unit_table)
        
        tabs.addTab(unit_tab, "单位换算")
        
        # ===== 时间对齐标签页 =====
        time_tab = QWidget()
        time_layout = QFormLayout(time_tab)
        
        self._combo_time_col = QComboBox()
        self._combo_time_col.addItems(["自动检测"] + self.columns)
        time_layout.addRow("时间列:", self._combo_time_col)
        
        self._spin_time_interval = QDoubleSpinBox()
        self._spin_time_interval.setRange(0.001, 3600)
        self._spin_time_interval.setValue(1.0)
        self._spin_time_interval.setDecimals(3)
        time_layout.addRow("目标间隔(秒):", self._spin_time_interval)
        
        self._combo_time_method = QComboBox()
        self._combo_time_method.addItems(["插值", "最近邻", "平均"])
        time_layout.addRow("对齐方法:", self._combo_time_method)
        
        self._chk_enable_time_align = QCheckBox("启用时间对齐")
        time_layout.addRow("", self._chk_enable_time_align)
        
        tabs.addTab(time_tab, "时间对齐")
        
        layout.addWidget(tabs)
        
        # 按钮
        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        
    def _create_column_checkboxes(self) -> QListWidget:
        """创建列选择列表"""
        list_widget = QListWidget()
        list_widget.setSelectionMode(QListWidget.MultiSelection)
        for col in self.columns:
            item = QListWidgetItem(col)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked)
            list_widget.addItem(item)
        list_widget.setMaximumHeight(150)
        return list_widget
        
    def _setup_unit_table(self):
        """设置单位换算表格"""
        # 预定义的单位选项
        self._unit_options = {
            "长度": ["m", "cm", "mm", "km"],
            "时间": ["s", "ms", "min", "h"],
            "温度": ["C", "F", "K"],
            "压力": ["Pa", "kPa", "MPa", "bar"],
            "力": ["N", "kN"],
            "功率": ["W", "kW"],
            "转速": ["rpm", "rad/s"],
        }
        
        numeric_cols = self.columns  # 简化处理，显示所有列
        self._unit_table.setRowCount(len(numeric_cols))
        
        for i, col in enumerate(numeric_cols):
            # 列名
            self._unit_table.setItem(i, 0, QTableWidgetItem(col))
            
            # 源单位
            combo_from = QComboBox()
            combo_from.setEditable(True)
            combo_from.addItems(["", "m", "mm", "s", "ms", "C", "Pa", "kPa", "N", "W", "rpm"])
            self._unit_table.setCellWidget(i, 1, combo_from)
            
            # 目标单位
            combo_to = QComboBox()
            combo_to.setEditable(True)
            combo_to.addItems(["", "m", "mm", "s", "ms", "C", "Pa", "kPa", "N", "W", "rpm"])
            self._unit_table.setCellWidget(i, 2, combo_to)
            
            # 启用复选框
            chk = QCheckBox()
            chk.setChecked(False)
            self._unit_table.setCellWidget(i, 3, chk)
            
    def get_settings(self) -> dict:
        """获取清洗设置"""
        # 获取选中的列
        def get_selected_columns(list_widget: QListWidget) -> List[str]:
            columns = []
            for i in range(list_widget.count()):
                item = list_widget.item(i)
                if item.checkState() == Qt.Checked:
                    columns.append(item.text())
            return columns
            
        missing_methods = {
            "不处理": None,
            "删除行": "drop",
            "填充": "fill",
            "前向填充": "ffill",
            "后向填充": "bfill",
            "插值": "interpolate"
        }
        
        outlier_methods = {
            "不处理": None,
            "IQR 方法": "iqr",
            "Z-Score 方法": "zscore",
            "修正 Z-Score": "modified_zscore"
        }
        
        smooth_methods = {
            "不处理": None,
            "移动平均": "moving_average",
            "Savitzky-Golay": "savgol",
            "高斯滤波": "gaussian"
        }
        
        time_methods = {
            "插值": "interpolate",
            "最近邻": "nearest",
            "平均": "mean"
        }
        
        # 获取单位换算设置
        unit_conversions = []
        for i in range(self._unit_table.rowCount()):
            chk = self._unit_table.cellWidget(i, 3)
            if chk.isChecked():
                col = self._unit_table.item(i, 0).text()
                combo_from = self._unit_table.cellWidget(i, 1)
                combo_to = self._unit_table.cellWidget(i, 2)
                from_unit = combo_from.currentText()
                to_unit = combo_to.currentText()
                if from_unit and to_unit and from_unit != to_unit:
                    unit_conversions.append({
                        'column': col,
                        'from': from_unit,
                        'to': to_unit
                    })
        
        fill_value = self._txt_fill_value.text()
        try:
            if '.' in fill_value:
                fill_value = float(fill_value)
            else:
                fill_value = int(fill_value)
        except:
            fill_value = None
            
        return {
            'missing': {
                'enabled': missing_methods.get(self._combo_missing_method.currentText()) is not None,
                'method': missing_methods.get(self._combo_missing_method.currentText()),
                'fill_value': fill_value,
                'columns': get_selected_columns(self._chk_missing_columns),
            },
            'outlier': {
                'enabled': outlier_methods.get(self._combo_outlier_method.currentText()) is not None,
                'method': outlier_methods.get(self._combo_outlier_method.currentText()),
                'threshold': self._spin_outlier_threshold.value(),
                'columns': get_selected_columns(self._chk_outlier_columns),
            },
            'smooth': {
                'enabled': smooth_methods.get(self._combo_smooth_method.currentText()) is not None,
                'method': smooth_methods.get(self._combo_smooth_method.currentText()),
                'window': self._spin_smooth_window.value(),
                'columns': get_selected_columns(self._chk_smooth_columns),
            },
            'unit': {
                'enabled': len(unit_conversions) > 0,
                'conversions': unit_conversions,
            },
            'time': {
                'enabled': self._chk_enable_time_align.isChecked(),
                'time_column': self._combo_time_col.currentText() if self._combo_time_col.currentText() != "自动检测" else None,
                'interval': self._spin_time_interval.value(),
                'method': time_methods.get(self._combo_time_method.currentText()),
            }
        }


class PlotSetupDialog(QDialog):
    """绘图设置对话框"""
    
    def __init__(self, columns: List[str], df: pd.DataFrame, parent=None):
        super().__init__(parent)
        self.columns = columns
        self.df = df
        self.setWindowTitle("绘图设置")
        self.setMinimumSize(500, 400)
        self._setup_ui()
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        # X 轴选择
        form_layout = QFormLayout()
        
        self._combo_x = QComboBox()
        self._combo_x.addItems(self.columns)
        form_layout.addRow("X 轴:", self._combo_x)
        
        # Y 轴选择
        self._list_y = QListWidget()
        self._list_y.setSelectionMode(QListWidget.MultiSelection)
        
        # 只显示数值列
        numeric_cols = self.df.select_dtypes(include=[np.number]).columns.tolist()
        for col in numeric_cols:
            item = QListWidgetItem(col)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Unchecked)
            self._list_y.addItem(item)
            
        form_layout.addRow("Y 轴 (可多选):", self._list_y)
        
        layout.addLayout(form_layout)
        
        # 按钮
        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        
    def get_settings(self) -> dict:
        """获取绘图设置"""
        y_columns = []
        for i in range(self._list_y.count()):
            item = self._list_y.item(i)
            if item.checkState() == Qt.Checked:
                y_columns.append(item.text())
                
        return {
            'x_column': self._combo_x.currentText(),
            'y_columns': y_columns,
        }


class IntervalStatsDialog(QDialog):
    """区间统计设置对话框"""
    
    def __init__(self, columns: List[str], df: pd.DataFrame, parent=None):
        super().__init__(parent)
        self.columns = columns
        self.df = df
        self.setWindowTitle("区间统计设置")
        self.setMinimumSize(400, 300)
        self._setup_ui()
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        form_layout = QFormLayout()
        
        # X 轴列
        self._combo_x = QComboBox()
        self._combo_x.addItems(self.columns)
        form_layout.addRow("区间划分列 (X):", self._combo_x)
        
        # Y 轴列
        numeric_cols = self.df.select_dtypes(include=[np.number]).columns.tolist()
        self._combo_y = QComboBox()
        self._combo_y.addItems(numeric_cols)
        form_layout.addRow("统计列 (Y):", self._combo_y)
        
        # 区间数量
        self._spin_intervals = QSpinBox()
        self._spin_intervals.setRange(2, 100)
        self._spin_intervals.setValue(10)
        form_layout.addRow("区间数量:", self._spin_intervals)
        
        layout.addLayout(form_layout)
        
        # 按钮
        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        
    def get_settings(self) -> dict:
        """获取设置"""
        return {
            'x_column': self._combo_x.currentText(),
            'y_column': self._combo_y.currentText(),
            'interval_count': self._spin_intervals.value(),
        }
