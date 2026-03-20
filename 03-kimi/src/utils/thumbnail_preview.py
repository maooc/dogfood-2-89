#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
缩略图预览功能 - 用于快速预览数据概览和图表缩略图
"""

import numpy as np
import pandas as pd
from typing import Optional, List, Dict, Callable
from dataclasses import dataclass

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
    QScrollArea, QGridLayout, QFrame, QPushButton,
    QSizePolicy, QToolTip
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QPixmap, QImage, QColor, QPainter, QPen, QFont

import pyqtgraph as pg
from pyqtgraph import PlotWidget, PlotDataItem


@dataclass
class ThumbnailConfig:
    """缩略图配置"""
    width: int = 200
    height: int = 150
    show_grid: bool = False
    line_width: float = 1.0
    background_color: str = '#2b2b2b'
    line_color: str = '#1f77b4'


class ThumbnailPlot(QWidget):
    """单个缩略图组件"""
    
    clicked = Signal(str)  # 点击信号，传递列名
    
    def __init__(self, title: str, config: Optional[ThumbnailConfig] = None, parent=None):
        super().__init__(parent)
        self.title = title
        self.config = config or ThumbnailConfig()
        self._data: Optional[np.ndarray] = None
        self._x_data: Optional[np.ndarray] = None
        
        self.setFixedSize(self.config.width, self.config.height)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(f"点击选择: {title}")
        
        self._setup_ui()
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)
        
        # 标题
        self._title_label = QLabel(self.title)
        self._title_label.setAlignment(Qt.AlignCenter)
        self._title_label.setStyleSheet("font-size: 10px; color: #cccccc;")
        self._title_label.setMaximumHeight(20)
        layout.addWidget(self._title_label)
        
        # 图表区域
        self._plot_widget = PlotWidget()
        self._plot_widget.setMenuEnabled(False)
        self._plot_widget.setMouseEnabled(x=False, y=False)
        self._plot_widget.showGrid(x=self.config.show_grid, y=self.config.show_grid, alpha=0.3)
        self._plot_widget.setMaximumHeight(self.config.height - 30)
        
        # 设置背景色
        self._plot_widget.setBackground(self.config.background_color)
        
        # 隐藏坐标轴
        self._plot_widget.getAxis('bottom').setStyle(showValues=False)
        self._plot_widget.getAxis('left').setStyle(showValues=False)
        
        layout.addWidget(self._plot_widget)
        
        # 设置样式
        self.setStyleSheet(f"""
            ThumbnailPlot {{
                border: 1px solid #555555;
                border-radius: 4px;
                background-color: {self.config.background_color};
            }}
            ThumbnailPlot:hover {{
                border: 2px solid #4a9eff;
            }}
        """)
        
    def set_data(self, y_data: np.ndarray, x_data: Optional[np.ndarray] = None):
        """设置数据"""
        self._data = y_data
        self._x_data = x_data
        self._update_plot()
        
    def _update_plot(self):
        """更新图表"""
        if self._data is None or len(self._data) == 0:
            return
            
        self._plot_widget.clear()
        
        # 创建 x 数据
        if self._x_data is None:
            x_data = np.arange(len(self._data))
        else:
            x_data = self._x_data
            
        # 处理 NaN
        mask = ~(np.isnan(x_data) | np.isnan(self._data))
        x_data = x_data[mask]
        y_data = self._data[mask]
        
        if len(x_data) == 0:
            return
            
        # 绘制曲线
        pen = pg.mkPen(color=self.config.line_color, width=self.config.line_width)
        self._plot_widget.plot(x_data, y_data, pen=pen)
        
        # 自动调整范围
        self._plot_widget.autoRange()
        
    def mousePressEvent(self, event):
        """鼠标点击事件"""
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.title)
            # 添加选中效果
            self.setStyleSheet(f"""
                ThumbnailPlot {{
                    border: 2px solid #4a9eff;
                    border-radius: 4px;
                    background-color: {self.config.background_color};
                }}
            """)
            
    def deselect(self):
        """取消选中状态"""
        self.setStyleSheet(f"""
            ThumbnailPlot {{
                border: 1px solid #555555;
                border-radius: 4px;
                background-color: {self.config.background_color};
            }}
            ThumbnailPlot:hover {{
                border: 2px solid #4a9eff;
            }}
        """)


class ThumbnailPreviewWidget(QWidget):
    """缩略图预览面板 - 显示所有数值列的缩略图"""
    
    thumbnail_selected = Signal(str)  # 选中列名
    add_to_plot_requested = Signal(str)  # 请求添加到主图表
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._thumbnails: Dict[str, ThumbnailPlot] = {}
        self._current_df: Optional[pd.DataFrame] = None
        self._x_column: Optional[str] = None
        self._setup_ui()
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        
        # 标题栏
        header_layout = QHBoxLayout()
        
        title = QLabel("数据缩略图预览")
        title.setStyleSheet("font-weight: bold; font-size: 12px;")
        header_layout.addWidget(title)
        
        header_layout.addStretch()
        
        # 刷新按钮
        self._btn_refresh = QPushButton("刷新")
        self._btn_refresh.setMaximumWidth(60)
        self._btn_refresh.clicked.connect(self._refresh_thumbnails)
        header_layout.addWidget(self._btn_refresh)
        
        layout.addLayout(header_layout)
        
        # 信息标签
        self._info_label = QLabel("无数据")
        self._info_label.setStyleSheet("color: gray; font-size: 10px;")
        layout.addWidget(self._info_label)
        
        # 滚动区域
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        
        # 缩略图容器
        self._container = QWidget()
        self._grid_layout = QGridLayout(self._container)
        self._grid_layout.setSpacing(10)
        self._grid_layout.setContentsMargins(5, 5, 5, 5)
        
        scroll.setWidget(self._container)
        layout.addWidget(scroll)
        
        # 底部按钮
        btn_layout = QHBoxLayout()
        
        self._btn_select_all = QPushButton("全选")
        self._btn_select_all.clicked.connect(self._select_all)
        btn_layout.addWidget(self._btn_select_all)
        
        self._btn_deselect_all = QPushButton("取消全选")
        self._btn_deselect_all.clicked.connect(self._deselect_all)
        btn_layout.addWidget(self._btn_deselect_all)
        
        btn_layout.addStretch()
        
        self._btn_add_selected = QPushButton("添加到图表")
        self._btn_add_selected.clicked.connect(self._add_selected_to_plot)
        btn_layout.addWidget(self._btn_add_selected)
        
        layout.addLayout(btn_layout)
        
        self._selected_columns: List[str] = []
        
    def set_dataframe(self, df: Optional[pd.DataFrame], x_column: Optional[str] = None):
        """设置数据框"""
        self._current_df = df
        self._x_column = x_column
        self._refresh_thumbnails()
        
    def _refresh_thumbnails(self):
        """刷新缩略图"""
        # 清除现有缩略图
        for thumbnail in self._thumbnails.values():
            thumbnail.deleteLater()
        self._thumbnails.clear()
        self._selected_columns.clear()
        
        if self._current_df is None or self._current_df.empty:
            self._info_label.setText("无数据")
            return
            
        # 获取数值列
        numeric_cols = self._current_df.select_dtypes(include=[np.number]).columns.tolist()
        
        if not numeric_cols:
            self._info_label.setText("无数值列")
            return
            
        # 更新信息
        self._info_label.setText(f"共 {len(numeric_cols)} 个数值列")
        
        # 获取 X 轴数据
        x_data = None
        if self._x_column and self._x_column in self._current_df.columns:
            x_data = self._current_df[self._x_column].values
            # 处理非数值 X 轴
            if not np.issubdtype(x_data.dtype, np.number):
                try:
                    x_data = pd.to_numeric(x_data, errors='coerce')
                except:
                    x_data = np.arange(len(self._current_df))
        else:
            x_data = np.arange(len(self._current_df))
            
        # 创建缩略图
        colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd', 
                 '#8c564b', '#e377c2', '#7f7f7f', '#bcbd22', '#17becf']
        
        cols_per_row = 3
        for i, col in enumerate(numeric_cols):
            config = ThumbnailConfig(
                line_color=colors[i % len(colors)]
            )
            
            thumbnail = ThumbnailPlot(col, config)
            thumbnail.clicked.connect(self._on_thumbnail_clicked)
            
            # 设置数据
            y_data = self._current_df[col].values
            thumbnail.set_data(y_data, x_data)
            
            # 添加到网格
            row = i // cols_per_row
            col_idx = i % cols_per_row
            self._grid_layout.addWidget(thumbnail, row, col_idx)
            
            self._thumbnails[col] = thumbnail
            
    def _on_thumbnail_clicked(self, column: str):
        """缩略图点击事件"""
        if column in self._selected_columns:
            self._selected_columns.remove(column)
            self._thumbnails[column].deselect()
        else:
            self._selected_columns.append(column)
            
        self.thumbnail_selected.emit(column)
        self._update_info_label()
        
    def _update_info_label(self):
        """更新信息标签"""
        if self._selected_columns:
            self._info_label.setText(f"已选择: {', '.join(self._selected_columns)}")
        else:
            numeric_cols = self._current_df.select_dtypes(include=[np.number]).columns.tolist() if self._current_df is not None else []
            self._info_label.setText(f"共 {len(numeric_cols)} 个数值列")
            
    def _select_all(self):
        """全选"""
        self._selected_columns = list(self._thumbnails.keys())
        for col in self._selected_columns:
            self._thumbnails[col].setStyleSheet("""
                ThumbnailPlot {
                    border: 2px solid #4a9eff;
                    border-radius: 4px;
                    background-color: #2b2b2b;
                }
            """)
        self._update_info_label()
        
    def _deselect_all(self):
        """取消全选"""
        for col in self._selected_columns:
            if col in self._thumbnails:
                self._thumbnails[col].deselect()
        self._selected_columns.clear()
        self._update_info_label()
        
    def _add_selected_to_plot(self):
        """添加选中的列到主图表"""
        for col in self._selected_columns:
            self.add_to_plot_requested.emit(col)
            
    def get_selected_columns(self) -> List[str]:
        """获取选中的列"""
        return self._selected_columns.copy()
        
    def clear(self):
        """清空"""
        for thumbnail in self._thumbnails.values():
            thumbnail.deleteLater()
        self._thumbnails.clear()
        self._selected_columns.clear()
        self._current_df = None
        self._info_label.setText("无数据")


class DataOverviewWidget(QWidget):
    """数据概览组件 - 显示数据的基本统计信息"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        
        title = QLabel("数据概览")
        title.setStyleSheet("font-weight: bold; font-size: 14px;")
        layout.addWidget(title)
        
        # 统计信息
        self._stats_layout = QGridLayout()
        self._stats_layout.setSpacing(10)
        
        self._lbl_row_count = QLabel("-")
        self._lbl_col_count = QLabel("-")
        self._lbl_numeric_count = QLabel("-")
        self._lbl_missing_count = QLabel("-")
        
        self._stats_layout.addWidget(QLabel("总行数:"), 0, 0)
        self._stats_layout.addWidget(self._lbl_row_count, 0, 1)
        self._stats_layout.addWidget(QLabel("总列数:"), 0, 2)
        self._stats_layout.addWidget(self._lbl_col_count, 0, 3)
        
        self._stats_layout.addWidget(QLabel("数值列:"), 1, 0)
        self._stats_layout.addWidget(self._lbl_numeric_count, 1, 1)
        self._stats_layout.addWidget(QLabel("缺失值:"), 1, 2)
        self._stats_layout.addWidget(self._lbl_missing_count, 1, 3)
        
        layout.addLayout(self._stats_layout)
        
        # 列信息
        self._columns_info = QLabel()
        self._columns_info.setWordWrap(True)
        self._columns_info.setStyleSheet("font-size: 10px; color: #cccccc;")
        layout.addWidget(self._columns_info)
        
        layout.addStretch()
        
    def set_dataframe(self, df: Optional[pd.DataFrame]):
        """设置数据框并更新概览"""
        if df is None or df.empty:
            self._lbl_row_count.setText("-")
            self._lbl_col_count.setText("-")
            self._lbl_numeric_count.setText("-")
            self._lbl_missing_count.setText("-")
            self._columns_info.setText("无数据")
            return
            
        # 更新统计
        self._lbl_row_count.setText(f"{len(df):,}")
        self._lbl_col_count.setText(str(len(df.columns)))
        
        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        self._lbl_numeric_count.setText(str(len(numeric_cols)))
        
        missing_count = df.isna().sum().sum()
        self._lbl_missing_count.setText(f"{missing_count:,}")
        
        # 列信息
        col_info = []
        for col in df.columns:
            dtype = str(df[col].dtype)
            missing = df[col].isna().sum()
            if missing > 0:
                col_info.append(f"{col} ({dtype}, {missing} 缺失)")
            else:
                col_info.append(f"{col} ({dtype})")
        
        self._columns_info.setText("列信息:\n" + "\n".join(col_info))
