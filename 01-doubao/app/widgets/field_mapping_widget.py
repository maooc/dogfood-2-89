#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
字段映射部件
用于将导入的字段映射到标准字段名
"""
import pandas as pd
from typing import Optional, Dict, List, Any
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, 
                               QLabel, QGroupBox, QFormLayout, QComboBox,
                               QTableWidget, QTableWidgetItem, QHeaderView,
                               QLineEdit, QDialog, QDialogButtonBox,
                               QListWidget, QListWidgetItem, QSplitter)
from PySide6.QtCore import Qt, Signal, Slot
from PySide6.QtGui import QColor

from app.utils.helpers import detect_time_column, detect_numeric_columns

class FieldMapping:
    """字段映射类"""
    def __init__(self):
        self._mappings: Dict[str, str] = {}  # 标准字段名 -> 原始字段名
        self._reverse_mappings: Dict[str, str] = {}  # 原始字段名 -> 标准字段名
    
    def add_mapping(self, standard_name: str, original_name: str):
        """添加映射"""
        self._mappings[standard_name] = original_name
        self._reverse_mappings[original_name] = standard_name
    
    def remove_mapping(self, standard_name: str):
        """移除映射"""
        if standard_name in self._mappings:
            original_name = self._mappings.pop(standard_name)
            self._reverse_mappings.pop(original_name, None)
    
    def get_original_name(self, standard_name: str) -> Optional[str]:
        """获取原始字段名"""
        return self._mappings.get(standard_name)
    
    def get_standard_name(self, original_name: str) -> Optional[str]:
        """获取标准字段名"""
        return self._reverse_mappings.get(original_name)
    
    def get_all_mappings(self) -> Dict[str, str]:
        """获取所有映射"""
        return self._mappings.copy()
    
    def apply(self, df: pd.DataFrame) -> pd.DataFrame:
        """应用映射到DataFrame"""
        result = df.copy()
        
        # 重命名列
        rename_dict = {v: k for k, v in self._mappings.items() if v in result.columns}
        if rename_dict:
            result = result.rename(columns=rename_dict)
        
        return result
    
    def clear(self):
        """清除所有映射"""
        self._mappings.clear()
        self._reverse_mappings.clear()

class StandardField:
    """标准字段定义"""
    TIME = '时间'
    TIMESTAMP = '时间戳'
    VOLTAGE = '电压'
    CURRENT = '电流'
    POWER = '功率'
    TEMPERATURE = '温度'
    PRESSURE = '压力'
    FLOW = '流量'
    SPEED = '速度'
    TORQUE = '扭矩'
    EFFICIENCY = '效率'
    
    # 常用字段列表
    COMMON_FIELDS = [
        TIME, TIMESTAMP, VOLTAGE, CURRENT, POWER,
        TEMPERATURE, PRESSURE, FLOW, SPEED, TORQUE, EFFICIENCY
    ]
    
    # 字段类型
    FIELD_TYPES = {
        TIME: 'datetime',
        TIMESTAMP: 'numeric',
        VOLTAGE: 'numeric',
        CURRENT: 'numeric',
        POWER: 'numeric',
        TEMPERATURE: 'numeric',
        PRESSURE: 'numeric',
        FLOW: 'numeric',
        SPEED: 'numeric',
        TORQUE: 'numeric',
        EFFICIENCY: 'numeric'
    }

class FieldMappingWidget(QWidget):
    """字段映射部件"""
    mapping_applied = Signal(object)  # FieldMapping
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._mapping = FieldMapping()
        self._data: Optional[pd.DataFrame] = None
        self._init_ui()
        self._setup_connections()
    
    def _init_ui(self):
        """初始化UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)
        
        # 顶部说明
        info_label = QLabel(
            "将原始数据列映射到标准字段名，方便后续分析。"
            "支持自动检测和手动配置两种方式。"
        )
        info_label.setWordWrap(True)
        info_label.setStyleSheet("color: #666; padding: 10px; background: #f5f5f5; border-radius: 5px;")
        main_layout.addWidget(info_label)
        
        # 中间映射表格
        mapping_group = QGroupBox("字段映射配置")
        mapping_layout = QVBoxLayout(mapping_group)
        
        # 操作按钮
        btn_layout = QHBoxLayout()
        self._auto_detect_btn = QPushButton("自动检测")
        self._add_row_btn = QPushButton("添加映射")
        self._clear_all_btn = QPushButton("清除所有")
        btn_layout.addWidget(self._auto_detect_btn)
        btn_layout.addWidget(self._add_row_btn)
        btn_layout.addWidget(self._clear_all_btn)
        btn_layout.addStretch()
        mapping_layout.addLayout(btn_layout)
        
        # 映射表格
        self._mapping_table = QTableWidget()
        self._mapping_table.setColumnCount(3)
        self._mapping_table.setHorizontalHeaderLabels(["标准字段名", "原始列名", "操作"])
        self._mapping_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self._mapping_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Fixed)
        self._mapping_table.setColumnWidth(2, 80)
        mapping_layout.addWidget(self._mapping_table)
        
        main_layout.addWidget(mapping_group)
        
        # 底部：自定义标准字段
        custom_group = QGroupBox("自定义标准字段")
        custom_layout = QFormLayout(custom_group)
        
        self._custom_field_name = QLineEdit()
        self._custom_field_name.setPlaceholderText("输入自定义标准字段名")
        custom_layout.addRow("字段名:", self._custom_field_name)
        
        self._add_custom_btn = QPushButton("添加到标准字段列表")
        custom_layout.addRow(self._add_custom_btn)
        
        main_layout.addWidget(custom_group)
        
        # 应用按钮
        apply_layout = QHBoxLayout()
        apply_layout.addStretch()
        self._apply_btn = QPushButton("应用映射")
        self._apply_btn.setStyleSheet("height: 35px; font-weight: bold; min-width: 150px;")
        self._apply_btn.setEnabled(False)
        apply_layout.addWidget(self._apply_btn)
        main_layout.addLayout(apply_layout)
        
        # 标准字段列表（用于下拉选择）
        self._standard_fields = StandardField.COMMON_FIELDS.copy()
    
    def _setup_connections(self):
        """设置信号连接"""
        self._auto_detect_btn.clicked.connect(self._auto_detect)
        self._add_row_btn.clicked.connect(self._add_mapping_row)
        self._clear_all_btn.clicked.connect(self._clear_all_mappings)
        self._add_custom_btn.clicked.connect(self._add_custom_field)
        self._apply_btn.clicked.connect(self._apply_mapping)
    
    def set_data(self, data: pd.DataFrame):
        """设置数据"""
        self._data = data
        self._apply_btn.setEnabled(True)
        
        # 自动检测
        self._auto_detect()
    
    @Slot()
    def _auto_detect(self):
        """自动检测字段映射"""
        if self._data is None:
            return
        
        self._mapping.clear()
        columns = self._data.columns.tolist()
        numeric_columns = detect_numeric_columns(self._data)
        
        # 检测时间列
        time_col = detect_time_column(self._data)
        if time_col:
            self._mapping.add_mapping(StandardField.TIME, time_col)
        
        # 根据列名模糊匹配
        name_mappings = {
            StandardField.VOLTAGE: ['volt', 'voltage', 'v', '电压'],
            StandardField.CURRENT: ['current', 'curr', 'amp', 'i', '电流', '电流值'],
            StandardField.POWER: ['power', 'pow', 'pwr', '功率', '有功功率'],
            StandardField.TEMPERATURE: ['temp', 'temperature', 't', '温度', '油温'],
            StandardField.PRESSURE: ['press', 'pressure', '压力', '油压'],
            StandardField.FLOW: ['flow', '流量', '流速'],
            StandardField.SPEED: ['speed', 'rpm', '转速', '速度'],
            StandardField.TORQUE: ['torque', 'tor', '扭矩'],
            StandardField.EFFICIENCY: ['eff', 'efficiency', '效率', '能效']
        }
        
        for standard_name, keywords in name_mappings.items():
            for col in columns:
                if self._mapping.get_standard_name(col) is not None:
                    continue  # 已映射的列跳过
                
                col_lower = str(col).lower()
                if any(kw in col_lower for kw in keywords):
                    self._mapping.add_mapping(standard_name, str(col))
                    break
        
        self._update_table()
    
    @Slot()
    def _add_mapping_row(self):
        """添加映射行"""
        self._add_table_row()
    
    def _add_table_row(self, standard_name: str = '', original_name: str = ''):
        """添加表格行"""
        row = self._mapping_table.rowCount()
        self._mapping_table.insertRow(row)
        
        # 标准字段名选择框
        standard_combo = QComboBox()
        standard_combo.addItems(self._standard_fields)
        if standard_name in self._standard_fields:
            standard_combo.setCurrentText(standard_name)
        self._mapping_table.setCellWidget(row, 0, standard_combo)
        
        # 原始列名选择框
        original_combo = QComboBox()
        if self._data is not None:
            original_combo.addItem('')  # 空选项
            original_combo.addItems([str(c) for c in self._data.columns])
        if original_name:
            original_combo.setCurrentText(original_name)
        self._mapping_table.setCellWidget(row, 1, original_combo)
        
        # 删除按钮
        del_btn = QPushButton("删除")
        del_btn.clicked.connect(lambda: self._remove_mapping_row(row))
        self._mapping_table.setCellWidget(row, 2, del_btn)
    
    @Slot(int)
    def _remove_mapping_row(self, row: int):
        """删除映射行"""
        self._mapping_table.removeRow(row)
    
    @Slot()
    def _clear_all_mappings(self):
        """清除所有映射"""
        self._mapping.clear()
        while self._mapping_table.rowCount() > 0:
            self._mapping_table.removeRow(0)
    
    @Slot()
    def _add_custom_field(self):
        """添加自定义标准字段"""
        field_name = self._custom_field_name.text().strip()
        if field_name and field_name not in self._standard_fields:
            self._standard_fields.append(field_name)
            self._custom_field_name.clear()
            
            # 更新所有行的标准字段下拉框
            for row in range(self._mapping_table.rowCount()):
                combo = self._mapping_table.cellWidget(row, 0)
                if combo:
                    current_text = combo.currentText()
                    combo.clear()
                    combo.addItems(self._standard_fields)
                    combo.setCurrentText(current_text)
    
    def _update_table(self):
        """更新表格显示"""
        # 清除现有行
        while self._mapping_table.rowCount() > 0:
            self._mapping_table.removeRow(0)
        
        # 添加映射行
        mappings = self._mapping.get_all_mappings()
        for standard_name, original_name in mappings.items():
            self._add_table_row(standard_name, original_name)
        
        # 至少保留一行空行
        if self._mapping_table.rowCount() == 0:
            self._add_table_row()
    
    def _collect_mappings(self):
        """收集表格中的映射"""
        self._mapping.clear()
        
        for row in range(self._mapping_table.rowCount()):
            standard_combo = self._mapping_table.cellWidget(row, 0)
            original_combo = self._mapping_table.cellWidget(row, 1)
            
            if standard_combo and original_combo:
                standard_name = standard_combo.currentText()
                original_name = original_combo.currentText()
                
                if standard_name and original_name:
                    self._mapping.add_mapping(standard_name, original_name)
    
    @Slot()
    def _apply_mapping(self):
        """应用映射"""
        self._collect_mappings()
        self.mapping_applied.emit(self._mapping)
    
    def get_mapping(self) -> FieldMapping:
        """获取当前映射"""
        self._collect_mappings()
        return self._mapping
    
    def apply_to_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """应用映射到数据"""
        self._collect_mappings()
        return self._mapping.apply(df)
