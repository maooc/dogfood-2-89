from typing import Dict, List, Optional, Tuple, Any
import pandas as pd
import numpy as np
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QSplitter, 
    QListWidget, QListWidgetItem, QCheckBox, QLabel,
    QFrame, QScrollArea, QPushButton, QComboBox,
    QGroupBox, QToolButton, QMenu, QSizePolicy
)
from PySide6.QtCore import Qt, Signal, QTimer, QPointF
from PySide6.QtGui import QColor, QFont, QAction
import pyqtgraph as pg
from dataclasses import dataclass, field
import config


@dataclass
class CurveConfig:
    name: str
    column: str
    color: str
    visible: bool = True
    use_secondary_y: bool = False
    line_width: float = 1.5
    line_style: Qt.PenStyle = Qt.SolidLine
    symbol: Optional[str] = None
    symbol_size: int = 5


class CrosshairPlotWidget(pg.PlotWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_crosshair()
        self._cursor_text = None
        self._v_line = None
        self._h_line = None
        self._cursor_info_label = None
        self._curves_data: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
        self._time_data: Optional[np.ndarray] = None
        
    def _setup_crosshair(self):
        self._v_line = pg.InfiniteLine(angle=90, movable=False, pen=pg.mkPen("#888888", width=1, style=Qt.DashLine))
        self._h_line = pg.InfiniteLine(angle=0, movable=False, pen=pg.mkPen("#888888", width=1, style=Qt.DashLine))
        self.addItem(self._v_line, ignoreBounds=True)
        self.addItem(self._h_line, ignoreBounds=True)
        self._v_line.setVisible(False)
        self._h_line.setVisible(False)
        
        self._cursor_info_label = pg.TextItem(anchor=(0, 1), color="#FFFFFF", fill="#333333")
        self._cursor_info_label.setFont(QFont("Consolas", 9))
        self.addItem(self._cursor_info_label)
        self._cursor_info_label.setVisible(False)
        
        self.scene().sigMouseMoved.connect(self._on_mouse_moved)
    
    def set_curves_data(self, curves_data: Dict[str, Tuple[np.ndarray, np.ndarray]], 
                         time_data: np.ndarray = None):
        self._curves_data = curves_data
        self._time_data = time_data
    
    def _on_mouse_moved(self, pos):
        if self.plotItem.vb.sceneBoundingRect().contains(pos):
            mouse_point = self.plotItem.vb.mapSceneToView(pos)
            x, y = mouse_point.x(), mouse_point.y()
            
            self._v_line.setPos(x)
            self._h_line.setPos(y)
            self._v_line.setVisible(True)
            self._h_line.setVisible(True)
            
            info_text = self._build_cursor_info(x, y)
            self._cursor_info_label.setPos(x, y)
            self._cursor_info_label.setText(info_text)
            self._cursor_info_label.setVisible(True)
        else:
            self._v_line.setVisible(False)
            self._h_line.setVisible(False)
            self._cursor_info_label.setVisible(False)
    
    def _build_cursor_info(self, x: float, y: float) -> str:
        lines = [f"X: {x:.4g}", f"Y: {y:.4g}"]
        
        if self._time_data is not None and len(self._time_data) > 0:
            idx = np.argmin(np.abs(self._time_data - x))
            if 0 <= idx < len(self._time_data):
                time_val = self._time_data[idx]
                lines[0] = f"X: {time_val:.4g} (idx: {idx})"
        
        for name, (x_data, y_data) in self._curves_data.items():
            if len(x_data) > 0:
                idx = np.argmin(np.abs(x_data - x))
                if 0 <= idx < len(y_data):
                    val = y_data[idx]
                    lines.append(f"{name}: {val:.4g}")
        
        return "\n".join(lines)
    
    def hide_crosshair(self):
        self._v_line.setVisible(False)
        self._h_line.setVisible(False)
        self._cursor_info_label.setVisible(False)


class DualAxisPlotWidget(QWidget):
    range_changed = Signal()
    curve_visibility_changed = Signal(str, bool)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._curves: Dict[str, pg.PlotDataItem] = {}
        self._curve_configs: Dict[str, CurveConfig] = {}
        self._primary_curves: List[str] = []
        self._secondary_curves: List[str] = []
        self._time_column: Optional[str] = None
        self._data: Optional[pd.DataFrame] = None
        self._color_index = 0
        
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        self._plot_widget = CrosshairPlotWidget()
        self._plot_widget.setBackground("#1e1e1e")
        self._plot_widget.showGrid(x=True, y=True, alpha=0.3)
        self._plot_widget.getAxis("left").setTextPen("#CCCCCC")
        self._plot_widget.getAxis("bottom").setTextPen("#CCCCCC")
        
        self._secondary_axis = pg.ViewBox()
        self._plot_widget.plotItem.scene().addItem(self._secondary_axis)
        self._plot_widget.plotItem.getAxis("right").linkToView(self._secondary_axis)
        self._plot_widget.plotItem.getAxis("right").setTextPen("#CCCCCC")
        self._secondary_axis.setXLink(self._plot_widget.plotItem)
        
        self._plot_widget.plotItem.vb.sigResized.connect(self._update_secondary_axis)
        
        layout.addWidget(self._plot_widget)
        
        self._setup_toolbar()
    
    def _setup_toolbar(self):
        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(5, 2, 5, 2)
        
        self._auto_range_btn = QPushButton("自适应")
        self._auto_range_btn.setFixedWidth(60)
        self._auto_range_btn.clicked.connect(self.auto_range)
        toolbar.addWidget(self._auto_range_btn)
        
        self._zoom_in_btn = QPushButton("放大")
        self._zoom_in_btn.setFixedWidth(50)
        self._zoom_in_btn.clicked.connect(self._zoom_in)
        toolbar.addWidget(self._zoom_in_btn)
        
        self._zoom_out_btn = QPushButton("缩小")
        self._zoom_out_btn.setFixedWidth(50)
        self._zoom_out_btn.clicked.connect(self._zoom_out)
        toolbar.addWidget(self._zoom_out_btn)
        
        self._reset_btn = QPushButton("重置")
        self._reset_btn.setFixedWidth(50)
        self._reset_btn.clicked.connect(self.reset_view)
        toolbar.addWidget(self._reset_btn)
        
        toolbar.addStretch()
        
        self._crosshair_cb = QCheckBox("十字线")
        self._crosshair_cb.setChecked(True)
        self._crosshair_cb.stateChanged.connect(self._toggle_crosshair)
        toolbar.addWidget(self._crosshair_cb)
        
        self.layout().addLayout(toolbar)
    
    def _update_secondary_axis(self):
        self._secondary_axis.setGeometry(self._plot_widget.plotItem.vb.sceneBoundingRect())
    
    def set_data(self, data: pd.DataFrame, time_column: str = None):
        self._data = data.copy()
        self._time_column = time_column
        self.clear_curves()
    
    def add_curve(self, column: str, config: CurveConfig = None) -> pg.PlotDataItem:
        if self._data is None or column not in self._data.columns:
            return None
        
        if config is None:
            config = CurveConfig(
                name=column,
                column=column,
                color=self._get_next_color(),
                visible=True,
                use_secondary_y=False
            )
        
        self._curve_configs[column] = config
        
        x_data = self._get_x_data()
        y_data = self._data[column].values
        
        if len(x_data) != len(y_data):
            min_len = min(len(x_data), len(y_data))
            x_data = x_data[:min_len]
            y_data = y_data[:min_len]
        
        valid_mask = ~(np.isnan(x_data) | np.isnan(y_data))
        x_data = x_data[valid_mask]
        y_data = y_data[valid_mask]
        
        pen = pg.mkPen(color=config.color, width=config.line_width, style=config.line_style)
        
        if config.use_secondary_y:
            curve = pg.PlotDataItem(x_data, y_data, pen=pen, name=config.name)
            self._secondary_axis.addItem(curve)
            self._secondary_curves.append(column)
        else:
            curve = self._plot_widget.plot(x_data, y_data, pen=pen, name=config.name)
            self._primary_curves.append(column)
        
        curve.setVisible(config.visible)
        self._curves[column] = curve
        
        self._update_crosshair_data()
        
        return curve
    
    def _get_x_data(self) -> np.ndarray:
        if self._time_column and self._time_column in self._data.columns:
            return self._data[self._time_column].values
        return np.arange(len(self._data))
    
    def _get_next_color(self) -> str:
        color = config.CHART_COLORS[self._color_index % len(config.CHART_COLORS)]
        self._color_index += 1
        return color
    
    def remove_curve(self, column: str):
        if column in self._curves:
            curve = self._curves.pop(column)
            if column in self._primary_curves:
                self._plot_widget.removeItem(curve)
                self._primary_curves.remove(column)
            else:
                self._secondary_axis.removeItem(curve)
                self._secondary_curves.remove(column)
            
            if column in self._curve_configs:
                del self._curve_configs[column]
            
            self._update_crosshair_data()
    
    def set_curve_visible(self, column: str, visible: bool):
        if column in self._curves:
            self._curves[column].setVisible(visible)
            if column in self._curve_configs:
                self._curve_configs[column].visible = visible
            self.curve_visibility_changed.emit(column, visible)
    
    def set_curve_secondary_y(self, column: str, use_secondary: bool):
        if column not in self._curves:
            return
        
        curve_config = self._curve_configs.get(column)
        if curve_config is None:
            return
        
        if curve_config.use_secondary_y == use_secondary:
            return
        
        self.remove_curve(column)
        curve_config.use_secondary_y = use_secondary
        self.add_curve(column, curve_config)
    
    def set_curve_color(self, column: str, color: str):
        if column not in self._curves:
            return
        
        curve_config = self._curve_configs.get(column)
        if curve_config is None:
            return
        
        curve_config.color = color
        
        curve = self._curves[column]
        pen = pg.mkPen(color=color, width=curve_config.line_width, style=curve_config.line_style)
        curve.setPen(pen)
        
        self._update_crosshair_data()
    
    def set_curve_line_width(self, column: str, width: float):
        if column not in self._curves:
            return
        
        curve_config = self._curve_configs.get(column)
        if curve_config is None:
            return
        
        curve_config.line_width = width
        
        curve = self._curves[column]
        pen = pg.mkPen(color=curve_config.color, width=width, style=curve_config.line_style)
        curve.setPen(pen)
    
    def clear_curves(self):
        for column in list(self._curves.keys()):
            self.remove_curve(column)
        self._color_index = 0
    
    def auto_range(self):
        self._plot_widget.autoRange()
        self._secondary_axis.enableAutoRange()
        self.range_changed.emit()
    
    def _zoom_in(self):
        self._plot_widget.plotItem.vb.scaleBy((0.8, 0.8))
        self._secondary_axis.scaleBy((0.8, 0.8))
    
    def _zoom_out(self):
        self._plot_widget.plotItem.vb.scaleBy((1.25, 1.25))
        self._secondary_axis.scaleBy((1.25, 1.25))
    
    def reset_view(self):
        self._plot_widget.plotItem.vb.enableAutoRange()
        self._secondary_axis.enableAutoRange()
        self.auto_range()
    
    def _toggle_crosshair(self, state):
        visible = state == Qt.Checked
        if visible:
            self._plot_widget._v_line.setVisible(True)
            self._plot_widget._h_line.setVisible(True)
        else:
            self._plot_widget.hide_crosshair()
    
    def _update_crosshair_data(self):
        curves_data = {}
        time_data = None
        
        for name, curve in self._curves.items():
            if curve.isVisible():
                x_data = curve.xData
                y_data = curve.yData
                if x_data is not None and y_data is not None:
                    curves_data[name] = (x_data, y_data)
        
        if self._time_column and self._data is not None:
            time_data = self._data[self._time_column].dropna().values
        
        self._plot_widget.set_curves_data(curves_data, time_data)
    
    def get_visible_range(self) -> Tuple[Tuple[float, float], Tuple[float, float]]:
        x_range = self._plot_widget.plotItem.vb.viewRange()[0]
        y_range = self._plot_widget.plotItem.vb.viewRange()[1]
        return (tuple(x_range), tuple(y_range))
    
    def set_visible_range(self, x_range: Tuple[float, float], y_range: Tuple[float, float] = None):
        self._plot_widget.setXRange(*x_range)
        if y_range:
            self._plot_widget.setYRange(*y_range)
    
    def export_image(self, file_path: str):
        from pyqtgraph import exporters
        exporter = exporters.ImageExporter(self._plot_widget.plotItem)
        exporter.export(file_path)
    
    def get_plot_widget(self) -> CrosshairPlotWidget:
        return self._plot_widget


class LegendPanel(QWidget):
    curve_toggled = Signal(str, bool)
    axis_changed = Signal(str, bool)
    color_changed = Signal(str, str)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._curve_items: Dict[str, QWidget] = {}
        self._setup_ui()
    
    def _setup_ui(self):
        self.setMinimumWidth(200)
        self.setMaximumWidth(300)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        
        header = QLabel("曲线图例")
        header.setStyleSheet("font-weight: bold; font-size: 12px;")
        layout.addWidget(header)
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        
        self._curves_container = QWidget()
        self._curves_layout = QVBoxLayout(self._curves_container)
        self._curves_layout.setAlignment(Qt.AlignTop)
        self._curves_layout.setContentsMargins(0, 0, 0, 0)
        self._curves_layout.setSpacing(2)
        
        scroll.setWidget(self._curves_container)
        layout.addWidget(scroll)
    
    def add_curve(self, name: str, color: str, visible: bool = True, use_secondary_y: bool = False):
        if name in self._curve_items:
            return
        
        item_widget = QWidget()
        item_layout = QHBoxLayout(item_widget)
        item_layout.setContentsMargins(2, 2, 2, 2)
        item_layout.setSpacing(5)
        
        cb = QCheckBox()
        cb.setChecked(visible)
        cb.stateChanged.connect(lambda state, n=name: self.curve_toggled.emit(n, state == Qt.Checked))
        item_layout.addWidget(cb)
        
        color_btn = QToolButton()
        color_btn.setFixedSize(16, 16)
        color_btn.setStyleSheet(f"background-color: {color}; border: 1px solid #555;")
        color_btn.clicked.connect(lambda checked, n=name: self._on_color_click(n))
        item_layout.addWidget(color_btn)
        
        label = QLabel(name)
        label.setWordWrap(True)
        item_layout.addWidget(label)
        
        item_layout.addStretch()
        
        axis_combo = QComboBox()
        axis_combo.addItems(["左Y轴", "右Y轴"])
        axis_combo.setCurrentIndex(1 if use_secondary_y else 0)
        axis_combo.setFixedWidth(60)
        axis_combo.currentIndexChanged.connect(
            lambda idx, n=name: self.axis_changed.emit(n, idx == 1)
        )
        item_layout.addWidget(axis_combo)
        
        self._curves_layout.addWidget(item_widget)
        self._curve_items[name] = item_widget
    
    def remove_curve(self, name: str):
        if name in self._curve_items:
            widget = self._curve_items.pop(name)
            self._curves_layout.removeWidget(widget)
            widget.deleteLater()
    
    def clear_curves(self):
        for name in list(self._curve_items.keys()):
            self.remove_curve(name)
    
    def set_curve_visible(self, name: str, visible: bool):
        if name in self._curve_items:
            cb = self._curve_items[name].findChild(QCheckBox)
            if cb:
                cb.blockSignals(True)
                cb.setChecked(visible)
                cb.blockSignals(False)
    
    def update_curve_color(self, name: str, color: str):
        if name in self._curve_items:
            widget = self._curve_items[name]
            color_btn = widget.findChild(QToolButton)
            if color_btn:
                color_btn.setStyleSheet(f"background-color: {color}; border: 1px solid #555;")
    
    def _on_color_click(self, name: str):
        from PySide6.QtWidgets import QColorDialog
        color = QColorDialog.getColor()
        if color.isValid():
            self.update_curve_color(name, color.name())
            self.color_changed.emit(name, color.name())


class ChartPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        splitter = QSplitter(Qt.Horizontal)
        
        self._plot_widget = DualAxisPlotWidget()
        self._legend_panel = LegendPanel()
        
        splitter.addWidget(self._plot_widget)
        splitter.addWidget(self._legend_panel)
        splitter.setSizes([800, 200])
        
        self._legend_panel.curve_toggled.connect(self._on_curve_toggled)
        self._legend_panel.axis_changed.connect(self._on_axis_changed)
        self._legend_panel.color_changed.connect(self._on_color_changed)
        
        layout.addWidget(splitter)
    
    def set_data(self, data: pd.DataFrame, time_column: str = None):
        self._plot_widget.set_data(data, time_column)
        self._legend_panel.clear_curves()
        
        numeric_cols = data.select_dtypes(include=[np.number]).columns.tolist()
        if time_column and time_column in numeric_cols:
            numeric_cols.remove(time_column)
        
        for i, col in enumerate(numeric_cols):
            color = config.CHART_COLORS[i % len(config.CHART_COLORS)]
            self._plot_widget.add_curve(col)
            self._legend_panel.add_curve(col, color, True, False)
    
    def add_curve(self, column: str, color: str = None, use_secondary_y: bool = False):
        if color is None:
            color = self._plot_widget._get_next_color()
        self._plot_widget.add_curve(column)
        self._legend_panel.add_curve(column, color, True, use_secondary_y)
    
    def remove_curve(self, column: str):
        self._plot_widget.remove_curve(column)
        self._legend_panel.remove_curve(column)
    
    def clear_curves(self):
        self._plot_widget.clear_curves()
        self._legend_panel.clear_curves()
    
    def _on_curve_toggled(self, name: str, visible: bool):
        self._plot_widget.set_curve_visible(name, visible)
    
    def _on_axis_changed(self, name: str, use_secondary: bool):
        self._plot_widget.set_curve_secondary_y(name, use_secondary)
    
    def _on_color_changed(self, name: str, color: str):
        self._plot_widget.set_curve_color(name, color)
        self._update_legend_color(name, color)
    
    def _update_legend_color(self, name: str, color: str):
        self._legend_panel.update_curve_color(name, color)
    
    def get_plot_widget(self) -> DualAxisPlotWidget:
        return self._plot_widget
    
    def export_image(self, file_path: str):
        self._plot_widget.export_image(file_path)
