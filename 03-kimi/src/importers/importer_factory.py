#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
导入器工厂 - 统一管理数据导入
"""

from typing import Optional, List, Type
from pathlib import Path
import pandas as pd

from .base_importer import BaseImporter
from .csv_importer import CSVImporter
from .excel_importer import ExcelImporter


class ImporterFactory:
    """导入器工厂"""
    
    _importers: List[Type[BaseImporter]] = [
        CSVImporter,
        ExcelImporter,
    ]
    
    @classmethod
    def get_importer(cls, file_path: str) -> Optional[BaseImporter]:
        """
        根据文件路径获取合适的导入器
        
        Args:
            file_path: 文件路径
            
        Returns:
            导入器实例或 None
        """
        ext = Path(file_path).suffix.lower()
        
        for importer_class in cls._importers:
            if ext in importer_class.SUPPORTED_EXTENSIONS:
                return importer_class()
                
        return None
        
    @classmethod
    def get_supported_extensions(cls) -> List[str]:
        """获取所有支持的文件扩展名"""
        extensions = []
        for importer_class in cls._importers:
            extensions.extend(importer_class.SUPPORTED_EXTENSIONS)
        return extensions
        
    @classmethod
    def get_file_filter(cls) -> str:
        """获取文件选择对话框的过滤器"""
        filters = []
        
        # 所有支持的格式
        all_exts = []
        for importer_class in cls._importers:
            all_exts.extend([f"*{ext}" for ext in importer_class.SUPPORTED_EXTENSIONS])
        filters.append(f"数据文件 ({' '.join(all_exts)})")
        
        # 各格式单独
        for importer_class in cls._importers:
            exts = ' '.join([f"*{ext}" for ext in importer_class.SUPPORTED_EXTENSIONS])
            name = importer_class.__name__.replace('Importer', '').upper()
            filters.append(f"{name} ({exts})")
            
        # 所有文件
        filters.append("所有文件 (*)")
        
        return ';;'.join(filters)
        
    @classmethod
    def register_importer(cls, importer_class: Type[BaseImporter]):
        """注册新的导入器"""
        if importer_class not in cls._importers:
            cls._importers.append(importer_class)
            
    @classmethod
    def can_import(cls, file_path: str) -> bool:
        """检查是否可以导入该文件"""
        return cls.get_importer(file_path) is not None


class DataImporter:
    """数据导入管理器"""
    
    def __init__(self):
        self._current_importer: Optional[BaseImporter] = None
        self._progress_callback: Optional[callable] = None
        
    def set_progress_callback(self, callback: callable):
        """设置进度回调"""
        self._progress_callback = callback
        
    def import_file(self, file_path: str, **kwargs) -> Optional[pd.DataFrame]:
        """
        导入文件
        
        Args:
            file_path: 文件路径
            **kwargs: 导入参数
            
        Returns:
            DataFrame 或 None
        """
        importer = ImporterFactory.get_importer(file_path)
        if not importer:
            raise ValueError(f"不支持的文件格式: {file_path}")
            
        if self._progress_callback:
            importer.set_progress_callback(self._progress_callback)
            
        self._current_importer = importer
        return importer.import_file(file_path, **kwargs)
        
    def get_preview(self, file_path: str, **kwargs) -> Optional[pd.DataFrame]:
        """获取文件预览"""
        importer = ImporterFactory.get_importer(file_path)
        if not importer:
            raise ValueError(f"不支持的文件格式: {file_path}")
        return importer.get_preview(file_path, **kwargs)
        
    def get_file_info(self, file_path: str) -> dict:
        """获取文件信息"""
        importer = ImporterFactory.get_importer(file_path)
        if not importer:
            raise ValueError(f"不支持的文件格式: {file_path}")
        return importer.get_file_info(file_path)
        
    def cancel(self):
        """取消当前导入"""
        if self._current_importer:
            self._current_importer.cancel()
