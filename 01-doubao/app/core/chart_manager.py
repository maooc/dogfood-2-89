#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
图表管理核心模块 - 使用pyqtgraph实现交互式图表
"""
import numpy as np
import pandas as pd
from typing import Optional, Dict, List, Any, Tuple
from PySide6.QtCore import QObject, Signal, Slot, Qt, QRectF, QPointF
from PySide6.QtGui import QColor, QBrush, QPen, QFont, QPainter, QCursor, QMouseEvent
from PySide6.QtWidgets import QApplication
import pyqtgraph as pg

class CurveData:
    """曲线数据封装"""
    
    _color_index = 0
    _default_colors = [
        QColor('#1f77b4'), QColor('#ff7f0e'), QColor('#2ca02c'), QColor('#d62728'),
        QColor('#9467bd'), QColor('#8c564b'), QColor('#e377c2'), QColor('#7f7f7f'),
        QColor('#bcbd22'), QColor('#17becf')
    ]
    
    def __init__(self, name: str, y_data: np.ndarray, x_data: Optional[np.ndarray] = None,
                 color: Optional[QColor] = None, visible: bool = True,
                 use_secondary: bool = False, line_width: int = 2):
        self.name = name
        self.x_data = x_data
        self.y_data = y_data
        self.color = color or self._get_next_color()
        self.visible = visible
        self.use_secondary = use_secondary
        self.line_width = line_width
        self._curve_item: Optional[pg.PlotDataItem] = None
    
    @classmethod
    def _get_next_color(cls) -> QColor:
        """获取下一个默认颜色"""
        color = cls._default_colors[cls._color_index % len(cls._default_colors)]
        cls._color_index += 1
        return color
    
    @property
    def curve_item(self) -> Optional[pg.PlotDataItem]:
        """获取曲线项"""
        return self._curve_item
    
    @curve_item.setter
    def curve_item(self, item: pg.PlotDataItem):
        """设置曲线项"""
        self._curve_item = item
    
    def get_display_data(self) -> Tuple[np.ndarray, np.ndarray]:
        """获取用于显示的数据"""
        if self.x_data is not None and len(self.x_data) == len(self.y_data):
            return self.x_data, self.y_data
        return np.arange(len(self.y_data)), self.y_data

class InteractiveLegend(pg.LegendItem):
    """可交互的图例 - 支持点击开关曲线"""
    
    def __init__(self, curve_manager: 'CurveManager', size=None, offset=None):
        super().__init__(size, offset)
        self.curve_manager = curve_manager
        self.setPen(QColor(200, 200, 200))
        self.setBrush(QBrush(QColor(255, 255, 255, 220)))
        self._item_map = {}  # 存储图例项到曲线名称的映射
    
    def _addItemToLayout(self, item, row: int, col: int):
        """重写添加项目到布局的方法，增加点击事件"""
        super()._addItemToLayout(item, row, col)
        if col == 0:  # 只有样本项支持点击
            item.setCursor(QCursor(Qt.PointingHandCursor))
            # 存储项目引用以便点击时识别
            item.row = row
            item.mouseClickEvent = lambda ev: self._on_item_clicked(item)
    
    def addItem(self, item, name):
        """重写addItem方法以存储映射"""
        super().addItem(item, name)
        # 存储曲线名称到项的映射
        self._item_map[id(item)] = name
    
    def _on_item_clicked(self, item):
        """图例项点击处理"""
        # 通过存储的映射找到曲线名称
        if id(item.sample) in self._item_map:
            curve_name = self._item_map[id(item.sample)]
            self.curve_manager.toggle_visibility(curve_name)

class CurveManager:
    """曲线管理器 - 管理多条曲线的状态"""
    
    def __init__(self, plot_item: pg.PlotItem):
        self._plot_item = plot_item
        self._curves: Dict[str, CurveData] = {}
        self._legend: Optional[InteractiveLegend] = None
        self._secondary_view: Optional[pg.ViewBox] = None
    
    @property
    def curves(self) -> Dict[str, CurveData]:
        """获取所有曲线"""
        return self._curves
    
    def add_curve(self, curve_data: CurveData) -> bool:
        """添加曲线"""
        if curve_data.name in self._curves:
            return False
        
        # 创建曲线项
        x, y = curve_data.get_display_data()
        curve_item = pg.PlotDataItem(
            x, y,
            name=curve_data.name,
            pen=pg.mkPen(curve_data.color, width=curve_data.line_width),
            symbol=None,
            antialias=True
        )
        curve_item.setVisible(curve_data.visible)
        curve_data.curve_item = curve_item
        
        # 添加到绘图项
        if curve_data.use_secondary:
            self._add_secondary_axis(curve_data)
        else:
            self._plot_item.addItem(curve_item)
        
        self._curves[curve_data.name] = curve_data
        
        # 更新图例
        self._update_legend()
        
        return True
    
    def _add_secondary_axis(self, curve_data: CurveData):
        """添加次坐标轴"""
        if self._secondary_view is None:
            # 创建次坐标轴视图
            self._secondary_view = pg.ViewBox()
            self._plot_item.showAxis('right')
            self._plot_item.scene().addItem(self._secondary_view)
            self._plot_item.getAxis('right').linkToView(self._secondary_view)
            self._secondary_view.setXLink(self._plot_item)
            
            # 同步视图范围
            def update_secondary_view():
                if self._secondary_view:
                    self._secondary_view.setGeometry(self._plot_item.vb.sceneBoundingRect())
                    self._secondary_view.linkedViewChanged(self._plot_item.vb, self._secondary_view.XAxis)
            
            self._plot_item.vb.sigResized.connect(update_secondary_view)
        
        self._secondary_view.addItem(curve_data.curve_item)
    
    def remove_curve(self, name: str) -> bool:
        """移除曲线"""
        if name not in self._curves:
            return False
        
        curve_data = self._curves[name]
        
        # 从绘图项移除
        if curve_data.curve_item:
            if curve_data.use_secondary and self._secondary_view:
                self._secondary_view.removeItem(curve_data.curve_item)
            else:
                self._plot_item.removeItem(curve_data.curve_item)
        
        del self._curves[name]
        self._update_legend()
        
        return True
    
    def update_curve(self, curve_data: CurveData) -> bool:
        """更新曲线数据"""
        if curve_data.name not in self._curves:
            return False
        
        old_data = self._curves[curve_data.name]
        
        if old_data.curve_item:
            x, y = curve_data.get_display_data()
            old_data.curve_item.setData(x, y)
            old_data.curve_item.setPen(pg.mkPen(curve_data.color, width=curve_data.line_width))
            old_data.curve_item.setVisible(curve_data.visible)
        
        old_data.x_data = curve_data.x_data
        old_data.y_data = curve_data.y_data
        old_data.color = curve_data.color
        old_data.visible = curve_data.visible
        old_data.line_width = curve_data.line_width
        
        return True
    
    def set_visibility(self, name: str, visible: bool) -> bool:
        """设置曲线可见性"""
        if name not in self._curves:
            return False
        
        curve_data = self._curves[name]
        curve_data.visible = visible
        
        if curve_data.curve_item:
            curve_data.curve_item.setVisible(visible)
        
        self._update_legend()
        return True
    
    def toggle_visibility(self, name: str) -> bool:
        """切换曲线可见性"""
        if name not in self._curves:
            return False
        
        curve_data = self._curves[name]
        return self.set_visibility(name, not curve_data.visible)
    
    def get_visible_data(self, name: Optional[str] = None) -> Dict[str, np.ndarray]:
        """获取可见区域的数据"""
        result = {}
        
        if name:
            if name in self._curves and self._curves[name].visible:
                curve_data = self._curves[name]
                x, y = curve_data.get_display_data()
                result[name] = np.column_stack((x, y))
        else:
            for name, curve_data in self._curves.items():
                if curve_data.visible:
                    x, y = curve_data.get_display_data()
                    result[name] = np.column_stack((x, y))
        
        return result
    
    def clear(self):
        """清除所有曲线"""
        for name in list(self._curves.keys()):
            self.remove_curve(name)
        
        # 清除次坐标轴
        if self._secondary_view:
            self._plot_item.scene().removeItem(self._secondary_view)
            self._secondary_view = None
            self._plot_item.hideAxis('right')
    
    def _update_legend(self):
        """更新图例"""
        # 移除旧图例
        if self._legend:
            self._plot_item.scene().removeItem(self._legend)
            self._legend = None
        
        # 创建新图例（只包含可见曲线）
        visible_items = [
            (cd.curve_item, cd.name) 
            for cd in self._curves.values() 
            if cd.visible and cd.curve_item
        ]
        
        if visible_items:
            self._legend = InteractiveLegend(self, offset=(10, 10))
            self._legend.setParentItem(self._plot_item.graphicsItem())
            
            for item, name in visible_items:
                self._legend.addItem(item, name)

class Crosshair:
    """十字准星 - 显示鼠标位置和数据值"""
    
    def __init__(self, plot_item: pg.PlotItem):
        self._plot_item = plot_item
        self._v_line = pg.InfiniteLine(angle=90, movable=False, pen=pg.mkPen(QColor(100, 100, 100), style=Qt.DashLine))
        self._h_line = pg.InfiniteLine(angle=0, movable=False, pen=pg.mkPen(QColor(100, 100, 100), style=Qt.DashLine))
        self._text_item = pg.TextItem(anchor=(0, 1), color=QColor(80, 80, 80))
        self._text_item.setFont(QFont("Consolas", 9))
        self._visible = False
    
    def set_visible(self, visible: bool):
        """设置准星可见性"""
        self._visible = visible
        
        if visible:
            self._plot_item.addItem(self._v_line, ignoreBounds=True)
            self._plot_item.addItem(self._h_line, ignoreBounds=True)
            self._plot_item.addItem(self._text_item, ignoreBounds=True)
        else:
            self._plot_item.removeItem(self._v_line)
            self._plot_item.removeItem(self._h_line)
            self._plot_item.removeItem(self._text_item)
    
    def update_position(self, x: float, y: float, text: str = ""):
        """更新准星位置"""
        if not self._visible:
            return
        
        self._v_line.setPos(x)
        self._h_line.setPos(y)
        
        # 获取视图范围以定位文本
        view_range = self._plot_item.vb.viewRange()
        x_min, _ = view_range[0]
        y_max = view_range[1][1]
        
        self._text_item.setPos(x_min, y_max)
        self._text_item.setText(text)

class RegionSelector:
    """区间选择器"""
    
    def __init__(self, plot_item: pg.PlotItem):
        self._plot_item = plot_item
        self._region_item: Optional[pg.LinearRegionItem] = None
        self._start: float = 0.0
        self._end: float = 0.0
        self._enabled = False
    
    @property
    def region(self) -> Tuple[float, float]:
        """获取当前区间"""
        return (self._start, self._end)
    
    @region.setter
    def region(self, value: Tuple[float, float]):
        """设置区间"""
        self._start, self._end = value
        if self._region_item:
            self._region_item.setRegion([self._start, self._end])
    
    def set_enabled(self, enabled: bool):
        """启用/禁用区间选择"""
        self._enabled = enabled
        
        if enabled and not self._region_item:
            self._create_region_item()
        elif not enabled and self._region_item:
            self._destroy_region_item()
    
    def _create_region_item(self):
        """创建区间选择项"""
        self._region_item = pg.LinearRegionItem(
            [0, 1],
            orientation=pg.LinearRegionItem.Vertical,
            brush=QBrush(QColor(100, 150, 255, 50)),
            pen=pg.mkPen(QColor(100, 150, 255), width=1, style=Qt.DashLine)
        )
        self._region_item.sigRegionChanged.connect(self._on_region_changed)
        self._plot_item.addItem(self._region_item, ignoreBounds=True)
    
    def _destroy_region_item(self):
        """销毁区间选择项"""
        if self._region_item:
            self._plot_item.removeItem(self._region_item)
            self._region_item = None
    
    def _on_region_changed(self, region_item):
        """区间改变处理"""
        self._start, self._end = region_item.getRegion()

class ChartManager(QObject):
    """图表管理器 - 管理交互式图表"""
    
    # 信号
    region_changed = Signal(float, float)  # 区间改变 (start, end)
    cursor_moved = Signal(float, dict)     # 鼠标移动 (x, y_values)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        # 创建图形窗口
        self._win = pg.GraphicsLayoutWidget()
        self._win.setBackground(QColor(255, 255, 255))
        
        # 创建绘图项
        self._plot_item = self._win.addPlot()
        self._plot_item.getAxis('left').setPen(QColor(0, 0, 0))
        self._plot_item.getAxis('bottom').setPen(QColor(0, 0, 0))
        self._plot_item.getAxis('left').setTextPen(QColor(0, 0, 0))
        self._plot_item.getAxis('bottom').setTextPen(QColor(0, 0, 0))
        
        # 子管理器
        self._curve_manager = CurveManager(self._plot_item)
        self._crosshair = Crosshair(self._plot_item)
        self._region_selector = RegionSelector(self._plot_item)
        
        # X轴数据
        self._x_data: Optional[np.ndarray] = None
        self._x_label: str = ""
        
        # 存储原始视图范围
        self._original_range: Optional[Tuple[Tuple[float, float], Tuple[float, float]]] = None
        
        self._setup_interactions()
    
    def _setup_interactions(self):
        """设置交互事件"""
        # 鼠标移动事件
        self._plot_item.scene().sigMouseMoved.connect(self._on_mouse_moved)
        
        # 区间改变事件
        self._region_selector._on_region_changed = self._on_region_changed
        
        # 启用十字准星
        self._crosshair.set_visible(True)
        
        # 启用区间选择
        self._region_selector.set_enabled(True)
    
    def get_view(self) -> pg.GraphicsLayoutWidget:
        """获取图表视图"""
        return self._win
    
    def set_x_data(self, x_data: np.ndarray, label: str = ""):
        """设置X轴数据"""
        self._x_data = x_data
        self._x_label = label
        
        # 更新X轴标签
        if label:
            self._plot_item.setLabel('bottom', label, color=QColor(0, 0, 0))
        
        # 更新所有曲线的X数据
        for curve_data in self._curve_manager.curves.values():
            curve_data.x_data = x_data
            self._curve_manager.update_curve(curve_data)
    
    def add_curve(self, curve_data: CurveData):
        """添加曲线"""
        if self._x_data is not None and curve_data.x_data is None:
            curve_data.x_data = self._x_data
        
        self._curve_manager.add_curve(curve_data)
        
        # 存储原始视图范围
        if self._original_range is None:
            self._original_range = self._plot_item.vb.viewRange()
    
    def update_curve(self, curve_data: CurveData):
        """更新曲线"""
        if self._x_data is not None and curve_data.x_data is None:
            curve_data.x_data = self._x_data
        
        self._curve_manager.update_curve(curve_data)
    
    def remove_curve(self, name: str):
        """移除曲线"""
        self._curve_manager.remove_curve(name)
    
    def clear_curves(self):
        """清除所有曲线"""
        self._curve_manager.clear()
    
    def set_curve_visibility(self, name: str, visible: bool):
        """设置曲线可见性"""
        self._curve_manager.set_visibility(name, visible)
    
    def set_title(self, title: str):
        """设置图表标题"""
        self._plot_item.setTitle(title, color=QColor(0, 0, 0), size='12pt')
    
    def show_grid(self, show: bool = True):
        """显示/隐藏网格"""
        self._plot_item.showGrid(x=show, y=show, alpha=0.3)
    
    def show_legend(self, show: bool = True):
        """显示/隐藏图例"""
        if show:
            self._curve_manager._update_legend()
        else:
            if self._curve_manager._legend:
                self._plot_item.scene().removeItem(self._curve_manager._legend)
                self._curve_manager._legend = None
    
    def set_region(self, start: float, end: float):
        """设置选择区间"""
        self._region_selector.region = (start, end)
        self.region_changed.emit(start, end)
    
    def get_current_region(self) -> Optional[Tuple[float, float]]:
        """获取当前选中的区间"""
        return self._region_selector.region
    
    def get_visible_data(self, curve_name: Optional[str] = None) -> Dict[str, np.ndarray]:
        """获取可见区域的数据"""
        return self._curve_manager.get_visible_data(curve_name)
    
    def auto_fit(self):
        """自适应视图"""
        self._plot_item.autoRange()
    
    def reset_view(self):
        """重置视图到原始范围"""
        if self._original_range:
            x_range, y_range = self._original_range
            self._plot_item.setXRange(*x_range, padding=0)
            self._plot_item.setYRange(*y_range, padding=0)
        else:
            self.auto_fit()
    
    def _on_mouse_moved(self, pos: QPointF):
        """鼠标移动处理"""
        if self._plot_item.vb.sceneBoundingRect().contains(pos):
            mouse_point = self._plot_item.vb.mapSceneToView(pos)
            x = mouse_point.x()
            y = mouse_point.y()
            
            # 获取所有曲线在该X位置的Y值
            y_values = self._get_y_values_at_x(x)
            
            # 更新十字准星
            if y_values:
                text = f"X: {x:.4f}\n"
                text += "\n".join([f"{k}: {v:.4f}" for k, v in y_values.items()])
                self._crosshair.update_position(x, y, text)
            else:
                self._crosshair.update_position(x, y, f"X: {x:.4f}, Y: {y:.4f}")
            
            # 发射信号
            self.cursor_moved.emit(x, y_values)
    
    def _get_y_values_at_x(self, x: float) -> Dict[str, float]:
        """获取所有曲线在指定X位置的Y值"""
        result = {}
        
        if self._x_data is None:
            return result
        
        for name, curve_data in self._curve_manager.curves.items():
            if not curve_data.visible:
                continue
            
            # 找到最接近的X索引
            idx = np.argmin(np.abs(self._x_data - x))
            
            if 0 <= idx < len(curve_data.y_data):
                result[name] = curve_data.y_data[idx]
        
        return result
    
    def _on_region_changed(self, region_item):
        """区间改变处理"""
        start, end = region_item.getRegion()
        self.region_changed.emit(start, end)
