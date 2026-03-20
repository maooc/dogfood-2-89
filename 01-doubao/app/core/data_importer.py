#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据导入核心模块 - 支持CSV和Excel格式，支持扩展
"""
import os
import pandas as pd
import numpy as np
from typing import Optional, Dict, List, Any, Union
from PySide6.QtCore import QObject, Signal, Slot, QRunnable, QThreadPool, QMutex

class DataSourceStrategy:
    """数据源策略基类 - 策略模式实现"""
    
    def __init__(self):
        self.supported_extensions: List[str] = []
    
    def can_handle(self, file_path: str) -> bool:
        """检查是否支持该文件类型"""
        ext = os.path.splitext(file_path)[1].lower()
        return ext in self.supported_extensions
    
    def read(self, file_path: str, **kwargs) -> pd.DataFrame:
        """读取数据"""
        raise NotImplementedError("子类必须实现read方法")
    
    def preview(self, file_path: str, rows: int = 100, **kwargs) -> pd.DataFrame:
        """预览数据"""
        raise NotImplementedError("子类必须实现preview方法")
    
    def get_sheet_names(self, file_path: str) -> List[str]:
        """获取工作表名称（仅Excel）"""
        return []

class CSVDataSource(DataSourceStrategy):
    """CSV数据源策略"""
    
    def __init__(self):
        super().__init__()
        self.supported_extensions = ['.csv']
    
    def read(self, file_path: str, **kwargs) -> pd.DataFrame:
        """读取CSV文件"""
        params = {
            'encoding': kwargs.get('encoding', 'utf-8'),
            'header': kwargs.get('header', 0),
            'skiprows': kwargs.get('skiprows', None),
            'low_memory': kwargs.get('low_memory', False),
        }
        
        return pd.read_csv(file_path, **params)
    
    def read_chunked(self, file_path: str, chunk_size: int = 10000, **kwargs):
        """分块读取CSV文件（生成器）"""
        params = {
            'encoding': kwargs.get('encoding', 'utf-8'),
            'header': kwargs.get('header', 0),
            'skiprows': kwargs.get('skiprows', None),
            'low_memory': kwargs.get('low_memory', False),
            'chunksize': chunk_size,
        }
        
        for chunk in pd.read_csv(file_path, **params):
            yield chunk
    
    def preview(self, file_path: str, rows: int = 100, **kwargs) -> pd.DataFrame:
        """预览CSV文件前N行"""
        params = {
            'encoding': kwargs.get('encoding', 'utf-8'),
            'header': kwargs.get('header', 0),
            'skiprows': kwargs.get('skiprows', None),
            'nrows': rows,
        }
        return pd.read_csv(file_path, **params)

class ExcelDataSource(DataSourceStrategy):
    """Excel数据源策略"""
    
    def __init__(self):
        super().__init__()
        self.supported_extensions = ['.xlsx', '.xls']
    
    def read(self, file_path: str, **kwargs) -> pd.DataFrame:
        """读取Excel文件"""
        params = {
            'sheet_name': kwargs.get('sheet_name', 0),
            'header': kwargs.get('header', 0),
            'skiprows': kwargs.get('skiprows', None),
        }
        return pd.read_excel(file_path, **params)
    
    def read_chunked(self, file_path: str, chunk_size: int = 10000, **kwargs):
        """分块读取Excel文件（生成器）"""
        # Excel分块读取需要特殊处理
        excel_file = pd.ExcelFile(file_path)
        sheet_name = kwargs.get('sheet_name', 0)
        
        # 获取总行数
        total_rows = excel_file.book.sheet_by_index(sheet_name).nrows
        header_rows = kwargs.get('header', 0) + 1
        
        for start in range(header_rows, total_rows, chunk_size):
            params = {
                'sheet_name': sheet_name,
                'header': kwargs.get('header', 0),
                'skiprows': start,
                'nrows': chunk_size,
            }
            chunk = pd.read_excel(file_path, **params)
            if not chunk.empty:
                yield chunk
    
    def preview(self, file_path: str, rows: int = 100, **kwargs) -> pd.DataFrame:
        """预览Excel文件前N行"""
        params = {
            'sheet_name': kwargs.get('sheet_name', 0),
            'header': kwargs.get('header', 0),
            'skiprows': kwargs.get('skiprows', None),
            'nrows': rows,
        }
        return pd.read_excel(file_path, **params)
    
    def get_sheet_names(self, file_path: str) -> List[str]:
        """获取Excel工作表名称"""
        excel_file = pd.ExcelFile(file_path)
        return excel_file.sheet_names

class DataSourceFactory:
    """数据源工厂 - 创建合适的数据源策略"""
    
    _instance = None
    _mutex = QMutex()
    
    def __new__(cls):
        if not cls._instance:
            cls._mutex.lock()
            try:
                if not cls._instance:
                    cls._instance = super().__new__(cls)
                    cls._instance._strategies: List[DataSourceStrategy] = []
                    cls._instance._register_default_strategies()
            finally:
                cls._mutex.unlock()
        return cls._instance
    
    def _register_default_strategies(self):
        """注册默认的数据源策略"""
        self._strategies.append(CSVDataSource())
        self._strategies.append(ExcelDataSource())
    
    def register_strategy(self, strategy: DataSourceStrategy):
        """注册新的数据源策略（用于扩展）"""
        self._strategies.append(strategy)
    
    def get_strategy(self, file_path: str, file_type: Optional[str] = None) -> Optional[DataSourceStrategy]:
        """获取合适的数据源策略"""
        if file_type:
            type_map = {
                'csv': CSVDataSource,
                'excel': ExcelDataSource,
            }
            strategy_class = type_map.get(file_type.lower())
            if strategy_class:
                return strategy_class()
        
        # 根据文件扩展名自动检测
        for strategy in self._strategies:
            if strategy.can_handle(file_path):
                return strategy
        
        return None

class ImportWorker(QRunnable):
    """数据导入工作线程"""
    
    def __init__(self, file_path: str, strategy: DataSourceStrategy, **kwargs):
        super().__init__()
        self.file_path = file_path
        self.strategy = strategy
        self.kwargs = kwargs
        self.signals = ImportWorkerSignals()
        self._is_cancelled = False
        self._chunk_size = kwargs.get('chunk_size', 10000)  # 默认分块大小
    
    def run(self):
        """执行导入任务"""
        try:
            self.signals.started.emit()
            
            # 检查文件大小以决定是否分块
            file_size = os.path.getsize(self.file_path)
            use_chunking = file_size > 100 * 1024 * 1024  # 大于100MB使用分块
            
            if use_chunking and hasattr(self.strategy, 'read_chunked'):
                self._import_chunked()
            else:
                self._import_normal()
            
        except Exception as e:
            self.signals.error.emit(str(e))
    
    def _import_normal(self):
        """普通导入模式"""
        self.signals.progress.emit(10)
        
        # 读取数据
        data = self.strategy.read(self.file_path, **self.kwargs)
        
        self.signals.progress.emit(80)
        
        # 自动类型检测和转换
        data = self._auto_convert_types(data)
        
        self.signals.progress.emit(100)
        self.signals.finished.emit(data)
    
    def _import_chunked(self):
        """分块导入模式 - 用于大文件"""
        self.signals.progress.emit(5)
        
        chunks = []
        total_chunks = self._estimate_chunks()
        
        for i, chunk in enumerate(self.strategy.read_chunked(self.file_path, self._chunk_size, **self.kwargs)):
            if self._is_cancelled:
                break
            
            # 转换当前块的类型
            chunk = self._auto_convert_types(chunk)
            chunks.append(chunk)
            
            # 更新进度
            progress = min(90, int((i + 1) / total_chunks * 90))
            self.signals.progress.emit(progress)
        
        if not self._is_cancelled and chunks:
            data = pd.concat(chunks, ignore_index=True)
            self.signals.progress.emit(95)
            
            # 最终的类型优化
            data = self._optimize_types(data)
            
            self.signals.progress.emit(100)
            self.signals.finished.emit(data)
    
    def _estimate_chunks(self) -> int:
        """估计分块数量"""
        file_size = os.path.getsize(self.file_path)
        estimated_rows_per_mb = 1000  # 粗略估计
        estimated_total_rows = file_size / 1024 / 1024 * estimated_rows_per_mb
        return max(1, int(estimated_total_rows / self._chunk_size) + 1)
    
    def _auto_convert_types(self, df: pd.DataFrame) -> pd.DataFrame:
        """自动类型检测和转换"""
        for col in df.columns:
            # 尝试转换为日期时间
            try:
                df[col] = pd.to_datetime(df[col], errors='ignore')
            except:
                pass
            
            # 尝试转换为数值类型
            if df[col].dtype == object:
                try:
                    df[col] = pd.to_numeric(df[col], errors='ignore')
                except:
                    pass
        
        return df
    
    def _optimize_types(self, df: pd.DataFrame) -> pd.DataFrame:
        """优化数据类型以减少内存使用"""
        for col in df.columns:
            if pd.api.types.is_numeric_dtype(df[col]):
                # 尝试使用更小的数值类型
                if pd.api.types.is_integer_dtype(df[col]):
                    df[col] = pd.to_numeric(df[col], downcast='integer')
                elif pd.api.types.is_float_dtype(df[col]):
                    df[col] = pd.to_numeric(df[col], downcast='float')
        
        return df
    
    def cancel(self):
        """取消导入任务"""
        self._is_cancelled = True

class ImportWorkerSignals(QObject):
    """导入工作线程信号"""
    started = Signal()
    progress = Signal(int)
    finished = Signal(object)  # pd.DataFrame
    error = Signal(str)

class DataImporter(QObject):
    """数据导入器 - 管理数据导入流程"""
    
    # 信号
    import_started = Signal()
    import_progress = Signal(int)
    import_finished = Signal(object)  # 导入完成，返回DataFrame
    import_error = Signal(str)
    
    def __init__(self):
        super().__init__()
        self._factory = DataSourceFactory()
        self._thread_pool = QThreadPool.globalInstance()
        self._current_worker: Optional[ImportWorker] = None
        self._imported_data: Optional[pd.DataFrame] = None
    
    def get_sheet_names(self, file_path: str) -> List[str]:
        """获取工作表名称"""
        strategy = self._factory.get_strategy(file_path)
        if strategy:
            return strategy.get_sheet_names(file_path)
        return []
    
    def import_async(self, file_path: str, file_type: Optional[str] = None, **kwargs):
        """异步导入数据"""
        if not os.path.exists(file_path):
            self.import_error.emit(f"文件不存在: {file_path}")
            return
        
        # 获取数据源策略
        strategy = self._factory.get_strategy(file_path, file_type)
        if not strategy:
            self.import_error.emit(f"不支持的文件格式: {file_path}")
            return
        
        # 创建工作线程
        self._current_worker = ImportWorker(file_path, strategy, **kwargs)
        
        # 连接信号
        self._current_worker.signals.started.connect(self._on_import_started)
        self._current_worker.signals.progress.connect(self._on_import_progress)
        self._current_worker.signals.finished.connect(self._on_import_finished)
        self._current_worker.signals.error.connect(self._on_import_error)
        
        # 启动线程
        self._thread_pool.start(self._current_worker)
    
    def import_sync(self, file_path: str, file_type: Optional[str] = None, **kwargs) -> pd.DataFrame:
        """同步导入数据（阻塞调用）"""
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"文件不存在: {file_path}")
        
        strategy = self._factory.get_strategy(file_path, file_type)
        if not strategy:
            raise ValueError(f"不支持的文件格式: {file_path}")
        
        data = strategy.read(file_path, **kwargs)
        
        # 自动类型转换
        for col in data.columns:
            try:
                data[col] = pd.to_datetime(data[col], errors='ignore')
            except:
                pass
            if data[col].dtype == object:
                try:
                    data[col] = pd.to_numeric(data[col], errors='ignore')
                except:
                    pass
        
        self._imported_data = data
        return data
    
    def preview(self, file_path: str, file_type: Optional[str] = None, rows: int = 100, **kwargs) -> pd.DataFrame:
        """预览数据"""
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"文件不存在: {file_path}")
        
        strategy = self._factory.get_strategy(file_path, file_type)
        if not strategy:
            raise ValueError(f"不支持的文件格式: {file_path}")
        
        return strategy.preview(file_path, rows=rows, **kwargs)
    
    def register_data_source(self, strategy: DataSourceStrategy):
        """注册新的数据源（扩展用）"""
        self._factory.register_strategy(strategy)
    
    def get_imported_data(self) -> Optional[pd.DataFrame]:
        """获取已导入的数据"""
        return self._imported_data
    
    @Slot()
    def _on_import_started(self):
        """导入开始"""
        self.import_started.emit()
    
    @Slot(int)
    def _on_import_progress(self, progress: int):
        """导入进度更新"""
        self.import_progress.emit(progress)
    
    @Slot(object)
    def _on_import_finished(self, data: pd.DataFrame):
        """导入完成"""
        self._imported_data = data
        self.import_finished.emit(data)
    
    @Slot(str)
    def _on_import_error(self, error: str):
        """导入错误"""
        self.import_error.emit(error)
