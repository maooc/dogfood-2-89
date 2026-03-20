#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据导入器基类
"""

from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Any
import pandas as pd
from pathlib import Path


class BaseImporter(ABC):
    """数据导入器基类"""
    
    # 支持的文件扩展名
    SUPPORTED_EXTENSIONS: List[str] = []
    
    def __init__(self):
        self._progress_callback: Optional[callable] = None
        self._cancelled = False
        
    def set_progress_callback(self, callback: callable):
        """设置进度回调函数"""
        self._progress_callback = callback
        
    def cancel(self):
        """取消导入操作"""
        self._cancelled = True
        
    def reset(self):
        """重置状态"""
        self._cancelled = False
        
    def _report_progress(self, current: int, total: int, message: str = ""):
        """报告进度"""
        if self._progress_callback:
            self._progress_callback(current, total, message)
            
    def _check_cancelled(self) -> bool:
        """检查是否已取消"""
        return self._cancelled
        
    @abstractmethod
    def import_file(self, file_path: str, **kwargs) -> Optional[pd.DataFrame]:
        """
        导入文件
        
        Args:
            file_path: 文件路径
            **kwargs: 额外参数
            
        Returns:
            DataFrame 或 None
        """
        pass
        
    @abstractmethod
    def get_preview(self, file_path: str, rows: int = 10) -> Optional[pd.DataFrame]:
        """
        获取文件预览
        
        Args:
            file_path: 文件路径
            rows: 预览行数
            
        Returns:
            DataFrame 或 None
        """
        pass
        
    @abstractmethod
    def get_file_info(self, file_path: str) -> Dict[str, Any]:
        """
        获取文件信息
        
        Args:
            file_path: 文件路径
            
        Returns:
            文件信息字典
        """
        pass
        
    def supports(self, file_path: str) -> bool:
        """检查是否支持该文件"""
        ext = Path(file_path).suffix.lower()
        return ext in self.SUPPORTED_EXTENSIONS


class ImportError(Exception):
    """导入错误"""
    pass


class ImportCancelledError(ImportError):
    """导入被取消"""
    pass
