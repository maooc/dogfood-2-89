#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
图表展示部件 - 使用pyqtgraph实现交互式图表
"""
import pandas as pd
import numpy as np
from typing import Optional, Dict, List, Any
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
                               QLabel, QGroupBox, QFormLayout, QComboBox,
                               QCheckBox, QScrollArea, QFrame, QSplitter,
                               QListWidget, QListWidgetItem, QColorDialog,
                               QLineEdit, QSpinBox, QDoubleSpinBox)
from PySide6.QtCore import Qt, Signal, Slot, QRectF
from PySide6.QtGui import QColor, QBrush, QPen, QFont, QCursor
import pyqtgraph as pg

from app.core.chart_manager import ChartManager, CurveData

class CurveListItemWidget(QWidget):
    """曲线列表项部件"""
    
    visibility_changed = Signal(str, bool)  # 曲线名称，可见性
    color_changed = Signal(str, QColor)      # 曲线名称，颜色
    remove_requested = Signal(str)           # 曲线名称
    
    def __init__(self, curve_name: str, color: QColor, visible: bool = True, parent=None):
        super().__init__(parent)
        self.curve_name = curve_name
        self._visible = visible
        self._color = color
        self._setup_ui()
    
    def _setup_ui(self):
        """设置UI界面"""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(6)
        
        # 可见性复选框
        self.visible_check = QCheckBox()
        self.visible_check.setChecked(self._visible)
        self.visible_check.toggled.connect(self._on_visibility_changed)
        layout.addWidget(self.visible_check)
        
        # 颜色按钮
        self.color_btn = QPushButton()
        self.color_btn.setFixedSize(20, 20)
        self.color_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self._color.name()};
                border: 1px solid #ccc;
                border-radius: 3px;
            }}
        """)
        self.color_btn.clicked.connect(self._choose_color)
        layout.addWidget(self.color_btn)
        
        # 曲线名称标签
        self.name_label = QLabel(self.curve_name)
        self.name_label.setFont(QFont("", 9))
        layout.addWidget(self.name_label, 1)
        
        # 删除按钮
        self.remove_btn = QPushButton("×")
        self.remove_btn.setFixedSize(20, 20)
        self.remove_btn.setStyleSheet("""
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
        self.remove_btn.clicked.connect(lambda: self.remove_requested.emit(self.curve_name))
        layout.addWidget(self.remove_btn)
    
    @Slot(bool)
    def _on_visibility_changed(self, visible: bool):
        """可见性改变"""
        self._visible = visible
        self.visibility_changed.emit(self.curve_name, visible)
    
    @Slot()
    def _choose_color(self):
        """选择颜色"""
        color = QColorDialog.getColor(self._color, self, "选择曲线颜色")
        if color.isValid():
            self._color = color
            self.color_btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {self._color.name()};
                    border: 1px solid #ccc;
                    border-radius: 3px;
                }}
            """)
            self.color_changed.emit(self.curve_name, color)

class ChartWidget(QWidget):
    """图表展示部件"""
    
    # 信号
    region_selected = Signal(float, float)  # 选中的X轴区间 (start, end)
    cursor_moved = Signal(float, Dict[str, float])  # 鼠标位置，各曲线Y值
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._data: Optional[pd.DataFrame] = None
        self._chart_manager = ChartManager()
        self._curves: Dict[str, CurveData] = {}
        self._setup_ui()
        self._connect_signals()
    
    def _setup_ui(self):
        """设置UI界面"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(10)
        
        # 创建分割器
        splitter = QSplitter(Qt.Horizontal)
        
        # 左侧：曲线管理
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(10)
        
        # 曲线选择
        curve_group = QGroupBox("曲线管理")
        curve_layout = QFormLayout(curve_group)
        
        self.x_axis_combo = QComboBox()
        curve_layout.addRow("X轴:", self.x_axis_combo)
        
        self.y_axis_combo = QComboBox()
        self.y_axis_combo.addItem("")
        curve_layout.addRow("Y轴1:", self.y_axis_combo)
        
        self.y2_axis_combo = QComboBox()
        self.y2_axis_combo.addItem("")
        curve_layout.addRow("Y轴2(双):", self.y2_axis_combo)
        
        self.add_curve_btn = QPushButton("添加曲线")
        self.add_curve_btn.clicked.connect(self._add_selected_curve)
        curve_layout.addRow(self.add_curve_btn)
        
        left_layout.addWidget(curve_group)
        
        # 已添加曲线列表
        list_group = QGroupBox("已添加曲线")
        list_layout = QVBoxLayout(list_group)
        
        self.curve_list = QListWidget()
        list_layout.addWidget(self.curve_list)
        
        # 曲线操作按钮
        curve_btn_layout = QHBoxLayout()
        self.clear_curves_btn = QPushButton("清空")
        self.clear_curves_btn.clicked.connect(self._clear_all_curves)
        curve_btn_layout.addWidget(self.clear_curves_btn)
        list_layout.addLayout(curve_btn_layout)
        
        left_layout.addWidget(list_group)
        
        # 图表设置
        settings_group = QGroupBox("图表设置")
        settings_layout = QFormLayout(settings_group)
        
        self.title_edit = QLineEdit("实验数据曲线")
        settings_layout.addRow("标题:", self.title_edit)
        
        self.show_grid_check = QCheckBox("显示网格")
        self.show_grid_check.setChecked(True)
        settings_layout.addRow(self.show_grid_check)
        
        self.show_legend_check = QCheckBox("显示图例")
        self.show_legend_check.setChecked(True)
        settings_layout.addRow(self.show_legend_check)
        
        self.show_tooltip_check = QCheckBox("显示数据提示")
        self.show_tooltip_check.setChecked(True)
        settings_layout.addRow(self.show_tooltip_check)
        
        left_layout.addWidget(settings_group)
        
        # 区间选择
        region_group = QGroupBox("区间选择")
        region_layout = QFormLayout(region_group)
        
        self.region_start = QDoubleSpinBox()
        self.region_start.setRange(-1e18, 1e18)
        self.region_start.setDecimals(6)
        region_layout.addRow("起始X:", self.region_start)
        
        self.region_end = QDoubleSpinBox()
        self.region_end.setRange(-1e18, 1e18)
        self.region_end.setDecimals(6)
        region_layout.addRow("结束X:", self.region_end)
        
        self.select_region_btn = QPushButton("设置区间")
        self.select_region_btn.clicked.connect(self._set_region_from_input)
        region_layout.addRow(self.select_region_btn)
        
        left_layout.addWidget(region_group)
        
        left_layout.addStretch()
        
        # 右侧：图表区域
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        
        # 图表工具栏
        toolbar_layout = QHBoxLayout()
        
        self.zoom_in_btn = QPushButton("放大")
        self.zoom_in_btn.clicked.connect(self._zoom_in)
        toolbar_layout.addWidget(self.zoom_in_btn)
        
        self.zoom_out_btn = QPushButton("缩小")
        self.zoom_out_btn.clicked.connect(self._zoom_out)
        toolbar_layout.addWidget(self.zoom_out_btn)
        
        self.auto_fit_btn = QPushButton("自适应")
        self.auto_fit_btn.clicked.connect(self._auto_fit)
        toolbar_layout.addWidget(self.auto_fit_btn)
        
        self.reset_btn = QPushButton("重置")
        self.reset_btn.clicked.connect(self._reset_view)
        toolbar_layout.addWidget(self.reset_btn)
        
        toolbar_layout.addStretch()
        
        # 鼠标位置显示
        self.cursor_label = QLabel("X: ---, Y: ---")
        self.cursor_label.setFont(QFont("Consolas", 9))
        toolbar_layout.addWidget(self.cursor_label)
        
        right_layout.addLayout(toolbar_layout)
        
        # 图表视图
        self.chart_view = self._chart_manager.get_view()
        right_layout.addWidget(self.chart_view, 1)
        
        # 添加到分割器
        splitter.addWidget(left_panel)
        splitter.addWidget(right_panel)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        
        main_layout.addWidget(splitter)
    
    def _connect_signals(self):
        """连接信号"""
        self._chart_manager.region_changed.connect(self._on_region_changed)
        self._chart_manager.cursor_moved.connect(self._on_cursor_moved)
        
        # X轴改变时更新Y轴可选列表
        self.x_axis_combo.currentTextChanged.connect(self._on_x_axis_changed)
        
        # 图表设置改变
        self.title_edit.editingFinished.connect(self._update_chart_title)
        self.show_grid_check.toggled.connect(self._toggle_grid)
        self.show_legend_check.toggled.connect(self._toggle_legend)
    
    def set_data(self, data: pd.DataFrame):
        """设置数据"""
        self._data = data
        
        # 更新列选择下拉框
        columns = list(data.columns)
        
        self.x_axis_combo.clear()
        self.y_axis_combo.clear()
        self.y2_axis_combo.clear()
        
        self.y_axis_combo.addItem("")
        self.y2_axis_combo.addItem("")
        
        # 尝试自动识别时间列作为X轴
        time_columns = []
        numeric_columns = []
        
        for col in columns:
            if pd.api.types.is_datetime64_any_dtype(data[col]):
                time_columns.append(col)
            elif pd.api.types.is_numeric_dtype(data[col]):
                numeric_columns.append(col)
        
        # 优先添加时间列
        all_columns = time_columns + numeric_columns
        self.x_axis_combo.addItems(all_columns)
        self.y_axis_combo.addItems(numeric_columns)
        self.y2_axis_combo.addItems(numeric_columns)
        
        # 默认选择
        if time_columns:
            self.x_axis_combo.setCurrentText(time_columns[0])
        elif numeric_columns:
            self.x_axis_combo.setCurrentText(numeric_columns[0])
        
        # 自动添加第一条数值曲线
        if len(numeric_columns) >= 1:
            self.y_axis_combo.setCurrentText(numeric_columns[0])
            self._add_curve(numeric_columns[0], use_secondary=False)
    
    @Slot(str)
    def _on_x_axis_changed(self, x_column: str):
        """X轴改变处理"""
        if x_column and self._data is not None:
            # 更新图表管理器的X数据
            x_data = self._data[x_column].values
            
            # 如果是时间类型，转换为时间戳
            if pd.api.types.is_datetime64_any_dtype(self._data[x_column]):
                x_data = self._data[x_column].astype(np.int64) // 10**9
            
            self._chart_manager.set_x_data(x_data, x_column)
            self._update_curve_data()
    
    @Slot()
    def _add_selected_curve(self):
        """添加选中的曲线"""
        y_column = self.y_axis_combo.currentText()
        y2_column = self.y2_axis_combo.currentText()
        
        if y_column:
            self._add_curve(y_column, use_secondary=False)
        
        if y2_column and y2_column != y_column:
            self._add_curve(y2_column, use_secondary=True)
    
    def _add_curve(self, column_name: str, use_secondary: bool = False):
        """添加单条曲线"""
        if self._data is None or column_name in self._curves:
            return
        
        if not pd.api.types.is_numeric_dtype(self._data[column_name]):
            return
        
        y_data = self._data[column_name].values
        curve_data = CurveData(
            name=column_name,
            y_data=y_data,
            use_secondary=use_secondary
        )
        
        self._curves[column_name] = curve_data
        self._chart_manager.add_curve(curve_data)
        
        # 添加到列表
        self._add_curve_to_list(column_name, curve_data.color)
        
        # 更新图表标题
        self._chart_manager.set_title(self.title_edit.text())
        self._chart_manager.show_grid(self.show_grid_check.isChecked())
        self._chart_manager.show_legend(self.show_legend_check.isChecked())
    
    def _add_curve_to_list(self, curve_name: str, color: QColor):
        """添加曲线到列表显示"""
        item = QListWidgetItem(self.curve_list)
        widget = CurveListItemWidget(curve_name, color)
        
        widget.visibility_changed.connect(self._on_curve_visibility_changed)
        widget.color_changed.connect(self._on_curve_color_changed)
        widget.remove_requested.connect(self._remove_curve)
        
        item.setSizeHint(widget.sizeHint())
        self.curve_list.setItemWidget(item, widget)
    
    def _update_curve_data(self):
        """更新所有曲线的数据"""
        for name, curve_data in self._curves.items():
            if name in self._data.columns:
                curve_data.y_data = self._data[name].values
                self._chart_manager.update_curve(curve_data)
    
    @Slot(str, bool)
    def _on_curve_visibility_changed(self, curve_name: str, visible: bool):
        """曲线可见性改变"""
        self._chart_manager.set_curve_visibility(curve_name, visible)
    
    @Slot()
    def _update_chart_title(self):
        """更新图表标题"""
        self._chart_manager.set_title(self.title_edit.text())
    
    @Slot(bool)
    def _toggle_grid(self, show: bool):
        """切换网格显示"""
        self._chart_manager.show_grid(show)
    
    @Slot(bool)
    def _toggle_legend(self, show: bool):
        """切换图例显示"""
        self._chart_manager.show_legend(show)
    
    @Slot(str, QColor)
    def _on_curve_color_changed(self, curve_name: str, color: QColor):
        """曲线颜色改变"""
        if curve_name in self._curves:
            self._curves[curve_name].color = color
            self._chart_manager.update_curve(self._curves[curve_name])
    
    @Slot(str)
    def _remove_curve(self, curve_name: str):
        """移除曲线"""
        if curve_name in self._curves:
            del self._curves[curve_name]
            self._chart_manager.remove_curve(curve_name)
            
            # 从列表中移除
            for i in range(self.curve_list.count()):
                item = self.curve_list.item(i)
                widget = self.curve_list.itemWidget(item)
                if widget and widget.curve_name == curve_name:
                    self.curve_list.takeItem(i)
                    break
    
    @Slot()
    def _clear_all_curves(self):
        """清空所有曲线"""
        self._curves.clear()
        self._chart_manager.clear_curves()
        self.curve_list.clear()
    
    @Slot(float, float)
    def _on_region_changed(self, start: float, end: float):
        """区间选择改变"""
        self.region_start.setValue(start)
        self.region_end.setValue(end)
        self.region_selected.emit(start, end)
    
    @Slot(float, dict)
    def _on_cursor_moved(self, x: float, y_values: Dict[str, float]):
        """鼠标移动"""
        if self.show_tooltip_check.isChecked():
            y_text = ", ".join([f"{k}: {v:.4f}" for k, v in y_values.items()])
            self.cursor_label.setText(f"X: {x:.4f}, Y: [{y_text}]")
        
        self.cursor_moved.emit(x, y_values)
    
    @Slot()
    def _set_region_from_input(self):
        """从输入框设置区间"""
        start = self.region_start.value()
        end = self.region_end.value()
        self._chart_manager.set_region(start, end)
    
    @Slot()
    def _zoom_in(self):
        """放大"""
        view_box = self._chart_manager._plot_item.vb
        view_box.scaleBy((0.8, 0.8))
    
    @Slot()
    def _zoom_out(self):
        """缩小"""
        view_box = self._chart_manager._plot_item.vb
        view_box.scaleBy((1.25, 1.25))
    
    @Slot()
    def _auto_fit(self):
        """自适应视图"""
        self._chart_manager.auto_fit()
    
    @Slot()
    def _reset_view(self):
        """重置视图"""
        self._chart_manager.reset_view()
    
    def get_current_region(self) -> Optional[tuple]:
        """获取当前选中的区间"""
        return self._chart_manager.get_current_region()
    
    def get_visible_data(self, curve_name: Optional[str] = None) -> Dict[str, np.ndarray]:
        """获取可见区域的数据"""
        return self._chart_manager.get_visible_data(curve_name)
