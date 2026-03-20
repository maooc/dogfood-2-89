#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据预览功能 - 用于显示数据表格和缩略图
"""

import pandas as pd
import numpy as np
from typing import Optional, List
from PySide6.QtWidgets import (
    QTableView, QWidget, QVBoxLayout, QLabel,
    QAbstractItemView, QHeaderView
)
from PySide6.QtCore import Qt, QAbstractTableModel, QModelIndex
from PySide6.QtGui import QColor, QBrush


class PandasTableModel(QAbstractTableModel):
    """Pandas DataFrame 表格模型"""
    
    def __init__(self, df: pd.DataFrame, parent=None):
        super().__init__(parent)
        self._df = df.copy()
        self._max_rows = 10000  # 最大显示行数
        
        # 如果数据太大，只显示前 N 行
        if len(self._df) > self._max_rows:
            self._df = self._df.head(self._max_rows)
            self._truncated = True
        else:
            self._truncated = False
            
    def rowCount(self, parent=QModelIndex()) -> int:
        return len(self._df)
        
    def columnCount(self, parent=QModelIndex()) -> int:
        return len(self._df.columns)
        
    def data(self, index: QModelIndex, role=Qt.DisplayRole):
        if not index.isValid():
            return None
            
        row = index.row()
        col = index.column()
        
        if role == Qt.DisplayRole:
            value = self._df.iloc[row, col]
            
            # 格式化显示
            if pd.isna(value):
                return ""
            elif isinstance(value, (int, np.integer)):
                return str(value)
            elif isinstance(value, (float, np.floating)):
                return f"{value:.6g}"
            elif isinstance(value, pd.Timestamp):
                return value.strftime('%Y-%m-%d %H:%M:%S')
            else:
                return str(value)
                
        elif role == Qt.TextAlignmentRole:
            value = self._df.iloc[row, col]
            if pd.api.types.is_numeric_dtype(type(value)):
                return Qt.AlignRight | Qt.AlignVCenter
            return Qt.AlignLeft | Qt.AlignVCenter
            
        elif role == Qt.BackgroundRole:
            value = self._df.iloc[row, col]
            if pd.isna(value):
                return QBrush(QColor(255, 200, 200))  # 缺失值标红
                
        return None
        
    def headerData(self, section: int, orientation: Qt.Orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole:
            if orientation == Qt.Horizontal:
                return str(self._df.columns[section])
            else:
                return str(section)
        return None
        
    def get_dataframe(self) -> pd.DataFrame:
        """获取数据框"""
        return self._df
        
    def is_truncated(self) -> bool:
        """是否被截断"""
        return self._truncated


class DataPreviewWidget(QWidget):
    """数据预览组件"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        self._current_df: Optional[pd.DataFrame] = None
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # 信息标签
        self._info_label = QLabel("无数据")
        self._info_label.setStyleSheet("color: gray; padding: 5px;")
        layout.addWidget(self._info_label)
        
        # 表格视图
        self._table_view = QTableView()
        self._table_view.setSelectionBehavior(QAbstractItemView.SelectItems)
        self._table_view.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self._table_view.setAlternatingRowColors(True)
        self._table_view.horizontalHeader().setStretchLastSection(True)
        self._table_view.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self._table_view.verticalHeader().setVisible(True)
        layout.addWidget(self._table_view)
        
    def set_dataframe(self, df: Optional[pd.DataFrame]):
        """设置数据框"""
        self._current_df = df
        
        if df is None or df.empty:
            self._info_label.setText("无数据")
            self._table_view.setModel(None)
            return
            
        # 创建模型
        model = PandasTableModel(df, self)
        self._table_view.setModel(model)
        
        # 更新信息
        info_text = f"行数: {len(df):,} | 列数: {len(df.columns)}"
        if model.is_truncated():
            info_text += f" (仅显示前 {model.rowCount():,} 行)"
        self._info_label.setText(info_text)
        
        # 调整列宽
        self._table_view.resizeColumnsToContents()
        
    def get_dataframe(self) -> Optional[pd.DataFrame]:
        """获取当前数据框"""
        return self._current_df
        
    def clear(self):
        """清空"""
        self._current_df = None
        self._table_view.setModel(None)
        self._info_label.setText("无数据")
        
    def get_selected_data(self) -> Optional[pd.DataFrame]:
        """获取选中的数据"""
        model = self._table_view.model()
        if model is None:
            return None
            
        indexes = self._table_view.selectionModel().selectedIndexes()
        if not indexes:
            return None
            
        rows = sorted(set(index.row() for index in indexes))
        cols = sorted(set(index.column() for index in indexes))
        
        df = model.get_dataframe()
        selected_cols = [df.columns[c] for c in cols]
        
        return df.iloc[rows][selected_cols]
