#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据导入部件 - 支持CSV和Excel格式
"""
import os
import pandas as pd
from typing import Optional, Dict, List, Any
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
                               QLabel, QGroupBox, QFormLayout, QComboBox,
                               QCheckBox, QScrollArea, QFrame, QTableWidget,
                               QTableWidgetItem, QHeaderView, QProgressBar,
                               QMessageBox, QFileDialog, QSpinBox, QRadioButton,
                               QButtonGroup, QLineEdit)
from PySide6.QtCore import Qt, Signal, Slot, QThread, QTimer
from PySide6.QtGui import QColor, QFont

from app.core.data_importer import DataImporter

class DataPreviewWidget(QWidget):
    """数据预览部件"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._data: Optional[pd.DataFrame] = None
        self._setup_ui()
    
    def _setup_ui(self):
        """设置UI界面"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # 预览信息标签
        self.info_label = QLabel("暂无数据预览")
        self.info_label.setAlignment(Qt.AlignCenter)
        self.info_label.setStyleSheet("color: #888; font-size: 12px;")
        layout.addWidget(self.info_label)
        
        # 预览表格
        self.table = QTableWidget()
        self.table.setVisible(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet("""
            QTableWidget {
                alternate-background-color: #f5f5f5;
                gridline-color: #e0e0e0;
            }
        """)
        layout.addWidget(self.table)
    
    def set_data(self, data: pd.DataFrame, max_rows: int = 100):
        """设置预览数据"""
        self._data = data
        
        if data is None or data.empty:
            self.info_label.setVisible(True)
            self.table.setVisible(False)
            self.info_label.setText("暂无数据预览")
            return
        
        # 限制预览行数
        preview_data = data.head(max_rows)
        
        # 更新信息标签
        row_count = len(data)
        col_count = len(data.columns)
        self.info_label.setText(f"共 {row_count:,} 行 × {col_count} 列（预览前 {min(row_count, max_rows)} 行）")
        self.info_label.setVisible(True)
        self.table.setVisible(True)
        
        # 更新表格
        self.table.setRowCount(len(preview_data))
        self.table.setColumnCount(col_count)
        self.table.setHorizontalHeaderLabels(data.columns)
        
        # 设置列宽
        header = self.table.horizontalHeader()
        for i in range(col_count):
            header.setSectionResizeMode(i, QHeaderView.ResizeToContents)
        
        # 填充数据
        for row in range(len(preview_data)):
            for col in range(col_count):
                value = preview_data.iloc[row, col]
                item = QTableWidgetItem(str(value))
                item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                
                # 根据数据类型设置颜色
                if pd.api.types.is_numeric_dtype(data.dtypes[col]):
                    item.setForeground(QColor(Qt.darkBlue))
                elif pd.api.types.is_datetime64_any_dtype(data.dtypes[col]):
                    item.setForeground(QColor(Qt.darkGreen))
                
                self.table.setItem(row, col, item)

class ImportWidget(QWidget):
    """数据导入部件"""
    
    # 信号
    import_started = Signal()
    import_finished = Signal(object)  # 导入完成，返回DataFrame
    import_progress = Signal(int)
    import_error = Signal(str)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._data_importer = DataImporter()
        self._preview_df: Optional[pd.DataFrame] = None
        self._setup_ui()
        self._connect_signals()
    
    def _setup_ui(self):
        """设置UI界面"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(10)
        
        # 1. 文件选择组
        file_group = QGroupBox("文件选择")
        file_layout = QFormLayout(file_group)
        
        # 文件路径输入
        file_path_layout = QHBoxLayout()
        self.file_path_edit = QLineEdit()
        self.file_path_edit.setPlaceholderText("请选择数据文件...")
        self.file_path_edit.setReadOnly(True)
        self.browse_btn = QPushButton("浏览...")
        self.browse_btn.clicked.connect(self._browse_file)
        file_path_layout.addWidget(self.file_path_edit)
        file_path_layout.addWidget(self.browse_btn)
        file_layout.addRow("文件路径:", file_path_layout)
        
        # 文件格式
        self.format_combo = QComboBox()
        self.format_combo.addItems(["自动检测", "CSV", "Excel"])
        file_layout.addRow("文件格式:", self.format_combo)
        
        main_layout.addWidget(file_group)
        
        # 2. 导入选项组
        options_group = QGroupBox("导入选项")
        options_layout = QFormLayout(options_group)
        
        # 工作表选择（Excel专用）
        self.sheet_combo = QComboBox()
        self.sheet_combo.setEnabled(False)
        options_layout.addRow("工作表:", self.sheet_combo)
        
        # 表头行
        header_layout = QHBoxLayout()
        self.header_check = QCheckBox("将第一行作为列名")
        self.header_check.setChecked(True)
        header_layout.addWidget(self.header_check)
        
        self.header_row_spin = QSpinBox()
        self.header_row_spin.setRange(0, 100)
        self.header_row_spin.setValue(0)
        header_layout.addWidget(QLabel("表头行号:"))
        header_layout.addWidget(self.header_row_spin)
        options_layout.addRow(header_layout)
        
        # 跳过行
        self.skip_rows_spin = QSpinBox()
        self.skip_rows_spin.setRange(0, 1000)
        options_layout.addRow("跳过前N行:", self.skip_rows_spin)
        
        # 编码格式
        self.encoding_combo = QComboBox()
        self.encoding_combo.addItems(["UTF-8", "GBK", "GB2312", "ISO-8859-1", "自动检测"])
        self.encoding_combo.setCurrentText("UTF-8")
        options_layout.addRow("编码格式:", self.encoding_combo)
        
        main_layout.addWidget(options_group)
        
        # 3. 操作按钮
        btn_layout = QHBoxLayout()
        self.preview_btn = QPushButton("预览数据")
        self.preview_btn.clicked.connect(self._preview_data)
        self.import_btn = QPushButton("导入数据")
        self.import_btn.clicked.connect(self._import_data)
        self.import_btn.setEnabled(False)
        
        btn_layout.addStretch()
        btn_layout.addWidget(self.preview_btn)
        btn_layout.addWidget(self.import_btn)
        main_layout.addLayout(btn_layout)
        
        # 4. 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        main_layout.addWidget(self.progress_bar)
        
        # 5. 数据预览
        preview_group = QGroupBox("数据预览")
        preview_layout = QVBoxLayout(preview_group)
        self.preview_widget = DataPreviewWidget()
        preview_layout.addWidget(self.preview_widget)
        main_layout.addWidget(preview_group, 1)
    
    def _connect_signals(self):
        """连接信号"""
        self._data_importer.import_started.connect(self._on_import_started)
        self._data_importer.import_finished.connect(self._on_import_finished)
        self._data_importer.import_progress.connect(self._on_import_progress)
        self._data_importer.import_error.connect(self._on_import_error)
    
    @Slot()
    def _browse_file(self):
        """浏览文件"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择数据文件",
            "",
            "所有支持的格式 (*.csv *.xlsx *.xls);;CSV文件 (*.csv);;Excel文件 (*.xlsx *.xls)"
        )
        
        if file_path:
            self.file_path_edit.setText(file_path)
            self._on_file_selected(file_path)
    
    def _on_file_selected(self, file_path: str):
        """文件选择后处理"""
        # 检测文件格式
        ext = os.path.splitext(file_path)[1].lower()
        if ext == '.csv':
            self.format_combo.setCurrentText("CSV")
            self.sheet_combo.setEnabled(False)
        elif ext in ('.xlsx', '.xls'):
            self.format_combo.setCurrentText("Excel")
            self.sheet_combo.setEnabled(True)
            # 获取工作表列表
            try:
                sheets = self._data_importer.get_sheet_names(file_path)
                self.sheet_combo.clear()
                self.sheet_combo.addItems(sheets)
            except Exception as e:
                QMessageBox.warning(self, "警告", f"无法读取工作表列表: {e}")
        else:
            self.format_combo.setCurrentText("自动检测")
            self.sheet_combo.setEnabled(False)
    
    @Slot()
    def _preview_data(self):
        """预览数据"""
        file_path = self.file_path_edit.text()
        if not file_path or not os.path.exists(file_path):
            QMessageBox.warning(self, "警告", "请先选择有效的数据文件")
            return
        
        # 准备导入参数
        params = self._get_import_params()
        params['rows'] = 100  # 只预览前100行
        
        try:
            # 同步预览
            self._preview_df = self._data_importer.preview(file_path, **params)
            self.preview_widget.set_data(self._preview_df)
            self.import_btn.setEnabled(True)
        except Exception as e:
            QMessageBox.critical(self, "错误", f"数据预览失败：\n{str(e)}")
    
    @Slot()
    def _import_data(self):
        """导入数据"""
        file_path = self.file_path_edit.text()
        if not file_path or not os.path.exists(file_path):
            QMessageBox.warning(self, "警告", "请先选择有效的数据文件")
            return
        
        # 准备导入参数
        params = self._get_import_params()
        
        # 开始异步导入
        self._data_importer.import_async(file_path, **params)
    
    def _get_import_params(self) -> Dict[str, Any]:
        """获取导入参数"""
        params = {}
        
        # 文件格式
        fmt = self.format_combo.currentText()
        if fmt != "自动检测":
            params['file_type'] = fmt.lower()
        
        # 工作表
        if self.sheet_combo.isEnabled() and self.sheet_combo.currentText():
            params['sheet_name'] = self.sheet_combo.currentText()
        
        # 表头
        if self.header_check.isChecked():
            params['header'] = self.header_row_spin.value()
        else:
            params['header'] = None
        
        # 跳过行
        if self.skip_rows_spin.value() > 0:
            params['skiprows'] = self.skip_rows_spin.value()
        
        # 编码
        encoding = self.encoding_combo.currentText()
        if encoding != "自动检测":
            params['encoding'] = encoding
        
        return params
    
    @Slot()
    def _on_import_started(self):
        """导入开始处理"""
        self.import_started.emit()
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.preview_btn.setEnabled(False)
        self.import_btn.setEnabled(False)
        self.browse_btn.setEnabled(False)
    
    @Slot(object)
    def _on_import_finished(self, data):
        """导入完成处理"""
        self._preview_df = data
        self.preview_widget.set_data(data)
        self.import_finished.emit(data)
        
        self.progress_bar.setValue(100)
        self.preview_btn.setEnabled(True)
        self.import_btn.setEnabled(True)
        self.browse_btn.setEnabled(True)
        
        QTimer.singleShot(2000, lambda: self.progress_bar.setVisible(False))
    
    @Slot(int)
    def _on_import_progress(self, progress):
        """导入进度更新"""
        self.progress_bar.setValue(progress)
        self.import_progress.emit(progress)
    
    @Slot(str)
    def _on_import_error(self, error):
        """导入错误处理"""
        self.import_error.emit(error)
        
        self.progress_bar.setVisible(False)
        self.preview_btn.setEnabled(True)
        self.import_btn.setEnabled(True)
        self.browse_btn.setEnabled(True)
        
        QMessageBox.critical(self, "导入错误", f"数据导入失败：\n{error}")
    
    def start_import(self):
        """开始导入流程"""
        self._browse_file()
