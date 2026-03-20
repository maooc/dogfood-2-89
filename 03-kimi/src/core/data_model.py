#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据模型 - 定义数据结构和管理
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Callable
import pandas as pd
import numpy as np
from PySide6.QtCore import QObject, Signal


@dataclass
class ColumnMapping:
    """字段映射定义"""
    source_name: str
    target_name: str
    data_type: str = "auto"  # auto, numeric, datetime, string
    unit: str = ""
    is_time: bool = False
    
    
@dataclass
class DataSource:
    """数据源定义"""
    name: str
    file_path: str
    file_type: str  # csv, excel
    df: Optional[pd.DataFrame] = None
    mappings: List[ColumnMapping] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


class DataManager(QObject):
    """数据管理器 - 管理所有数据源和处理状态"""
    
    # 信号
    data_loaded = Signal(str)  # 数据源名称
    data_changed = Signal(str)  # 数据源名称
    data_removed = Signal(str)  # 数据源名称
    processing_started = Signal(str)  # 操作名称
    processing_finished = Signal(str, bool)  # 操作名称, 是否成功
    
    def __init__(self):
        super().__init__()
        self._sources: Dict[str, DataSource] = {}
        self._active_source: Optional[str] = None
        self._history: List[Dict] = []
        
    def add_source(self, source: DataSource) -> bool:
        """添加数据源"""
        if source.name in self._sources:
            return False
        self._sources[source.name] = source
        self._active_source = source.name
        self.data_loaded.emit(source.name)
        return True
        
    def remove_source(self, name: str) -> bool:
        """移除数据源"""
        if name not in self._sources:
            return False
        del self._sources[name]
        if self._active_source == name:
            self._active_source = next(iter(self._sources), None)
        self.data_removed.emit(name)
        return True
        
    def get_source(self, name: Optional[str] = None) -> Optional[DataSource]:
        """获取数据源"""
        name = name or self._active_source
        return self._sources.get(name)
        
    def get_dataframe(self, name: Optional[str] = None) -> Optional[pd.DataFrame]:
        """获取数据框"""
        source = self.get_source(name)
        return source.df if source else None
        
    def set_dataframe(self, df: pd.DataFrame, name: Optional[str] = None):
        """设置数据框"""
        source = self.get_source(name)
        if source:
            source.df = df
            self.data_changed.emit(source.name)
            
    def list_sources(self) -> List[str]:
        """列出所有数据源名称"""
        return list(self._sources.keys())
        
    def set_active_source(self, name: str):
        """设置活动数据源"""
        if name in self._sources:
            self._active_source = name
            
    def get_active_source(self) -> Optional[str]:
        """获取活动数据源名称"""
        return self._active_source
        
    def save_state(self, operation: str, params: Dict):
        """保存操作状态到历史"""
        self._history.append({
            'operation': operation,
            'params': params,
            'source': self._active_source
        })
        
    def get_history(self) -> List[Dict]:
        """获取操作历史"""
        return self._history.copy()


@dataclass
class ProcessingStep:
    """处理步骤定义"""
    name: str
    function: Callable
    params: Dict[str, Any] = field(default_factory=dict)
    enabled: bool = True
    

class ProcessingPipeline:
    """处理管道 - 管理数据清洗和处理流程"""
    
    def __init__(self):
        self._steps: List[ProcessingStep] = []
        self._results: Dict[str, Any] = {}
        
    def add_step(self, step: ProcessingStep):
        """添加处理步骤"""
        self._steps.append(step)
        
    def remove_step(self, index: int):
        """移除处理步骤"""
        if 0 <= index < len(self._steps):
            self._steps.pop(index)
            
    def clear_steps(self):
        """清空所有步骤"""
        self._steps.clear()
        
    def get_steps(self) -> List[ProcessingStep]:
        """获取所有步骤"""
        return self._steps.copy()
        
    def execute(self, df: pd.DataFrame) -> pd.DataFrame:
        """执行处理管道"""
        result = df.copy()
        for step in self._steps:
            if step.enabled:
                result = step.function(result, **step.params)
        return result
