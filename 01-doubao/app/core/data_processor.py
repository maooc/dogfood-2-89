#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据处理核心模块 - 数据清洗、转换、分析
"""
import pandas as pd
import numpy as np
from typing import Optional, Dict, List, Any, Callable, Union
from PySide6.QtCore import QObject, Signal, Slot, QRunnable, QThreadPool, QMutex, QTimer
from scipy import signal
from scipy.stats import zscore

class ProcessingOperation:
    """处理操作基类 - 命令模式实现"""
    
    def execute(self, df: pd.DataFrame) -> pd.DataFrame:
        """执行处理操作"""
        raise NotImplementedError("子类必须实现execute方法")
    
    @property
    def description(self) -> str:
        """操作描述"""
        return self.__class__.__name__

class HandleMissingValues(ProcessingOperation):
    """缺失值处理操作"""
    
    def __init__(self, strategy: str = 'interpolate', fill_value: Any = None):
        """
        初始化缺失值处理
        :param strategy: 处理策略: 'drop', 'fill', 'interpolate', 'ffill', 'bfill'
        :param fill_value: 填充值（当strategy为'fill'时）
        """
        self.strategy = strategy
        self.fill_value = fill_value
    
    def execute(self, df: pd.DataFrame) -> pd.DataFrame:
        """执行缺失值处理"""
        if self.strategy == 'drop':
            return df.dropna()
        elif self.strategy == 'fill':
            return df.fillna(self.fill_value if self.fill_value is not None else 0)
        elif self.strategy == 'interpolate':
            return df.interpolate(method='linear', limit_direction='both')
        elif self.strategy == 'ffill':
            return df.ffill()
        elif self.strategy == 'bfill':
            return df.bfill()
        else:
            return df
    
    @property
    def description(self) -> str:
        return f"缺失值处理（策略: {self.strategy}）"

class FilterOutliers(ProcessingOperation):
    """异常值过滤操作"""
    
    def __init__(self, method: str = 'iqr', threshold: float = 1.5, columns: Optional[List[str]] = None):
        """
        初始化异常值过滤
        :param method: 检测方法: 'iqr', 'zscore', 'std'
        :param threshold: 阈值
        :param columns: 要处理的列，None表示所有数值列
        """
        self.method = method
        self.threshold = threshold
        self.columns = columns
    
    def execute(self, df: pd.DataFrame) -> pd.DataFrame:
        """执行异常值过滤"""
        numeric_cols = self._get_numeric_columns(df)
        if not numeric_cols:
            return df
        
        mask = pd.Series(True, index=df.index)
        
        for col in numeric_cols:
            data = df[col]
            
            if self.method == 'iqr':
                # IQR方法
                q1 = data.quantile(0.25)
                q3 = data.quantile(0.75)
                iqr = q3 - q1
                lower = q1 - self.threshold * iqr
                upper = q3 + self.threshold * iqr
                col_mask = (data >= lower) & (data <= upper)
            elif self.method == 'zscore':
                # Z-Score方法
                z_scores = np.abs(zscore(data.dropna()))
                col_mask = pd.Series(True, index=df.index)
                col_mask[data.notna()] = z_scores < self.threshold
            elif self.method == 'std':
                # 标准差方法
                mean = data.mean()
                std = data.std()
                lower = mean - self.threshold * std
                upper = mean + self.threshold * std
                col_mask = (data >= lower) & (data <= upper)
            else:
                col_mask = pd.Series(True, index=df.index)
            
            mask &= col_mask
        
        return df[mask]
    
    def _get_numeric_columns(self, df: pd.DataFrame) -> List[str]:
        """获取数值列"""
        if self.columns:
            return [col for col in self.columns if pd.api.types.is_numeric_dtype(df[col])]
        return list(df.select_dtypes(include=[np.number]).columns)
    
    @property
    def description(self) -> str:
        return f"异常值过滤（方法: {self.method}, 阈值: {self.threshold}）"

class SmoothData(ProcessingOperation):
    """数据平滑操作"""
    
    def __init__(self, method: str = 'savgol', window_size: int = 5, columns: Optional[List[str]] = None, **kwargs):
        """
        初始化数据平滑
        :param method: 平滑方法: 'savgol', 'rolling', 'ewm', 'median'
        :param window_size: 窗口大小
        :param columns: 要处理的列，None表示所有数值列
        """
        self.method = method
        self.window_size = window_size
        self.columns = columns
        self.kwargs = kwargs
    
    def execute(self, df: pd.DataFrame) -> pd.DataFrame:
        """执行数据平滑"""
        result = df.copy()
        numeric_cols = self._get_numeric_columns(df)
        
        for col in numeric_cols:
            data = df[col]
            
            if self.method == 'savgol':
                # Savitzky-Golay滤波
                polyorder = self.kwargs.get('polyorder', 2)
                if len(data) > self.window_size and self.window_size > polyorder:
                    result[col] = signal.savgol_filter(
                        data, self.window_size, polyorder,
                        mode=self.kwargs.get('mode', 'nearest')
                    )
            elif self.method == 'rolling':
                # 移动平均
                result[col] = data.rolling(
                    window=self.window_size,
                    center=self.kwargs.get('center', True)
                ).mean()
            elif self.method == 'ewm':
                # 指数加权移动平均
                result[col] = data.ewm(span=self.window_size).mean()
            elif self.method == 'median':
                # 中值滤波
                result[col] = data.rolling(
                    window=self.window_size,
                    center=True
                ).median()
        
        # 填充平滑后可能产生的NaN
        return result.bfill().ffill()
    
    def _get_numeric_columns(self, df: pd.DataFrame) -> List[str]:
        """获取数值列"""
        if self.columns:
            return [col for col in self.columns if pd.api.types.is_numeric_dtype(df[col])]
        return list(df.select_dtypes(include=[np.number]).columns)
    
    @property
    def description(self) -> str:
        return f"数据平滑（方法: {self.method}, 窗口: {self.window_size}）"

class ConvertUnits(ProcessingOperation):
    """单位换算操作"""
    
    def __init__(self, conversion_factor: float = 1.0, offset: float = 0.0, columns: Optional[List[str]] = None):
        """
        初始化单位换算
        :param conversion_factor: 转换系数
        :param offset: 偏移量
        :param columns: 要处理的列，None表示所有数值列
        """
        self.conversion_factor = conversion_factor
        self.offset = offset
        self.columns = columns
    
    def execute(self, df: pd.DataFrame) -> pd.DataFrame:
        """执行单位换算"""
        result = df.copy()
        numeric_cols = self._get_numeric_columns(df)
        
        for col in numeric_cols:
            result[col] = result[col] * self.conversion_factor + self.offset
        
        return result
    
    def _get_numeric_columns(self, df: pd.DataFrame) -> List[str]:
        """获取数值列"""
        if self.columns:
            return [col for col in self.columns if pd.api.types.is_numeric_dtype(df[col])]
        return list(df.select_dtypes(include=[np.number]).columns)
    
    @property
    def description(self) -> str:
        return f"单位换算（系数: {self.conversion_factor}, 偏移: {self.offset}）"

class ProcessingPipeline:
    """处理管道 - 管理多个处理操作"""
    
    def __init__(self):
        self._operations: List[ProcessingOperation] = []
        self._history: List[Dict[str, Any]] = []
    
    def add_operation(self, operation: ProcessingOperation):
        """添加处理操作"""
        self._operations.append(operation)
    
    def clear(self):
        """清空所有操作"""
        self._operations.clear()
    
    def execute(self, df: pd.DataFrame, progress_callback: Optional[Callable[[int], None]] = None) -> pd.DataFrame:
        """执行所有处理操作"""
        result = df.copy()
        total = len(self._operations)
        
        for i, op in enumerate(self._operations, 1):
            result = op.execute(result)
            
            if progress_callback:
                progress_callback(int(i / total * 100))
            
            # 记录历史
            self._history.append({
                'operation': op.description,
                'rows_before': len(df) if i == 1 else len(result),
                'rows_after': len(result)
            })
        
        return result
    
    @property
    def operations(self) -> List[ProcessingOperation]:
        """获取当前操作列表"""
        return self._operations.copy()
    
    @property
    def history(self) -> List[Dict[str, Any]]:
        """获取处理历史"""
        return self._history.copy()

class ProcessingWorker(QRunnable):
    """数据处理工作线程"""
    
    def __init__(self, data: pd.DataFrame, pipeline: ProcessingPipeline,
                 callback: Optional[Callable[[pd.DataFrame], None]] = None,
                 error_callback: Optional[Callable[[str], None]] = None):
        super().__init__()
        self.data = data
        self.pipeline = pipeline
        self.callback = callback
        self.error_callback = error_callback
        self.signals = ProcessingWorkerSignals()
        self._is_cancelled = False
    
    def run(self):
        """执行处理任务"""
        try:
            self.signals.started.emit()
            
            # 执行处理管道
            result = self.pipeline.execute(
                self.data,
                progress_callback=self.signals.progress.emit
            )
            
            self.signals.progress.emit(100)
            self.signals.finished.emit(result)
            
            if self.callback:
                self.callback(result)
        
        except Exception as e:
            error_msg = str(e)
            self.signals.error.emit(error_msg)
            
            if self.error_callback:
                self.error_callback(error_msg)
    
    def cancel(self):
        """取消任务"""
        self._is_cancelled = True

class ProcessingWorkerSignals(QObject):
    """数据处理工作线程信号"""
    started = Signal()
    progress = Signal(int)
    finished = Signal(object)  # pd.DataFrame
    error = Signal(str)

class BatchAnalysisWorker(QRunnable):
    """批量分析工作线程"""
    
    def __init__(self, data: pd.DataFrame, operations: List[Dict[str, Any]],
                 callback: Optional[Callable[[List[Dict[str, Any]]], None]] = None,
                 error_callback: Optional[Callable[[str], None]] = None):
        super().__init__()
        self.data = data
        self.operations = operations
        self.callback = callback
        self.error_callback = error_callback
        self.signals = ProcessingWorkerSignals()
        self._is_cancelled = False
    
    def run(self):
        """执行批量分析任务"""
        try:
            self.signals.started.emit()
            
            results = []
            total = len(self.operations)
            
            for i, op_config in enumerate(self.operations, 1):
                if self._is_cancelled:
                    break
                
                # 执行单个分析任务
                result = self._execute_analysis(op_config)
                results.append(result)
                
                # 更新进度
                progress = int(i / total * 100)
                self.signals.progress.emit(progress)
            
            self.signals.progress.emit(100)
            self.signals.finished.emit(results)
            
            if self.callback:
                self.callback(results)
        
        except Exception as e:
            error_msg = str(e)
            self.signals.error.emit(error_msg)
            
            if self.error_callback:
                self.error_callback(error_msg)
    
    def _execute_analysis(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """执行单个分析"""
        analysis_type = config.get('type', '')
        params = config.get('params', {})
        
        if analysis_type == 'statistics':
            # 统计分析
            columns = params.get('columns')
            metrics = params.get('metrics')
            stats = DataProcessor.calculate_statistics(self.data, columns, metrics)
            return {
                'type': 'statistics',
                'name': config.get('name', '统计分析'),
                'result': stats
            }
        elif analysis_type == 'correlation':
            # 相关性分析
            numeric_data = self.data.select_dtypes(include=[np.number])
            corr_matrix = numeric_data.corr().to_dict('index')
            return {
                'type': 'correlation',
                'name': config.get('name', '相关性分析'),
                'result': corr_matrix
            }
        elif analysis_type == 'distribution':
            # 分布分析
            columns = params.get('columns')
            if columns:
                dist_result = {}
                for col in columns:
                    if col in self.data.columns:
                        hist, bins = np.histogram(self.data[col].dropna(), bins=params.get('bins', 10))
                        dist_result[col] = {
                            'histogram': hist.tolist(),
                            'bins': bins.tolist()
                        }
                return {
                    'type': 'distribution',
                    'name': config.get('name', '分布分析'),
                    'result': dist_result
                }
        else:
            return {
                'type': analysis_type,
                'name': config.get('name', '未知分析'),
                'result': None,
                'error': '不支持的分析类型'
            }
    
    def cancel(self):
        """取消任务"""
        self._is_cancelled = True

class DataProcessor(QObject):
    """数据处理器 - 管理数据处理和分析流程"""
    
    # 信号
    processing_started = Signal()
    processing_progress = Signal(int)
    processing_finished = Signal(object)  # 处理完成，返回DataFrame
    processing_error = Signal(str)
    
    # 批量分析信号
    batch_started = Signal()
    batch_progress = Signal(int)
    batch_finished = Signal(object)  # 返回分析结果列表
    batch_error = Signal(str)
    
    def __init__(self):
        super().__init__()
        self._thread_pool = QThreadPool.globalInstance()
        self._current_worker: Optional[ProcessingWorker] = None
        self._batch_worker: Optional[BatchAnalysisWorker] = None
        self._processed_data: Optional[pd.DataFrame] = None
        self._pipeline = ProcessingPipeline()
        self._mutex = QMutex()
    
    def process_async(self, data: pd.DataFrame, operations: Optional[List[Dict[str, Any]]] = None,
                      callback: Optional[Callable[[pd.DataFrame], None]] = None,
                      error_callback: Optional[Callable[[str], None]] = None):
        """异步处理数据"""
        if data is None or data.empty:
            self.processing_error.emit("没有可处理的数据")
            return
        
        # 构建处理管道
        pipeline = ProcessingPipeline()
        
        if operations:
            for op_config in operations:
                op = self._create_operation(op_config)
                if op:
                    pipeline.add_operation(op)
        else:
            # 使用默认处理流程
            pipeline.add_operation(HandleMissingValues(strategy='interpolate'))
            pipeline.add_operation(FilterOutliers(method='iqr', threshold=1.5))
            pipeline.add_operation(SmoothData(method='savgol', window_size=5))
        
        # 创建工作线程
        self._current_worker = ProcessingWorker(data, pipeline, callback, error_callback)
        
        # 连接信号
        self._current_worker.signals.started.connect(self._on_processing_started)
        self._current_worker.signals.progress.connect(self._on_processing_progress)
        self._current_worker.signals.finished.connect(self._on_processing_finished)
        self._current_worker.signals.error.connect(self._on_processing_error)
        
        # 启动线程
        self._thread_pool.start(self._current_worker)
    
    def process_sync(self, data: pd.DataFrame, operations: Optional[List[Dict[str, Any]]] = None) -> pd.DataFrame:
        """同步处理数据（阻塞调用）"""
        if data is None or data.empty:
            raise ValueError("没有可处理的数据")
        
        pipeline = ProcessingPipeline()
        
        if operations:
            for op_config in operations:
                op = self._create_operation(op_config)
                if op:
                    pipeline.add_operation(op)
        
        result = pipeline.execute(data)
        self._processed_data = result
        return result
    
    def _create_operation(self, config: Dict[str, Any]) -> Optional[ProcessingOperation]:
        """根据配置创建处理操作"""
        op_type = config.get('type', '')
        params = config.get('params', {})
        
        if op_type == 'handle_missing':
            return HandleMissingValues(**params)
        elif op_type == 'filter_outliers':
            return FilterOutliers(**params)
        elif op_type == 'smooth':
            return SmoothData(**params)
        elif op_type == 'convert_units':
            return ConvertUnits(**params)
        else:
            return None
    
    def cancel_all(self):
        """取消所有正在进行的任务"""
        if self._current_worker:
            self._current_worker.cancel()
    
    def get_processed_data(self) -> Optional[pd.DataFrame]:
        """获取处理后的数据"""
        return self._processed_data
    
    def batch_analysis_async(self, data: pd.DataFrame, operations: List[Dict[str, Any]],
                             callback: Optional[Callable[[List[Dict[str, Any]]], None]] = None,
                             error_callback: Optional[Callable[[str], None]] = None):
        """异步批量分析"""
        if data is None or data.empty:
            self.batch_error.emit("没有可分析的数据")
            return
        
        # 创建批量分析工作线程
        self._batch_worker = BatchAnalysisWorker(data, operations, callback, error_callback)
        
        # 连接信号
        self._batch_worker.signals.started.connect(self._on_batch_started)
        self._batch_worker.signals.progress.connect(self._on_batch_progress)
        self._batch_worker.signals.finished.connect(self._on_batch_finished)
        self._batch_worker.signals.error.connect(self._on_batch_error)
        
        # 启动线程
        self._thread_pool.start(self._batch_worker)
    
    def cancel_all(self):
        """取消所有正在进行的任务"""
        if self._current_worker:
            self._current_worker.cancel()
        if self._batch_worker:
            self._batch_worker.cancel()
    
    @staticmethod
    def calculate_statistics(data: pd.DataFrame, columns: Optional[List[str]] = None,
                             metrics: Optional[List[str]] = None) -> Dict[str, Dict[str, float]]:
        """计算统计指标"""
        if data is None or data.empty:
            return {}
        
        # 默认统计指标
        if metrics is None:
            metrics = ['count', 'mean', 'std', 'min', 'max', 'median']
        
        # 确定要统计的列
        if columns is None:
            columns = list(data.select_dtypes(include=[np.number]).columns)
        else:
            columns = [col for col in columns if pd.api.types.is_numeric_dtype(data[col])]
        
        result = {}
        
        for col in columns:
            col_data = data[col].dropna()
            stats = {}
            
            for metric in metrics:
                if metric == 'count':
                    stats[metric] = len(col_data)
                elif metric == 'mean':
                    stats[metric] = col_data.mean()
                elif metric == 'std':
                    stats[metric] = col_data.std()
                elif metric == 'min':
                    stats[metric] = col_data.min()
                elif metric == 'max':
                    stats[metric] = col_data.max()
                elif metric == 'median':
                    stats[metric] = col_data.median()
                elif metric == 'sum':
                    stats[metric] = col_data.sum()
                elif metric == 'q1':
                    stats[metric] = col_data.quantile(0.25)
                elif metric == 'q3':
                    stats[metric] = col_data.quantile(0.75)
            
            result[col] = stats
        
        return result
    
    @Slot()
    def _on_processing_started(self):
        """处理开始"""
        self.processing_started.emit()
    
    @Slot(int)
    def _on_processing_progress(self, progress: int):
        """处理进度更新"""
        self.processing_progress.emit(progress)
    
    @Slot(object)
    def _on_processing_finished(self, data: pd.DataFrame):
        """处理完成"""
        self._processed_data = data
        self.processing_finished.emit(data)
    
    @Slot(str)
    def _on_processing_error(self, error: str):
        """处理错误"""
        self.processing_error.emit(error)
    
    @Slot()
    def _on_batch_started(self):
        """批量分析开始"""
        self.batch_started.emit()
    
    @Slot(int)
    def _on_batch_progress(self, progress: int):
        """批量分析进度更新"""
        self.batch_progress.emit(progress)
    
    @Slot(object)
    def _on_batch_finished(self, results: List[Dict[str, Any]]):
        """批量分析完成"""
        self.batch_finished.emit(results)
    
    @Slot(str)
    def _on_batch_error(self, error: str):
        """批量分析错误"""
        self.batch_error.emit(error)
