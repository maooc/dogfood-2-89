#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据导入部件
"""
import pandas as pd
import numpy as np
from typing import Optional, Dict, List, Any
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, 
                               QLabel, QTableWidget, QTableWidgetItem, QHeaderView,
                               QGroupBox, QFormLayout, QSpinBox, QComboBox,
                               QLineEdit, QFileDialog, QProgressBar, QSplitter,
                               QCheckBox, QTabWidget)
from PySide6.QtCore import Qt, Signal, Slot, QThread, QMutex, QMutexLocker
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QImage, QPixmap, QPainter, QBrush, QColor, QPen
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg

from app.core.data_importer import DataImporter
from app.utils.helpers import (show_error_message, detect_time_column, 
                               detect_numeric_columns, get_memory_usage)

class ThumbnailGenerator(QThread):
    """缩略图生成线程"""
    thumbnail_ready = Signal(QPixmap)
    error_occurred = Signal(str)
    
    def __init__(self, data: pd.DataFrame, width: int = 400, height: int = 200):
        super().__init__()
        self._data = data
        self._width = width
        self._height = height
        self._mutex = QMutex()
        self._is_cancelled = False
    
    def run(self):
        """生成缩略图"""
        try:
            pixmap = self._generate_thumbnail()
            if not self._is_cancelled:
                self.thumbnail_ready.emit(pixmap)
        except Exception as e:
            self.error_occurred.emit(str(e))
    
    def _generate_thumbnail(self) -> QPixmap:
        """生成数据预览缩略图"""
        # 创建matplotlib图像
        fig = Figure(figsize=(self._width / 100, self._height / 100), dpi=100)
        canvas = FigureCanvasAgg(fig)
        ax = fig.add_subplot(111)
        
        # 设置样式
        ax.set_facecolor('#f5f5f5')
        fig.patch.set_facecolor('#ffffff')
        
        # 获取数值列
        numeric_cols = detect_numeric_columns(self._data)
        if not numeric_cols:
            # 没有数值列，显示文本信息
            ax.text(0.5, 0.5, '无可视化数据', 
                    horizontalalignment='center',
                    verticalalignment='center',
                    transform=ax.transAxes,
                    fontsize=12, color='#666666')
            ax.set_xticks([])
            ax.set_yticks([])
        else:
            # 只绘制前5个数值列的缩略图
            plot_cols = numeric_cols[:5]
            
            # 检测时间列作为X轴
            time_col = detect_time_column(self._data)
            x_data = None
            if time_col:
                x_data = self._data[time_col].values
            
            # 颜色循环
            colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd']
            
            # 绘制曲线
            for i, col in enumerate(plot_cols):
                y_data = self._data[col].values
                
                if x_data is not None and len(x_data) == len(y_data):
                    # 尝试将时间转换为数值
                    if isinstance(x_data[0], (np.datetime64, pd.Timestamp)):
                        x_vals = np.arange(len(y_data))
                    else:
                        x_vals = x_data
                else:
                    x_vals = np.arange(len(y_data))
                
                # 降采样以加快绘制速度
                if len(x_vals) > 1000:
                    step = len(x_vals) // 1000
                    x_vals = x_vals[::step]
                    y_data = y_data[::step]
                
                ax.plot(x_vals, y_data, label=col, color=colors[i % len(colors)], 
                        linewidth=1, alpha=0.8)
            
            ax.set_title('数据预览', fontsize=10, pad=10)
            ax.legend(loc='upper right', fontsize=8)
            ax.grid(True, linestyle='--', alpha=0.3)
        
        fig.tight_layout()
        
        # 转换为QPixmap
        canvas.draw()
        buf = canvas.buffer_rgba()
        width, height = canvas.get_width_height()
        image = QImage(buf, width, height, QImage.Format_RGBA8888)
        pixmap = QPixmap.fromImage(image)
        
        return pixmap
    
    def cancel(self):
        """取消生成"""
        with QMutexLocker(self._mutex):
            self._is_cancelled = True

class DataImportWidget(QWidget):
    """数据导入部件"""
    data_imported = Signal(pd.DataFrame)
    data_previewed = Signal(pd.DataFrame)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._data_importer = DataImporter()
        self._current_file = ''
        self._preview_data: Optional[pd.DataFrame] = None
        self._thumbnail_generator: Optional[ThumbnailGenerator] = None
        self._init_ui()
        self._setup_connections()
    
    def _init_ui(self):
        """初始化UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)
        
        # 顶部：文件选择和导入选项
        top_group = QGroupBox("文件选择")
        top_layout = QFormLayout(top_group)
        
        # 文件路径
        file_layout = QHBoxLayout()
        self._file_path_edit = QLineEdit()
        self._file_path_edit.setPlaceholderText("请选择CSV或Excel文件...")
        self._file_path_edit.setReadOnly(True)
        self._browse_btn = QPushButton("浏览...")
        self._import_btn = QPushButton("导入数据")
        self._import_btn.setEnabled(False)
        file_layout.addWidget(self._file_path_edit)
        file_layout.addWidget(self._browse_btn)
        file_layout.addWidget(self._import_btn)
        top_layout.addRow("文件路径:", file_layout)
        
        # 导入选项
        options_layout = QHBoxLayout()
        
        self._encoding_combo = QComboBox()
        self._encoding_combo.addItems(['utf-8', 'gbk', 'gb2312', 'latin1'])
        options_layout.addWidget(QLabel("编码:"))
        options_layout.addWidget(self._encoding_combo)
        
        self._sheet_combo = QComboBox()
        self._sheet_combo.setEnabled(False)
        options_layout.addWidget(QLabel("工作表:"))
        options_layout.addWidget(self._sheet_combo)
        
        self._header_check = QCheckBox("包含表头")
        self._header_check.setChecked(True)
        options_layout.addWidget(self._header_check)
        
        self._preview_rows_spin = QSpinBox()
        self._preview_rows_spin.setRange(10, 1000)
        self._preview_rows_spin.setValue(100)
        options_layout.addWidget(QLabel("预览行数:"))
        options_layout.addWidget(self._preview_rows_spin)
        
        top_layout.addRow("选项:", options_layout)
        
        main_layout.addWidget(top_group)
        
        # 进度条
        self._progress_bar = QProgressBar()
        self._progress_bar.setVisible(False)
        main_layout.addWidget(self._progress_bar)
        
        # 文件信息
        self._info_label = QLabel("尚未选择文件")
        main_layout.addWidget(self._info_label)
        
        # 预览标签页
        preview_tab = QTabWidget()
        
        # 表格预览页
        table_page = QWidget()
        table_layout = QVBoxLayout(table_page)
        
        self._preview_table = QTableWidget()
        self._preview_table.setAlternatingRowColors(True)
        self._preview_table.setSortingEnabled(False)
        self._preview_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        table_layout.addWidget(self._preview_table)
        
        preview_tab.addTab(table_page, "表格预览")
        
        # 图表预览页
        chart_page = QWidget()
        chart_layout = QVBoxLayout(chart_page)
        
        self._thumbnail_label = QLabel("选择文件后将显示数据预览图表")
        self._thumbnail_label.setAlignment(Qt.AlignCenter)
        self._thumbnail_label.setStyleSheet("""
            QLabel {
                border: 2px dashed #cccccc;
                border-radius: 8px;
                padding: 20px;
                background-color: #fafafa;
                color: #888888;
            }
        """)
        chart_layout.addWidget(self._thumbnail_label)
        
        preview_tab.addTab(chart_page, "图表预览")
        
        main_layout.addWidget(preview_tab, 1)
        
        # 启用拖放
        self.setAcceptDrops(True)
    
    def _setup_connections(self):
        """设置信号连接"""
        self._browse_btn.clicked.connect(self._on_browse_clicked)
        self._import_btn.clicked.connect(self._on_import_clicked)
        self._sheet_combo.currentTextChanged.connect(self._on_sheet_changed)
        self._preview_rows_spin.valueChanged.connect(self._update_preview)
    
    def dragEnterEvent(self, event: QDragEnterEvent):
        """拖入事件"""
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
    
    def dropEvent(self, event: QDropEvent):
        """放下事件"""
        urls = event.mimeData().urls()
        if urls:
            file_path = urls[0].toLocalFile()
            if file_path.lower().endswith(('.csv', '.xlsx', '.xls')):
                self._load_file(file_path)
    
    @Slot()
    def _on_browse_clicked(self):
        """浏览按钮点击"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择数据文件",
            "",
            "数据文件 (*.csv *.xlsx *.xls);;所有文件 (*)"
        )
        if file_path:
            self._load_file(file_path)
    
    def _load_file(self, file_path: str):
        """加载文件"""
        self._current_file = file_path
        self._file_path_edit.setText(file_path)
        
        # 更新工作表列表（仅Excel文件）
        if file_path.lower().endswith(('.xlsx', '.xls')):
            sheets = self._data_importer.get_sheet_names(file_path)
            self._sheet_combo.clear()
            self._sheet_combo.addItems(sheets)
            self._sheet_combo.setEnabled(True)
        else:
            self._sheet_combo.clear()
            self._sheet_combo.setEnabled(False)
        
        self._import_btn.setEnabled(True)
        self._update_preview()
    
    @Slot()
    def _on_sheet_changed(self):
        """工作表切换"""
        self._update_preview()
    
    def _update_preview(self):
        """更新预览"""
        if not self._current_file:
            return
        
        kwargs = self._get_import_kwargs()
        rows = self._preview_rows_spin.value()
        
        self._preview_data = self._data_importer.preview(
            self._current_file, rows=rows, **kwargs
        )
        
        if self._preview_data is not None:
            self._show_preview_data(self._preview_data)
            self._update_file_info()
            self.data_previewed.emit(self._preview_data)
    
    def _get_import_kwargs(self) -> Dict[str, Any]:
        """获取导入参数"""
        kwargs = {}
        
        if not self._header_check.isChecked():
            kwargs['header'] = None
        
        if self._current_file.lower().endswith('.csv'):
            kwargs['encoding'] = self._encoding_combo.currentText()
        elif self._sheet_combo.isEnabled():
            sheet_name = self._sheet_combo.currentText()
            if sheet_name:
                kwargs['sheet_name'] = sheet_name
        
        return kwargs
    
    def _show_preview_data(self, df: pd.DataFrame):
        """显示预览数据"""
        self._preview_table.clear()
        self._preview_table.setRowCount(len(df))
        self._preview_table.setColumnCount(len(df.columns))
        
        # 设置表头
        headers = [str(col) for col in df.columns]
        self._preview_table.setHorizontalHeaderLabels(headers)
        
        # 填充数据
        for row in range(len(df)):
            for col in range(len(df.columns)):
                value = df.iloc[row, col]
                item = QTableWidgetItem(str(value))
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                self._preview_table.setItem(row, col, item)
        
        self._preview_table.resizeColumnsToContents()
        
        # 生成缩略图
        self._generate_thumbnail(df)
    
    def _generate_thumbnail(self, df: pd.DataFrame):
        """生成数据缩略图"""
        # 取消之前的生成任务
        if self._thumbnail_generator and self._thumbnail_generator.isRunning():
            self._thumbnail_generator.cancel()
            self._thumbnail_generator.wait()
        
        # 创建新的生成器
        self._thumbnail_generator = ThumbnailGenerator(df, width=600, height=300)
        self._thumbnail_generator.thumbnail_ready.connect(self._on_thumbnail_ready)
        self._thumbnail_generator.error_occurred.connect(self._on_thumbnail_error)
        self._thumbnail_generator.start()
        
        # 显示加载提示
        self._thumbnail_label.setText("正在生成预览...")
        self._thumbnail_label.setStyleSheet("""
            QLabel {
                border: 2px dashed #cccccc;
                border-radius: 8px;
                padding: 20px;
                background-color: #f0f8ff;
                color: #666666;
            }
        """)
    
    @Slot(QPixmap)
    def _on_thumbnail_ready(self, pixmap: QPixmap):
        """缩略图生成完成"""
        self._thumbnail_label.setPixmap(pixmap)
        self._thumbnail_label.setStyleSheet("""
            QLabel {
                border: 1px solid #cccccc;
                border-radius: 8px;
                padding: 5px;
                background-color: #ffffff;
            }
        """)
    
    @Slot(str)
    def _on_thumbnail_error(self, error_msg: str):
        """缩略图生成错误"""
        self._thumbnail_label.setText(f"生成预览失败:\n{error_msg}")
        self._thumbnail_label.setStyleSheet("""
            QLabel {
                border: 2px dashed #ffcccc;
                border-radius: 8px;
                padding: 20px;
                background-color: #fff5f5;
                color: #cc0000;
            }
        """)
    
    def _update_file_info(self):
        """更新文件信息"""
        if self._preview_data is None:
            return
        
        info = (f"预览行数: {len(self._preview_data)}, "
                f"列数: {len(self._preview_data.columns)}, "
                f"内存使用: {get_memory_usage(self._preview_data)}")
        
        # 检测时间列和数值列
        time_col = detect_time_column(self._preview_data)
        numeric_cols = detect_numeric_columns(self._preview_data)
        
        if time_col:
            info += f"\n检测到时间列: {time_col}"
        info += f"\n数值列 ({len(numeric_cols)}): {', '.join(numeric_cols[:5])}"
        if len(numeric_cols) > 5:
            info += "..."
        
        self._info_label.setText(info)
    
    @Slot()
    def _on_import_clicked(self):
        """导入按钮点击"""
        if not self._current_file:
            return
        
        self._progress_bar.setVisible(True)
        self._progress_bar.setRange(0, 0)  # 不确定进度
        self._import_btn.setEnabled(False)
        
        kwargs = self._get_import_kwargs()
        
        self._data_importer.import_file(
            self._current_file,
            callback=self._on_import_finished,
            error_callback=self._on_import_error,
            **kwargs
        )
    
    @Slot(object)
    def _on_import_finished(self, df: pd.DataFrame):
        """导入完成"""
        self._progress_bar.setVisible(False)
        self._import_btn.setEnabled(True)
        
        self.data_imported.emit(df)
        
        # 显示完整数据的信息
        info = self._data_importer.get_file_info()
        show_error_message(
            self,
            "导入成功",
            f"成功导入 {info.get('row_count', 0)} 行数据"
        )
    
    @Slot(str)
    def _on_import_error(self, error_msg: str):
        """导入错误"""
        self._progress_bar.setVisible(False)
        self._import_btn.setEnabled(True)
        
        show_error_message(
            self,
            "导入失败",
            f"错误信息: {error_msg}"
        )
    
    def get_current_data(self) -> Optional[pd.DataFrame]:
        """获取当前数据"""
        return self._data_importer.get_current_data()
