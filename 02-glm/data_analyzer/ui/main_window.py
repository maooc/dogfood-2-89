from typing import Optional, List, Dict, Any
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QFileDialog,
    QGroupBox, QComboBox, QSpinBox, QCheckBox, QLineEdit,
    QMessageBox, QProgressBar, QSplitter, QFrame, QTabWidget,
    QListWidget, QListWidgetItem, QDoubleSpinBox, QTextEdit,
    QScrollArea, QToolBar, QStatusBar, QMenu
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QIcon
import pandas as pd
import numpy as np
import pyqtgraph as pg
import os

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.data_manager import DataManager
from core.async_worker import WorkerPool
from core.models import DataSet, DataColumn
from importers.base import ImporterRegistry
from processors.field_mapper import FieldMapper, FieldMapping
from processors.cleaner import DataCleaner, CleaningStep
from charts.plot_widget import ChartPanel
from analysis.statistics import IntervalAnalyzer, StatisticsCalculator
from reports.exporter import ReportExporter
import config


class ImportPanel(QWidget):
    data_imported = Signal(object)
    
    def __init__(self, data_manager: DataManager, parent=None):
        super().__init__(parent)
        self._data_manager = data_manager
        self._worker_pool = WorkerPool.instance()
        self._current_file_info = None
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        file_group = QGroupBox("文件选择")
        file_layout = QHBoxLayout(file_group)
        
        self._file_path_edit = QLineEdit()
        self._file_path_edit.setPlaceholderText("选择要导入的文件...")
        self._file_path_edit.setReadOnly(True)
        file_layout.addWidget(self._file_path_edit)
        
        self._browse_btn = QPushButton("浏览...")
        self._browse_btn.clicked.connect(self._browse_file)
        file_layout.addWidget(self._browse_btn)
        
        layout.addWidget(file_group)
        
        options_group = QGroupBox("导入选项")
        options_layout = QVBoxLayout(options_group)
        
        encoding_layout = QHBoxLayout()
        encoding_layout.addWidget(QLabel("编码:"))
        self._encoding_combo = QComboBox()
        self._encoding_combo.addItems(["自动检测"] + config.SUPPORTED_CSV_ENCODINGS)
        encoding_layout.addWidget(self._encoding_combo)
        encoding_layout.addStretch()
        options_layout.addLayout(encoding_layout)
        
        sheet_layout = QHBoxLayout()
        sheet_layout.addWidget(QLabel("工作表:"))
        self._sheet_combo = QComboBox()
        self._sheet_combo.setEnabled(False)
        sheet_layout.addWidget(self._sheet_combo)
        sheet_layout.addStretch()
        options_layout.addLayout(sheet_layout)
        
        header_layout = QHBoxLayout()
        header_layout.addWidget(QLabel("标题行:"))
        self._header_spin = QSpinBox()
        self._header_spin.setRange(0, 100)
        self._header_spin.setValue(0)
        header_layout.addWidget(self._header_spin)
        header_layout.addWidget(QLabel("跳过行:"))
        self._skip_spin = QSpinBox()
        self._skip_spin.setRange(0, 1000)
        header_layout.addWidget(self._skip_spin)
        header_layout.addStretch()
        options_layout.addLayout(header_layout)
        
        layout.addWidget(options_group)
        
        preview_group = QGroupBox("数据预览")
        preview_layout = QVBoxLayout(preview_group)
        
        self._preview_table = QTableWidget()
        self._preview_table.setAlternatingRowColors(True)
        self._preview_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        preview_layout.addWidget(self._preview_table)
        
        self._info_label = QLabel("文件信息: 未选择文件")
        preview_layout.addWidget(self._info_label)
        
        layout.addWidget(preview_group)
        
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        self._preview_btn = QPushButton("预览")
        self._preview_btn.clicked.connect(self._preview_data)
        btn_layout.addWidget(self._preview_btn)
        
        self._import_btn = QPushButton("导入")
        self._import_btn.clicked.connect(self._import_data)
        self._import_btn.setEnabled(False)
        btn_layout.addWidget(self._import_btn)
        
        layout.addLayout(btn_layout)
        
        self._progress_bar = QProgressBar()
        self._progress_bar.setVisible(False)
        layout.addWidget(self._progress_bar)
    
    def _browse_file(self):
        extensions = ImporterRegistry.get_supported_extensions()
        filter_str = "数据文件 (*" + " *".join(extensions) + ");;所有文件 (*.*)"
        
        file_path, _ = QFileDialog.getOpenFileName(self, "选择数据文件", "", filter_str)
        
        if file_path:
            self._file_path_edit.setText(file_path)
            self._load_file_info(file_path)
    
    def _load_file_info(self, file_path: str):
        importer = ImporterRegistry.get_importer(file_path)
        if importer is None:
            QMessageBox.warning(self, "错误", f"不支持的文件格式: {os.path.splitext(file_path)[1]}")
            return
        
        self._current_file_info = importer.get_file_info(file_path)
        
        info_text = f"文件: {self._current_file_info['name']}\n"
        info_text += f"大小: {self._current_file_info['size'] / 1024:.1f} KB\n"
        
        if "row_count" in self._current_file_info:
            info_text += f"行数: {self._current_file_info['row_count']}\n"
        if "column_count" in self._current_file_info:
            info_text += f"列数: {self._current_file_info['column_count']}\n"
        if "sheet_names" in self._current_file_info:
            self._sheet_combo.clear()
            self._sheet_combo.addItems(self._current_file_info["sheet_names"])
            self._sheet_combo.setEnabled(True)
        
        self._info_label.setText(info_text)
        self._import_btn.setEnabled(True)
    
    def _preview_data(self):
        file_path = self._file_path_edit.text()
        if not file_path:
            return
        
        importer = ImporterRegistry.get_importer(file_path)
        if importer is None:
            return
        
        self._progress_bar.setVisible(True)
        self._progress_bar.setValue(0)
        
        def on_finished(df):
            self._display_preview(df)
            self._progress_bar.setVisible(False)
        
        def on_error(error):
            QMessageBox.critical(self, "错误", f"预览失败:\n{error}")
            self._progress_bar.setVisible(False)
        
        def on_progress(percent, message):
            self._progress_bar.setValue(percent)
        
        options = self._get_import_options()
        
        self._worker_pool.submit(
            importer.get_preview,
            file_path,
            rows=100,
            **options,
            on_finished=on_finished,
            on_error=on_error,
            on_progress=on_progress
        )
    
    def _import_data(self):
        file_path = self._file_path_edit.text()
        if not file_path:
            return
        
        importer = ImporterRegistry.get_importer(file_path)
        if importer is None:
            return
        
        self._progress_bar.setVisible(True)
        self._progress_bar.setValue(0)
        self._import_btn.setEnabled(False)
        
        def on_finished(df):
            dataset = DataSet(
                id="",
                name=os.path.basename(file_path),
                source_path=file_path,
                data=df
            )
            self._data_manager.add_dataset(dataset)
            self.data_imported.emit(dataset)
            self._progress_bar.setVisible(False)
            self._import_btn.setEnabled(True)
            QMessageBox.information(self, "成功", f"成功导入 {len(df)} 行数据")
        
        def on_error(error):
            QMessageBox.critical(self, "错误", f"导入失败:\n{error}")
            self._progress_bar.setVisible(False)
            self._import_btn.setEnabled(True)
        
        def on_progress(percent, message):
            self._progress_bar.setValue(percent)
        
        options = self._get_import_options()
        
        self._worker_pool.submit(
            importer.import_data,
            file_path,
            **options,
            on_finished=on_finished,
            on_error=on_error,
            on_progress=on_progress
        )
    
    def _get_import_options(self) -> Dict[str, Any]:
        options = {}
        
        encoding = self._encoding_combo.currentText()
        if encoding != "自动检测":
            options["encoding"] = encoding
        
        if self._sheet_combo.isEnabled():
            options["sheet_name"] = self._sheet_combo.currentText()
        
        options["header"] = self._header_spin.value()
        options["skip_rows"] = self._skip_spin.value()
        
        return options
    
    def _display_preview(self, df: pd.DataFrame):
        self._preview_table.clear()
        self._preview_table.setRowCount(min(len(df), 100))
        self._preview_table.setColumnCount(len(df.columns))
        self._preview_table.setHorizontalHeaderLabels(df.columns.astype(str).tolist())
        
        for i, col in enumerate(df.columns):
            for j in range(min(len(df), 100)):
                value = df.iloc[j, i]
                item = QTableWidgetItem(str(value) if pd.notna(value) else "")
                self._preview_table.setItem(j, i, item)
        
        self._preview_table.resizeColumnsToContents()


class MappingPanel(QWidget):
    mapping_applied = Signal(object)
    
    def __init__(self, data_manager: DataManager, parent=None):
        super().__init__(parent)
        self._data_manager = data_manager
        self._field_mapper = FieldMapper()
        self._current_mappings: List[FieldMapping] = []
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        auto_group = QGroupBox("自动检测")
        auto_layout = QHBoxLayout(auto_group)
        
        self._auto_detect_btn = QPushButton("自动检测字段类型")
        self._auto_detect_btn.clicked.connect(self._auto_detect)
        auto_layout.addWidget(self._auto_detect_btn)
        
        self._auto_time_cb = QCheckBox("自动检测时间列")
        self._auto_time_cb.setChecked(True)
        auto_layout.addWidget(self._auto_time_cb)
        
        auto_layout.addStretch()
        layout.addWidget(auto_group)
        
        mapping_group = QGroupBox("字段映射")
        mapping_layout = QVBoxLayout(mapping_group)
        
        self._mapping_table = QTableWidget()
        self._mapping_table.setColumnCount(6)
        self._mapping_table.setHorizontalHeaderLabels([
            "原始名称", "映射名称", "数据类型", "单位", "时间列", "跳过"
        ])
        self._mapping_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self._mapping_table.setAlternatingRowColors(True)
        mapping_layout.addWidget(self._mapping_table)
        
        layout.addWidget(mapping_group)
        
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        self._apply_btn = QPushButton("应用映射")
        self._apply_btn.clicked.connect(self._apply_mapping)
        btn_layout.addWidget(self._apply_btn)
        
        self._reset_btn = QPushButton("重置")
        self._reset_btn.clicked.connect(self._reset_mapping)
        btn_layout.addWidget(self._reset_btn)
        
        layout.addLayout(btn_layout)
    
    def load_dataset(self, dataset: DataSet):
        if dataset is None:
            return
        
        self._current_dataset = dataset
        self._mapping_table.setRowCount(len(dataset.columns))
        
        for i, col in enumerate(dataset.columns):
            self._mapping_table.setItem(i, 0, QTableWidgetItem(col.name))
            self._mapping_table.setItem(i, 1, QTableWidgetItem(col.mapped_name or col.name))
            
            type_combo = QComboBox()
            type_combo.addItems(["auto", "string", "integer", "float", "datetime", "boolean"])
            type_combo.setCurrentText(col.dtype if col.dtype in ["string", "integer", "float", "datetime", "boolean"] else "auto")
            self._mapping_table.setCellWidget(i, 2, type_combo)
            
            self._mapping_table.setItem(i, 3, QTableWidgetItem(col.unit))
            
            time_cb = QCheckBox()
            time_cb.setChecked(col.is_time_column)
            self._mapping_table.setCellWidget(i, 4, time_cb)
            
            skip_cb = QCheckBox()
            skip_cb.setChecked(False)
            self._mapping_table.setCellWidget(i, 5, skip_cb)
    
    def _auto_detect(self):
        dataset = self._data_manager.get_current_dataset()
        if dataset is None:
            return
        
        mappings = self._field_mapper.auto_detect_mappings(dataset.data)
        
        for i, mapping in enumerate(mappings):
            if i < self._mapping_table.rowCount():
                time_widget = self._mapping_table.cellWidget(i, 4)
                if time_widget:
                    time_widget.setChecked(mapping.is_time)
    
    def _apply_mapping(self):
        dataset = self._data_manager.get_current_dataset()
        if dataset is None:
            return
        
        mappings = []
        new_columns = []
        
        for i in range(self._mapping_table.rowCount()):
            original = self._mapping_table.item(i, 0).text()
            mapped = self._mapping_table.item(i, 1).text()
            dtype = self._mapping_table.cellWidget(i, 2).currentText()
            unit = self._mapping_table.item(i, 3).text() if self._mapping_table.item(i, 3) else ""
            is_time = self._mapping_table.cellWidget(i, 4).isChecked()
            skip = self._mapping_table.cellWidget(i, 5).isChecked()
            
            mapping = FieldMapping(
                original_name=original,
                mapped_name=mapped,
                data_type=dtype,
                unit=unit,
                is_time=is_time,
                skip=skip
            )
            mappings.append(mapping)
            
            if not skip:
                new_col = DataColumn(
                    name=mapped if mapped else original,
                    dtype=dtype if dtype != "auto" else str(dataset.data[original].dtype),
                    original_name=original,
                    mapped_name=mapped if mapped else original,
                    unit=unit,
                    is_time_column=is_time
                )
                new_columns.append(new_col)
        
        self._field_mapper.set_mappings(mappings)
        
        mapped_df = self._field_mapper.apply_mappings(dataset.data)
        
        self._data_manager.update_dataset(dataset.id, data=mapped_df, columns=new_columns)
        self.mapping_applied.emit(dataset)
        
        QMessageBox.information(self, "成功", "字段映射已应用")
    
    def _reset_mapping(self):
        dataset = self._data_manager.get_current_dataset()
        if dataset:
            self.load_dataset(dataset)


class CleaningPanel(QWidget):
    cleaning_applied = Signal(object)
    
    def __init__(self, data_manager: DataManager, parent=None):
        super().__init__(parent)
        self._data_manager = data_manager
        self._cleaner = DataCleaner()
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_widget = QWidget()
        scroll_layout = QVBoxLayout(scroll_widget)
        
        missing_group = QGroupBox("缺失值处理")
        missing_layout = QVBoxLayout(missing_group)
        
        method_layout = QHBoxLayout()
        method_layout.addWidget(QLabel("处理方法:"))
        self._missing_method_combo = QComboBox()
        self._missing_method_combo.addItems(config.MISSING_VALUE_METHODS + ["指定值填充"])
        method_layout.addWidget(self._missing_method_combo)
        method_layout.addStretch()
        missing_layout.addLayout(method_layout)
        
        fill_layout = QHBoxLayout()
        fill_layout.addWidget(QLabel("填充值:"))
        self._fill_value_edit = QLineEdit()
        self._fill_value_edit.setPlaceholderText("用于指定值填充")
        fill_layout.addWidget(self._fill_value_edit)
        fill_layout.addStretch()
        missing_layout.addLayout(fill_layout)
        
        self._missing_enabled = QCheckBox("启用缺失值处理")
        missing_layout.addWidget(self._missing_enabled)
        
        scroll_layout.addWidget(missing_group)
        
        outlier_group = QGroupBox("异常值过滤")
        outlier_layout = QVBoxLayout(outlier_group)
        
        method_layout = QHBoxLayout()
        method_layout.addWidget(QLabel("检测方法:"))
        self._outlier_method_combo = QComboBox()
        self._outlier_method_combo.addItems(config.OUTLIER_METHODS)
        method_layout.addWidget(self._outlier_method_combo)
        method_layout.addStretch()
        outlier_layout.addLayout(method_layout)
        
        threshold_layout = QHBoxLayout()
        threshold_layout.addWidget(QLabel("阈值:"))
        self._outlier_threshold_spin = QDoubleSpinBox()
        self._outlier_threshold_spin.setRange(0.1, 10.0)
        self._outlier_threshold_spin.setValue(1.5)
        self._outlier_threshold_spin.setSingleStep(0.1)
        threshold_layout.addWidget(self._outlier_threshold_spin)
        
        threshold_layout.addWidget(QLabel("处理方式:"))
        self._outlier_action_combo = QComboBox()
        self._outlier_action_combo.addItems(["标记", "删除", "替换为边界值"])
        threshold_layout.addWidget(self._outlier_action_combo)
        threshold_layout.addStretch()
        outlier_layout.addLayout(threshold_layout)
        
        self._outlier_enabled = QCheckBox("启用异常值过滤")
        outlier_layout.addWidget(self._outlier_enabled)
        
        scroll_layout.addWidget(outlier_group)
        
        smooth_group = QGroupBox("数据平滑")
        smooth_layout = QVBoxLayout(smooth_group)
        
        method_layout = QHBoxLayout()
        method_layout.addWidget(QLabel("平滑方法:"))
        self._smooth_method_combo = QComboBox()
        self._smooth_method_combo.addItems(config.SMOOTHING_METHODS)
        method_layout.addWidget(self._smooth_method_combo)
        method_layout.addStretch()
        smooth_layout.addLayout(method_layout)
        
        window_layout = QHBoxLayout()
        window_layout.addWidget(QLabel("窗口大小:"))
        self._window_size_spin = QSpinBox()
        self._window_size_spin.setRange(2, 100)
        self._window_size_spin.setValue(5)
        window_layout.addWidget(self._window_size_spin)
        
        window_layout.addWidget(QLabel("Alpha:"))
        self._alpha_spin = QDoubleSpinBox()
        self._alpha_spin.setRange(0.01, 1.0)
        self._alpha_spin.setValue(0.3)
        self._alpha_spin.setSingleStep(0.05)
        window_layout.addWidget(self._alpha_spin)
        window_layout.addStretch()
        smooth_layout.addLayout(window_layout)
        
        self._smooth_enabled = QCheckBox("启用数据平滑")
        smooth_layout.addWidget(self._smooth_enabled)
        
        scroll_layout.addWidget(smooth_group)
        
        unit_group = QGroupBox("单位换算")
        unit_layout = QVBoxLayout(unit_group)
        
        self._unit_conversions = QTextEdit()
        self._unit_conversions.setPlaceholderText(
            "格式: 列名,原单位,目标单位\n"
            "例如:\n"
            "温度,C,F\n"
            "长度,m,cm"
        )
        self._unit_conversions.setMaximumHeight(80)
        unit_layout.addWidget(self._unit_conversions)
        
        self._unit_enabled = QCheckBox("启用单位换算")
        unit_layout.addWidget(self._unit_enabled)
        
        scroll_layout.addWidget(unit_group)
        
        time_group = QGroupBox("时间对齐")
        time_layout = QVBoxLayout(time_group)
        
        freq_layout = QHBoxLayout()
        freq_layout.addWidget(QLabel("采样频率:"))
        self._freq_combo = QComboBox()
        self._freq_combo.addItems(["1S", "5S", "10S", "1min", "5min", "1h"])
        freq_layout.addWidget(self._freq_combo)
        
        freq_layout.addWidget(QLabel("聚合方式:"))
        self._agg_combo = QComboBox()
        self._agg_combo.addItems(["mean", "sum", "first", "last", "max", "min"])
        freq_layout.addWidget(self._agg_combo)
        freq_layout.addStretch()
        time_layout.addLayout(freq_layout)
        
        self._time_enabled = QCheckBox("启用时间对齐")
        time_layout.addWidget(self._time_enabled)
        
        scroll_layout.addWidget(time_group)
        
        scroll_layout.addStretch()
        scroll.setWidget(scroll_widget)
        layout.addWidget(scroll)
        
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        self._apply_btn = QPushButton("应用清洗")
        self._apply_btn.clicked.connect(self._apply_cleaning)
        btn_layout.addWidget(self._apply_btn)
        
        self._reset_btn = QPushButton("重置")
        self._reset_btn.clicked.connect(self._reset_cleaning)
        btn_layout.addWidget(self._reset_btn)
        
        layout.addLayout(btn_layout)
        
        self._progress_bar = QProgressBar()
        self._progress_bar.setVisible(False)
        layout.addWidget(self._progress_bar)
    
    def _apply_cleaning(self):
        dataset = self._data_manager.get_current_dataset()
        if dataset is None:
            QMessageBox.warning(self, "警告", "请先导入数据")
            return
        
        steps = []
        
        if self._missing_enabled.isChecked():
            steps.append(CleaningStep(
                step_type="missing_value",
                parameters={
                    "method": self._missing_method_combo.currentText(),
                    "fill_value": self._fill_value_edit.text() or None
                }
            ))
        
        if self._outlier_enabled.isChecked():
            steps.append(CleaningStep(
                step_type="outlier",
                parameters={
                    "method": self._outlier_method_combo.currentText(),
                    "threshold": self._outlier_threshold_spin.value(),
                    "action": self._outlier_action_combo.currentText()
                }
            ))
        
        if self._smooth_enabled.isChecked():
            steps.append(CleaningStep(
                step_type="smoothing",
                parameters={
                    "method": self._smooth_method_combo.currentText(),
                    "window_size": self._window_size_spin.value(),
                    "alpha": self._alpha_spin.value()
                }
            ))
        
        if self._unit_enabled.isChecked():
            conversions = []
            for line in self._unit_conversions.toPlainText().strip().split("\n"):
                parts = [p.strip() for p in line.split(",")]
                if len(parts) >= 3:
                    conversions.append({
                        "column": parts[0],
                        "from_unit": parts[1],
                        "to_unit": parts[2]
                    })
            
            if conversions:
                steps.append(CleaningStep(
                    step_type="unit_conversion",
                    parameters={"conversions": conversions}
                ))
        
        if self._time_enabled.isChecked():
            time_col = None
            for col in dataset.columns:
                if col.is_time_column:
                    time_col = col.name
                    break
            
            steps.append(CleaningStep(
                step_type="time_alignment",
                parameters={
                    "method": "重采样",
                    "freq": self._freq_combo.currentText(),
                    "agg_method": self._agg_combo.currentText()
                }
            ))
        
        if not steps:
            QMessageBox.warning(self, "警告", "请至少启用一项清洗操作")
            return
        
        self._progress_bar.setVisible(True)
        self._apply_btn.setEnabled(False)
        
        def on_finished(result):
            cleaned_df, cleaning_result = result
            self._data_manager.update_dataset(dataset.id, data=cleaned_df)
            
            msg = f"清洗完成\n原始行数: {cleaning_result.original_rows}\n"
            msg += f"清洗后行数: {cleaning_result.cleaned_rows}\n"
            msg += f"移除行数: {cleaning_result.removed_rows}"
            
            if cleaning_result.warnings:
                msg += f"\n警告:\n" + "\n".join(cleaning_result.warnings)
            
            self._progress_bar.setVisible(False)
            self._apply_btn.setEnabled(True)
            
            QMessageBox.information(self, "清洗结果", msg)
            self.cleaning_applied.emit(cleaned_df)
        
        def on_error(error):
            QMessageBox.critical(self, "错误", f"清洗失败:\n{error}")
            self._progress_bar.setVisible(False)
            self._apply_btn.setEnabled(True)
        
        def on_progress(percent, message):
            self._progress_bar.setValue(percent)
        
        self._cleaner.set_steps(steps)
        self._cleaner.set_progress_callback(on_progress)
        
        WorkerPool.instance().submit(
            self._cleaner.clean,
            dataset.data,
            on_finished=on_finished,
            on_error=on_error,
            on_progress=on_progress
        )
    
    def _reset_cleaning(self):
        self._missing_enabled.setChecked(False)
        self._outlier_enabled.setChecked(False)
        self._smooth_enabled.setChecked(False)
        self._unit_enabled.setChecked(False)
        self._time_enabled.setChecked(False)
        self._unit_conversions.clear()


class StatsPanel(QWidget):
    def __init__(self, data_manager: DataManager, parent=None):
        super().__init__(parent)
        self._data_manager = data_manager
        self._analyzer = IntervalAnalyzer()
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        range_group = QGroupBox("区间选择")
        range_layout = QHBoxLayout(range_group)
        
        range_layout.addWidget(QLabel("起始行:"))
        self._start_spin = QSpinBox()
        self._start_spin.setRange(0, 10000000)
        range_layout.addWidget(self._start_spin)
        
        range_layout.addWidget(QLabel("结束行:"))
        self._end_spin = QSpinBox()
        self._end_spin.setRange(0, 10000000)
        self._end_spin.setValue(100)
        range_layout.addWidget(self._end_spin)
        
        self._analyze_btn = QPushButton("分析区间")
        self._analyze_btn.clicked.connect(self._analyze_interval)
        range_layout.addWidget(self._analyze_btn)
        
        layout.addWidget(range_group)
        
        columns_group = QGroupBox("选择列")
        columns_layout = QVBoxLayout(columns_group)
        
        self._columns_list = QListWidget()
        self._columns_list.setSelectionMode(QListWidget.MultiSelection)
        columns_layout.addWidget(self._columns_list)
        
        layout.addWidget(columns_group)
        
        results_group = QGroupBox("统计结果")
        results_layout = QVBoxLayout(results_group)
        
        self._results_table = QTableWidget()
        self._results_table.setAlternatingRowColors(True)
        results_layout.addWidget(self._results_table)
        
        layout.addWidget(results_group)
        
        btn_layout = QHBoxLayout()
        
        self._export_btn = QPushButton("导出结果")
        self._export_btn.clicked.connect(self._export_results)
        btn_layout.addWidget(self._export_btn)
        
        btn_layout.addStretch()
        layout.addLayout(btn_layout)
        
        self._current_stats = []
    
    def load_dataset(self, dataset: DataSet):
        self._columns_list.clear()
        
        if dataset is None:
            return
        
        numeric_cols = dataset.data.select_dtypes(include=["number"]).columns
        for col in numeric_cols:
            item = QListWidgetItem(col)
            item.setSelected(True)
            self._columns_list.addItem(item)
        
        self._end_spin.setValue(len(dataset.data) - 1)
    
    def _analyze_interval(self):
        dataset = self._data_manager.get_current_dataset()
        if dataset is None:
            return
        
        selected_cols = [item.text() for item in self._columns_list.selectedItems()]
        if not selected_cols:
            QMessageBox.warning(self, "警告", "请选择要分析的列")
            return
        
        start = self._start_spin.value()
        end = self._end_spin.value()
        
        if start >= end:
            QMessageBox.warning(self, "警告", "起始行必须小于结束行")
            return
        
        stats_list = self._analyzer.analyze_multiple_intervals(
            dataset.data,
            selected_cols,
            [(start, end)]
        )
        
        self._current_stats = stats_list
        self._display_results(stats_list)
    
    def _display_results(self, stats_list):
        if not stats_list:
            return
        
        headers = ["列名", "数量", "均值", "标准差", "最小值", "最大值", 
                   "中位数", "范围", "斜率", "R²"]
        
        self._results_table.clear()
        self._results_table.setRowCount(len(stats_list))
        self._results_table.setColumnCount(len(headers))
        self._results_table.setHorizontalHeaderLabels(headers)
        
        for i, stats in enumerate(stats_list):
            self._results_table.setItem(i, 0, QTableWidgetItem(stats.column))
            self._results_table.setItem(i, 1, QTableWidgetItem(str(stats.count)))
            self._results_table.setItem(i, 2, QTableWidgetItem(f"{stats.mean:.4g}"))
            self._results_table.setItem(i, 3, QTableWidgetItem(f"{stats.std:.4g}"))
            self._results_table.setItem(i, 4, QTableWidgetItem(f"{stats.min:.4g}"))
            self._results_table.setItem(i, 5, QTableWidgetItem(f"{stats.max:.4g}"))
            self._results_table.setItem(i, 6, QTableWidgetItem(f"{stats.median:.4g}"))
            self._results_table.setItem(i, 7, QTableWidgetItem(f"{stats.range:.4g}"))
            self._results_table.setItem(i, 8, QTableWidgetItem(f"{stats.slope:.4g}"))
            self._results_table.setItem(i, 9, QTableWidgetItem(f"{stats.r_squared:.4g}"))
        
        self._results_table.resizeColumnsToContents()
    
    def _export_results(self):
        if not self._current_stats:
            QMessageBox.warning(self, "警告", "没有可导出的结果")
            return
        
        file_path, _ = QFileDialog.getSaveFileName(
            self, "导出统计结果", "", 
            "Excel文件 (*.xlsx);;CSV文件 (*.csv)"
        )
        
        if not file_path:
            return
        
        import pandas as pd
        data = []
        for stats in self._current_stats:
            data.append(stats.to_dict())
        
        df = pd.DataFrame(data)
        
        if file_path.endswith(".csv"):
            df.to_csv(file_path, index=False, encoding="utf-8-sig")
        else:
            df.to_excel(file_path, index=False)
        
        QMessageBox.information(self, "成功", f"结果已导出到:\n{file_path}")


class ExportPanel(QWidget):
    def __init__(self, data_manager: DataManager, parent=None):
        super().__init__(parent)
        self._data_manager = data_manager
        self._exporter = ReportExporter()
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        format_group = QGroupBox("导出格式")
        format_layout = QVBoxLayout(format_group)
        
        self._format_combo = QComboBox()
        self._format_combo.addItems(["HTML报告", "Excel文件", "CSV文件", "JSON文件"])
        format_layout.addWidget(self._format_combo)
        
        layout.addWidget(format_group)
        
        options_group = QGroupBox("导出选项")
        options_layout = QVBoxLayout(options_group)
        
        self._include_data_cb = QCheckBox("包含数据预览")
        self._include_data_cb.setChecked(True)
        options_layout.addWidget(self._include_data_cb)
        
        self._include_stats_cb = QCheckBox("包含统计信息")
        self._include_stats_cb.setChecked(True)
        options_layout.addWidget(self._include_stats_cb)
        
        title_layout = QHBoxLayout()
        title_layout.addWidget(QLabel("报告标题:"))
        self._title_edit = QLineEdit("数据分析报告")
        title_layout.addWidget(self._title_edit)
        options_layout.addLayout(title_layout)
        
        summary_layout = QHBoxLayout()
        summary_layout.addWidget(QLabel("摘要:"))
        self._summary_edit = QTextEdit()
        self._summary_edit.setMaximumHeight(60)
        self._summary_edit.setPlaceholderText("输入报告摘要...")
        summary_layout.addWidget(self._summary_edit)
        options_layout.addLayout(summary_layout)
        
        layout.addWidget(options_group)
        
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        self._export_btn = QPushButton("导出")
        self._export_btn.clicked.connect(self._export_report)
        btn_layout.addWidget(self._export_btn)
        
        layout.addLayout(btn_layout)
        
        self._progress_bar = QProgressBar()
        self._progress_bar.setVisible(False)
        layout.addWidget(self._progress_bar)
    
    def _export_report(self):
        dataset = self._data_manager.get_current_dataset()
        if dataset is None:
            QMessageBox.warning(self, "警告", "请先导入数据")
            return
        
        format_type = self._format_combo.currentText()
        
        if format_type == "HTML报告":
            filter_str = "HTML文件 (*.html)"
            ext = ".html"
        elif format_type == "Excel文件":
            filter_str = "Excel文件 (*.xlsx)"
            ext = ".xlsx"
        elif format_type == "CSV文件":
            filter_str = "CSV文件 (*.csv)"
            ext = ".csv"
        else:
            filter_str = "JSON文件 (*.json)"
            ext = ".json"
        
        file_path, _ = QFileDialog.getSaveFileName(
            self, "导出报告", f"report{ext}", filter_str
        )
        
        if not file_path:
            return
        
        self._progress_bar.setVisible(True)
        self._export_btn.setEnabled(False)
        
        def do_export():
            stats = None
            if self._include_stats_cb.isChecked():
                stats = dataset.get_stats()
            
            if format_type == "HTML报告":
                self._exporter.export_to_html(
                    file_path,
                    data=dataset.data if self._include_data_cb.isChecked() else None,
                    stats=stats,
                    title=self._title_edit.text(),
                    summary=self._summary_edit.toPlainText(),
                    include_data=self._include_data_cb.isChecked()
                )
            elif format_type == "Excel文件":
                self._exporter.export_to_excel(
                    file_path,
                    data=dataset.data if self._include_data_cb.isChecked() else None,
                    stats=stats
                )
            elif format_type == "CSV文件":
                self._exporter.export_to_csv(file_path, dataset.data)
            else:
                self._exporter.export_to_json(
                    file_path,
                    data=dataset.data if self._include_data_cb.isChecked() else None,
                    stats=stats
                )
            return file_path
        
        def on_finished(path):
            self._progress_bar.setVisible(False)
            self._export_btn.setEnabled(True)
            QMessageBox.information(self, "成功", f"报告已导出到:\n{path}")
        
        def on_error(error):
            self._progress_bar.setVisible(False)
            self._export_btn.setEnabled(True)
            QMessageBox.critical(self, "错误", f"导出失败:\n{error}")
        
        def on_progress(percent, message):
            self._progress_bar.setValue(percent)
        
        WorkerPool.instance().submit(
            do_export,
            on_finished=on_finished,
            on_error=on_error,
            on_progress=on_progress
        )


class DataPanel(QWidget):
    def __init__(self, data_manager: DataManager, parent=None):
        super().__init__(parent)
        self._data_manager = data_manager
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        self._data_table = QTableWidget()
        self._data_table.setAlternatingRowColors(True)
        self._data_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        layout.addWidget(self._data_table)
        
        info_layout = QHBoxLayout()
        self._info_label = QLabel("数据: 未加载")
        info_layout.addWidget(self._info_label)
        info_layout.addStretch()
        layout.addLayout(info_layout)
    
    def load_dataset(self, dataset: DataSet):
        if dataset is None:
            self._data_table.clear()
            self._info_label.setText("数据: 未加载")
            return
        
        df = dataset.data
        max_rows = min(len(df), config.MAX_DISPLAY_ROWS)
        
        self._data_table.clear()
        self._data_table.setRowCount(max_rows)
        self._data_table.setColumnCount(len(df.columns))
        self._data_table.setHorizontalHeaderLabels(df.columns.astype(str).tolist())
        
        for i, col in enumerate(df.columns):
            for j in range(max_rows):
                value = df.iloc[j, i]
                item = QTableWidgetItem(str(value) if pd.notna(value) else "")
                self._data_table.setItem(j, i, item)
        
        self._data_table.resizeColumnsToContents()
        self._info_label.setText(f"数据: {len(df)} 行 x {len(df.columns)} 列 (显示前 {max_rows} 行)")


class ThumbnailPanel(QWidget):
    def __init__(self, data_manager: DataManager, parent=None):
        super().__init__(parent)
        self._data_manager = data_manager
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        header_layout = QHBoxLayout()
        header_layout.addWidget(QLabel("数据缩略预览"))
        header_layout.addStretch()
        
        self._refresh_btn = QPushButton("刷新")
        self._refresh_btn.clicked.connect(self._refresh_thumbnail)
        header_layout.addWidget(self._refresh_btn)
        
        layout.addLayout(header_layout)
        
        self._thumbnail_widget = pg.PlotWidget()
        self._thumbnail_widget.setBackground("#1e1e1e")
        self._thumbnail_widget.showGrid(x=True, y=True, alpha=0.3)
        self._thumbnail_widget.setMinimumHeight(150)
        self._thumbnail_widget.setMaximumHeight(200)
        layout.addWidget(self._thumbnail_widget)
        
        self._info_label = QLabel("缩略图: 未加载数据")
        layout.addWidget(self._info_label)
        
        self._curves = []
        self._current_data = None
    
    def load_dataset(self, dataset: DataSet):
        if dataset is None:
            self._clear_thumbnail()
            return
        
        self._current_dataset = dataset
        self._refresh_thumbnail()
    
    def _refresh_thumbnail(self):
        if not hasattr(self, '_current_dataset') or self._current_dataset is None:
            return
        
        dataset = self._current_dataset
        df = dataset.data
        
        self._clear_thumbnail()
        
        numeric_cols = df.select_dtypes(include=["number"]).columns.tolist()
        
        time_col = None
        for col in dataset.columns:
            if col.is_time_column:
                time_col = col.name
                break
        
        if time_col and time_col in numeric_cols:
            numeric_cols.remove(time_col)
        
        if not numeric_cols:
            self._info_label.setText("缩略图: 无数值列可显示")
            return
        
        max_cols = min(len(numeric_cols), 5)
        sample_size = min(len(df), 500)
        step = max(1, len(df) // sample_size)
        
        sampled_df = df.iloc[::step].copy()
        
        if time_col and time_col in df.columns:
            x_data = sampled_df[time_col].values
        else:
            x_data = np.arange(len(sampled_df))
        
        for i, col in enumerate(numeric_cols[:max_cols]):
            color = config.CHART_COLORS[i % len(config.CHART_COLORS)]
            y_data = sampled_df[col].values
            
            valid_mask = ~(np.isnan(x_data) | np.isnan(y_data))
            x_valid = x_data[valid_mask]
            y_valid = y_data[valid_mask]
            
            if len(x_valid) > 0:
                pen = pg.mkPen(color=color, width=1)
                curve = self._thumbnail_widget.plot(x_valid, y_valid, pen=pen, name=col)
                self._curves.append(curve)
        
        self._thumbnail_widget.autoRange()
        self._info_label.setText(f"缩略图: {len(numeric_cols[:max_cols])} 条曲线 (采样 {len(sampled_df)} 点)")
    
    def _clear_thumbnail(self):
        for curve in self._curves:
            self._thumbnail_widget.removeItem(curve)
        self._curves.clear()
        self._info_label.setText("缩略图: 未加载数据")


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self._data_manager = DataManager()
        self._setup_ui()
        self._connect_signals()
    
    def _setup_ui(self):
        self.setWindowTitle(f"{config.APP_NAME} v{config.APP_VERSION}")
        self.setMinimumSize(1200, 800)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        toolbar = QToolBar()
        
        import_action = QAction("导入数据", self)
        import_action.triggered.connect(lambda: self._tabs.setCurrentIndex(0))
        toolbar.addAction(import_action)
        
        chart_action = QAction("图表", self)
        chart_action.triggered.connect(lambda: self._tabs.setCurrentIndex(4))
        toolbar.addAction(chart_action)
        
        export_action = QAction("导出报告", self)
        export_action.triggered.connect(lambda: self._tabs.setCurrentIndex(5))
        toolbar.addAction(export_action)
        
        toolbar.addSeparator()
        
        about_action = QAction("关于", self)
        about_action.triggered.connect(self._show_about)
        toolbar.addAction(about_action)
        
        layout.addWidget(toolbar)
        
        self._tabs = QTabWidget()
        
        self._import_panel = ImportPanel(self._data_manager)
        self._tabs.addTab(self._import_panel, "数据导入")
        
        self._mapping_panel = MappingPanel(self._data_manager)
        self._tabs.addTab(self._mapping_panel, "字段映射")
        
        self._cleaning_panel = CleaningPanel(self._data_manager)
        self._tabs.addTab(self._cleaning_panel, "数据清洗")
        
        self._data_panel = DataPanel(self._data_manager)
        self._tabs.addTab(self._data_panel, "数据视图")
        
        self._chart_panel = ChartPanel()
        self._tabs.addTab(self._chart_panel, "图表分析")
        
        self._thumbnail_panel = ThumbnailPanel(self._data_manager)
        self._tabs.addTab(self._thumbnail_panel, "缩略预览")
        
        self._stats_panel = StatsPanel(self._data_manager)
        self._tabs.addTab(self._stats_panel, "区间统计")
        
        self._export_panel = ExportPanel(self._data_manager)
        self._tabs.addTab(self._export_panel, "报告导出")
        
        layout.addWidget(self._tabs)
        
        self._status_bar = QStatusBar()
        self._status_bar.showMessage("就绪")
        layout.addWidget(self._status_bar)
    
    def _connect_signals(self):
        self._import_panel.data_imported.connect(self._on_data_imported)
        self._mapping_panel.mapping_applied.connect(self._on_mapping_applied)
        self._cleaning_panel.cleaning_applied.connect(self._on_cleaning_applied)
        
        self._data_manager.register_callback("dataset_added", self._on_dataset_added)
        self._data_manager.register_callback("current_changed", self._on_current_dataset_changed)
    
    def _on_data_imported(self, dataset: DataSet):
        self._status_bar.showMessage(f"已导入: {dataset.name} ({len(dataset.data)} 行)")
        self._mapping_panel.load_dataset(dataset)
        self._stats_panel.load_dataset(dataset)
        self._data_panel.load_dataset(dataset)
        self._thumbnail_panel.load_dataset(dataset)
        self._update_chart(dataset)
    
    def _on_mapping_applied(self, dataset):
        self._status_bar.showMessage("字段映射已应用")
        current_dataset = self._data_manager.get_current_dataset()
        self._data_panel.load_dataset(current_dataset)
        self._thumbnail_panel.load_dataset(current_dataset)
        self._update_chart(current_dataset)
    
    def _on_cleaning_applied(self, data):
        self._status_bar.showMessage("数据清洗已完成")
        dataset = self._data_manager.get_current_dataset()
        self._data_panel.load_dataset(dataset)
        self._thumbnail_panel.load_dataset(dataset)
        self._update_chart(dataset)
    
    def _on_dataset_added(self, dataset: DataSet):
        pass
    
    def _on_current_dataset_changed(self, dataset: DataSet):
        if dataset:
            self._mapping_panel.load_dataset(dataset)
            self._stats_panel.load_dataset(dataset)
            self._data_panel.load_dataset(dataset)
            self._update_chart(dataset)
    
    def _update_chart(self, dataset: DataSet):
        if dataset is None:
            self._chart_panel.clear_curves()
            return
        
        time_col = None
        for col in dataset.columns:
            if col.is_time_column:
                time_col = col.name
                break
        
        self._chart_panel.set_data(dataset.data, time_col)
    
    def _show_about(self):
        QMessageBox.about(
            self,
            "关于",
            f"{config.APP_NAME} v{config.APP_VERSION}\n\n"
            "面向测试工程师的实验数据分析工具\n\n"
            "功能:\n"
            "- 数据导入 (CSV/Excel)\n"
            "- 字段映射\n"
            "- 数据清洗\n"
            "- 图表分析\n"
            "- 区间统计\n"
            "- 报告导出"
        )
