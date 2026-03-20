#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
图表组件 - 基于 pyqtgraph 的交互式图表
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Optional, Tuple, Any, Callable
from dataclasses import dataclass

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
    QCheckBox, QPushButton, QMenu, QColorDialog,
    QSpinBox, QDoubleSpinBox, QComboBox, QGroupBox,
    QGridLayout, QSplitter, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView
)
from PySide6.QtCore import Qt, Signal, Slot, QPoint
from PySide6.QtGui import QColor, QPen, QAction

import pyqtgraph as pg
from pyqtgraph import PlotWidget, PlotDataItem, LinearRegionItem, InfiniteLine, ViewBox


@dataclass
class CurveConfig:
    """曲线配置"""
    name: str
    x_column: str
    y_column: str
    color: str = "#1f77b4"
    line_width: float = 1.5
    symbol: str = ""
    symbol_size: int = 0
    y_axis: str = "left"  # left, right
    visible: bool = True
    unit: str = ""


class CustomPlotWidget(PlotWidget):
    """自定义图表组件 - 增强版"""
    
    # 信号
    cursor_moved = Signal(float, float, str)  # x, y, curve_name
    region_selected = Signal(float, float)  # x_min, x_max
    curve_toggled = Signal(str, bool)  # curve_name, visible
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        # 配置
        self.setMenuEnabled(True)
        self.setMouseEnabled(x=True, y=True)
        self.enableAutoRange(axis='xy', enable=True)
        self.showGrid(x=True, y=True, alpha=0.3)
        
        # 存储曲线
        self._curves: Dict[str, PlotDataItem] = {}
        self._curve_configs: Dict[str, CurveConfig] = {}
        
        # 游标线
        self._cursor_line = InfiniteLine(
            angle=90, movable=True, 
            pen=pg.mkPen('r', width=1, style=Qt.DashLine),
            label='x={value:.3f}',
            labelOpts={'position': 0.95, 'color': 'r'}
        )
        self._cursor_line.setVisible(False)
        self.addItem(self._cursor_line)
        
        # 十字光标
        self._crosshair_v = InfiniteLine(
            angle=90, movable=False, 
            pen=pg.mkPen('gray', width=1, style=Qt.DotLine)
        )
        self._crosshair_h = InfiniteLine(
            angle=0, movable=False, 
            pen=pg.mkPen('gray', width=1, style=Qt.DotLine)
        )
        self._crosshair_v.setVisible(False)
        self._crosshair_h.setVisible(False)
        self.addItem(self._crosshair_v)
        self.addItem(self._crosshair_h)
        
        # 选区
        self._region = LinearRegionItem(movable=True, brush=pg.mkBrush(100, 100, 255, 50))
        self._region.setVisible(False)
        self._region.sigRegionChanged.connect(self._on_region_changed)
        self.addItem(self._region)
        
        # 右 Y 轴视图
        self._right_vb = ViewBox()
        self.scene().addItem(self._right_vb)
        self.getAxis('right').linkToView(self._right_vb)
        self._right_vb.setXLink(self)
        self.showAxis('right')
        
        # 更新视图范围
        self.getViewBox().sigResized.connect(self._update_views)
        
        # 鼠标追踪
        self.scene().sigMouseMoved.connect(self._on_mouse_moved)
        self.scene().sigMouseClicked.connect(self._on_mouse_clicked)
        
        # 启用缩放
        self.getViewBox().setMouseMode(ViewBox.RectMode)
        
        # 值显示标签
        self._value_label = pg.TextItem(text='', color='yellow', anchor=(0, 1))
        self._value_label.setPos(0, 0)
        self._value_label.setVisible(False)
        self.addItem(self._value_label)
        
    def _update_views(self):
        """更新右 Y 轴视图"""
        self._right_vb.setGeometry(self.getViewBox().sceneBoundingRect())
        self._right_vb.linkedViewChanged(self.getViewBox(), self._right_vb.XAxis)
        
    def add_curve(self, config: CurveConfig, x_data: np.ndarray, y_data: np.ndarray):
        """添加曲线"""
        # 确定使用哪个视图
        if config.y_axis == 'right':
            view = self._right_vb
            axis = 'right'
        else:
            view = self.getViewBox()
            axis = 'left'
            
        # 创建曲线
        pen = pg.mkPen(color=config.color, width=config.line_width)
        
        curve = PlotDataItem(
            x=x_data,
            y=y_data,
            pen=pen,
            symbol=config.symbol if config.symbol_size > 0 else None,
            symbolSize=config.symbol_size,
            symbolBrush=config.color,
            name=config.name
        )
        
        view.addItem(curve)
        
        self._curves[config.name] = curve
        self._curve_configs[config.name] = config
        
        # 设置可见性
        curve.setVisible(config.visible)
        
    def remove_curve(self, name: str):
        """移除曲线"""
        if name in self._curves:
            curve = self._curves[name]
            config = self._curve_configs[name]
            
            if config.y_axis == 'right':
                self._right_vb.removeItem(curve)
            else:
                self.removeItem(curve)
                
            del self._curves[name]
            del self._curve_configs[name]
            
    def clear_curves(self):
        """清除所有曲线"""
        for name in list(self._curves.keys()):
            self.remove_curve(name)
        self._right_vb.clear()
        
    def set_curve_visible(self, name: str, visible: bool):
        """设置曲线可见性"""
        if name in self._curves:
            self._curves[name].setVisible(visible)
            self._curve_configs[name].visible = visible
            self.curve_toggled.emit(name, visible)
            
    def toggle_curve(self, name: str):
        """切换曲线可见性"""
        if name in self._curves:
            visible = not self._curves[name].isVisible()
            self.set_curve_visible(name, visible)
            
    def set_curve_color(self, name: str, color: str):
        """设置曲线颜色"""
        if name in self._curves:
            config = self._curve_configs[name]
            config.color = color
            
            pen = pg.mkPen(color=color, width=config.line_width)
            self._curves[name].setPen(pen)
            
    def set_curve_width(self, name: str, width: float):
        """设置曲线线宽"""
        if name in self._curves:
            config = self._curve_configs[name]
            config.line_width = width
            
            pen = pg.mkPen(color=config.color, width=width)
            self._curves[name].setPen(pen)
            
    def move_curve_to_axis(self, name: str, axis: str):
        """移动曲线到指定 Y 轴"""
        if name not in self._curves:
            return
            
        config = self._curve_configs[name]
        curve = self._curves[name]
        
        if config.y_axis == axis:
            return
            
        # 获取数据
        data = curve.getData()
        if data is None:
            return
            
        # 从旧视图移除
        if config.y_axis == 'right':
            self._right_vb.removeItem(curve)
        else:
            self.removeItem(curve)
            
        # 更新配置
        config.y_axis = axis
        
        # 添加到新视图
        if axis == 'right':
            self._right_vb.addItem(curve)
        else:
            self.addItem(curve)
            
    def _on_mouse_moved(self, pos):
        """鼠标移动事件 - 增强版"""
        if self.sceneBoundingRect().contains(pos):
            mouse_point = self.getViewBox().mapSceneToView(pos)
            x = mouse_point.x()
            y = mouse_point.y()
            
            # 更新十字光标
            self._crosshair_v.setVisible(True)
            self._crosshair_h.setVisible(True)
            self._crosshair_v.setPos(x)
            self._crosshair_h.setPos(y)
            
            # 找到最近的曲线值
            nearest_curve = None
            min_dist = float('inf')
            nearest_y = None
            nearest_x = None
            
            for name, curve in self._curves.items():
                if not curve.isVisible():
                    continue
                    
                data = curve.getData()
                if data is None or data[0] is None:
                    continue
                    
                x_data, y_data = data
                
                # 找到最近的 x 索引
                idx = np.searchsorted(x_data, x)
                if idx > 0 and idx < len(x_data):
                    # 插值计算 y
                    x0, x1 = x_data[idx-1], x_data[idx]
                    y0, y1 = y_data[idx-1], y_data[idx]
                    if x1 != x0:
                        t = (x - x0) / (x1 - x0)
                        y_interp = y0 + t * (y1 - y0)
                        dist = abs(y_interp - y)
                        
                        if dist < min_dist:
                            min_dist = dist
                            nearest_curve = name
                            nearest_y = y_interp
                            nearest_x = x
                            
            if nearest_curve and nearest_y is not None:
                config = self._curve_configs[nearest_curve]
                unit_str = f" {config.unit}" if config.unit else ""
                
                # 更新值显示标签
                label_text = f"{nearest_curve}: ({nearest_x:.3f}, {nearest_y:.3f}{unit_str})"
                self._value_label.setText(label_text)
                self._value_label.setVisible(True)
                
                # 将标签放在图表左上角
                view_range = self.getViewBox().viewRange()
                x_range = view_range[0]
                y_range = view_range[1]
                label_x = x_range[0] + (x_range[1] - x_range[0]) * 0.02
                label_y = y_range[1] - (y_range[1] - y_range[0]) * 0.02
                self._value_label.setPos(label_x, label_y)
                
                self.cursor_moved.emit(nearest_x, nearest_y, nearest_curve)
        else:
            self._crosshair_v.setVisible(False)
            self._crosshair_h.setVisible(False)
            self._value_label.setVisible(False)
            
    def _on_mouse_clicked(self, event):
        """鼠标点击事件"""
        if event.button() == Qt.LeftButton:
            pos = event.scenePos()
            if self.sceneBoundingRect().contains(pos):
                mouse_point = self.getViewBox().mapSceneToView(pos)
                self._cursor_line.setVisible(True)
                self._cursor_line.setPos(mouse_point.x())
                
    def _on_region_changed(self):
        """选区变化事件"""
        region = self._region.getRegion()
        self.region_selected.emit(region[0], region[1])
        
    def show_region(self, x_min: float, x_max: float):
        """显示选区"""
        self._region.setRegion([x_min, x_max])
        self._region.setVisible(True)
        
    def hide_region(self):
        """隐藏选区"""
        self._region.setVisible(False)
        
    def get_region(self) -> Optional[Tuple[float, float]]:
        """获取选区范围"""
        if self._region.isVisible():
            return self._region.getRegion()
        return None
        
    def auto_range(self):
        """自动调整范围"""
        self.enableAutoRange(axis='xy', enable=True)
        self.autoRange()
        
        # 同时更新右 Y 轴
        if self._curves:
            right_curves = [c for n, c in self._curves.items() 
                          if self._curve_configs[n].y_axis == 'right' and c.isVisible()]
            if right_curves:
                all_y = []
                for curve in right_curves:
                    data = curve.getData()
                    if data and data[1] is not None:
                        all_y.extend(data[1])
                if all_y:
                    y_min, y_max = min(all_y), max(all_y)
                    padding = (y_max - y_min) * 0.1
                    self._right_vb.setYRange(y_min - padding, y_max + padding)
        
    def set_x_range(self, min_val: float, max_val: float):
        """设置 X 轴范围"""
        self.setXRange(min_val, max_val, padding=0)
        
    def set_y_range(self, min_val: float, max_val: float, axis: str = 'left'):
        """设置 Y 轴范围"""
        if axis == 'left':
            self.setYRange(min_val, max_val, padding=0)
        else:
            self._right_vb.setYRange(min_val, max_val, padding=0)
            
    def set_labels(self, x_label: str = "", y_label_left: str = "", y_label_right: str = ""):
        """设置轴标签"""
        if x_label:
            self.setLabel('bottom', x_label)
        if y_label_left:
            self.setLabel('left', y_label_left)
        if y_label_right:
            self.setLabel('right', y_label_right)
            
    def get_curve_names(self) -> List[str]:
        """获取所有曲线名称"""
        return list(self._curves.keys())
        
    def get_curve_config(self, name: str) -> Optional[CurveConfig]:
        """获取曲线配置"""
        return self._curve_configs.get(name)


class PlotControlPanel(QWidget):
    """图表控制面板 - 增强版"""
    
    curve_visibility_changed = Signal(str, bool)
    curve_color_changed = Signal(str, str)
    curve_width_changed = Signal(str, float)
    axis_changed = Signal(str, str)  # curve_name, axis
    remove_curve_requested = Signal(str)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._curve_widgets: Dict[str, Dict] = {}
        self._setup_ui()
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(5)
        
        # 标题
        title = QLabel("曲线控制")
        title.setStyleSheet("font-weight: bold; font-size: 14px; padding: 5px;")
        layout.addWidget(title)
        
        # 曲线列表容器
        self._curves_container = QWidget()
        self._curves_layout = QVBoxLayout(self._curves_container)
        self._curves_layout.setContentsMargins(0, 0, 0, 0)
        self._curves_layout.setSpacing(3)
        self._curves_layout.addStretch()
        
        layout.addWidget(self._curves_container)
        
        # 全局控制
        global_group = QGroupBox("全局控制")
        global_layout = QVBoxLayout(global_group)
        
        self._btn_auto_range = QPushButton("自动缩放")
        self._btn_auto_range.clicked.connect(self._on_auto_range)
        global_layout.addWidget(self._btn_auto_range)
        
        self._btn_reset_zoom = QPushButton("重置缩放")
        self._btn_reset_zoom.clicked.connect(self._on_reset_zoom)
        global_layout.addWidget(self._btn_reset_zoom)
        
        self._btn_show_all = QPushButton("显示全部曲线")
        self._btn_show_all.clicked.connect(self._on_show_all)
        global_layout.addWidget(self._btn_show_all)
        
        self._btn_hide_all = QPushButton("隐藏全部曲线")
        self._btn_hide_all.clicked.connect(self._on_hide_all)
        global_layout.addWidget(self._btn_hide_all)
        
        layout.addWidget(global_group)
        layout.addStretch()
        
    def add_curve(self, config: CurveConfig):
        """添加曲线控制项"""
        if config.name in self._curve_widgets:
            return
            
        widget = QWidget()
        widget.setStyleSheet("border: 1px solid #ccc; border-radius: 3px; padding: 3px;")
        layout = QGridLayout(widget)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(3)
        
        # 可见性复选框
        chk_visible = QCheckBox(config.name)
        chk_visible.setChecked(config.visible)
        chk_visible.stateChanged.connect(lambda state, n=config.name: 
                                        self.curve_visibility_changed.emit(n, bool(state)))
        layout.addWidget(chk_visible, 0, 0, 1, 2)
        
        # 颜色选择
        btn_color = QPushButton("颜色")
        btn_color.setStyleSheet(f"background-color: {config.color}; min-width: 50px;")
        btn_color.clicked.connect(lambda: self._on_color_click(config.name, btn_color))
        layout.addWidget(btn_color, 1, 0)
        
        # 线宽
        spin_width = QDoubleSpinBox()
        spin_width.setRange(0.5, 10)
        spin_width.setValue(config.line_width)
        spin_width.setSingleStep(0.5)
        spin_width.valueChanged.connect(lambda v, n=config.name: 
                                       self.curve_width_changed.emit(n, v))
        layout.addWidget(spin_width, 1, 1)
        
        # Y 轴选择
        combo_axis = QComboBox()
        combo_axis.addItems(["左轴", "右轴"])
        combo_axis.setCurrentIndex(0 if config.y_axis == 'left' else 1)
        combo_axis.currentTextChanged.connect(
            lambda t, n=config.name: self.axis_changed.emit(n, 'left' if t == '左轴' else 'right'))
        layout.addWidget(combo_axis, 2, 0, 1, 2)
        
        # 删除按钮
        btn_remove = QPushButton("删除")
        btn_remove.setStyleSheet("color: red;")
        btn_remove.clicked.connect(lambda: self.remove_curve_requested.emit(config.name))
        layout.addWidget(btn_remove, 3, 0, 1, 2)
        
        # 添加到布局
        self._curves_layout.insertWidget(self._curves_layout.count() - 1, widget)
        
        self._curve_widgets[config.name] = {
            'widget': widget,
            'checkbox': chk_visible,
            'color_btn': btn_color,
            'width_spin': spin_width,
            'axis_combo': combo_axis,
        }
        
    def remove_curve(self, name: str):
        """移除曲线控制项"""
        if name in self._curve_widgets:
            widgets = self._curve_widgets[name]
            widgets['widget'].deleteLater()
            del self._curve_widgets[name]
            
    def clear_curves(self):
        """清除所有曲线控制项"""
        for name in list(self._curve_widgets.keys()):
            self.remove_curve(name)
            
    def _on_color_click(self, name: str, btn: QPushButton):
        """颜色选择"""
        current_color = btn.styleSheet().split(':')[1].strip().rstrip(';')
        color = QColorDialog.getColor(QColor(current_color))
        if color.isValid():
            btn.setStyleSheet(f"background-color: {color.name()}; min-width: 50px;")
            self.curve_color_changed.emit(name, color.name())
            
    def _on_auto_range(self):
        """自动缩放"""
        pass
        
    def _on_reset_zoom(self):
        """重置缩放"""
        pass
        
    def _on_show_all(self):
        """显示全部"""
        for name, widgets in self._curve_widgets.items():
            widgets['checkbox'].setChecked(True)
            
    def _on_hide_all(self):
        """隐藏全部"""
        for name, widgets in self._curve_widgets.items():
            widgets['checkbox'].setChecked(False)
            
    def set_auto_range_callback(self, callback):
        """设置自动缩放回调"""
        self._btn_auto_range.clicked.connect(callback)
        
    def set_reset_zoom_callback(self, callback):
        """设置重置缩放回调"""
        self._btn_reset_zoom.clicked.connect(callback)


class PlotPanel(QWidget):
    """完整图表面板"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        
    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # 分割器
        splitter = QSplitter(Qt.Horizontal)
        
        # 图表区域
        self.plot_widget = CustomPlotWidget()
        splitter.addWidget(self.plot_widget)
        
        # 控制面板
        self.control_panel = PlotControlPanel()
        self.control_panel.setMaximumWidth(220)
        splitter.addWidget(self.control_panel)
        
        # 设置分割比例
        splitter.setSizes([800, 200])
        
        layout.addWidget(splitter)
        
        # 连接信号
        self.control_panel.curve_visibility_changed.connect(
            self.plot_widget.set_curve_visible)
        self.control_panel.curve_color_changed.connect(
            self.plot_widget.set_curve_color)
        self.control_panel.curve_width_changed.connect(
            self.plot_widget.set_curve_width)
        self.control_panel.axis_changed.connect(
            self.plot_widget.move_curve_to_axis)
        self.control_panel.remove_curve_requested.connect(
            self.plot_widget.remove_curve)
        
        # 设置全局控制回调
        self.control_panel.set_auto_range_callback(self.plot_widget.auto_range)
        self.control_panel.set_reset_zoom_callback(self._on_reset_zoom)
        
    def add_curve(self, config: CurveConfig, x_data: np.ndarray, y_data: np.ndarray):
        """添加曲线"""
        self.plot_widget.add_curve(config, x_data, y_data)
        self.control_panel.add_curve(config)
        
    def clear(self):
        """清空"""
        self.plot_widget.clear_curves()
        self.control_panel.clear_curves()
        
    def _on_reset_zoom(self):
        """重置缩放"""
        self.plot_widget.auto_range()
