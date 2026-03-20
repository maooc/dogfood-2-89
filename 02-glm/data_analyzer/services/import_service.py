from typing import Dict, List, Optional, Any, Callable, Type
import pandas as pd
from pathlib import Path
import traceback

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from importers.base import BaseImporter, ImporterRegistry
from core.models import DataSet, DataColumn


class ImportService:
    _instance: Optional["ImportService"] = None
    
    def __init__(self):
        self._importers: Dict[str, BaseImporter] = {}
        self._ensure_importers_registered()
    
    @classmethod
    def instance(cls) -> "ImportService":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance
    
    def _ensure_importers_registered(self):
        from importers.csv_importer import CSVImporter
        from importers.excel_importer import ExcelImporter
        
        for importer_class in [CSVImporter, ExcelImporter]:
            for ext in importer_class.extensions:
                if ext.lower() not in ImporterRegistry._importers:
                    ImporterRegistry.register(importer_class)
    
    def get_supported_extensions(self) -> List[str]:
        return ImporterRegistry.get_supported_extensions()
    
    def get_file_filter(self) -> str:
        extensions = self.get_supported_extensions()
        return "数据文件 (*" + " *".join(extensions) + ");;所有文件 (*.*)"
    
    def can_import(self, file_path: str) -> bool:
        return ImporterRegistry.get_importer(file_path) is not None
    
    def get_file_info(self, file_path: str) -> Dict[str, Any]:
        importer = ImporterRegistry.get_importer(file_path)
        if importer is None:
            return {"error": f"不支持的文件格式: {Path(file_path).suffix}"}
        return importer.get_file_info(file_path)
    
    def preview_file(self, file_path: str, rows: int = 100, 
                     progress_callback: Callable = None,
                     **options) -> pd.DataFrame:
        importer = ImporterRegistry.get_importer(file_path)
        if importer is None:
            raise ValueError(f"不支持的文件格式: {Path(file_path).suffix}")
        
        if progress_callback:
            importer.set_progress_callback(progress_callback)
        
        return importer.get_preview(file_path, rows=rows, **options)
    
    def import_file(self, file_path: str,
                    progress_callback: Callable = None,
                    **options) -> DataSet:
        importer = ImporterRegistry.get_importer(file_path)
        if importer is None:
            raise ValueError(f"不支持的文件格式: {Path(file_path).suffix}")
        
        if progress_callback:
            importer.set_progress_callback(progress_callback)
        
        df = importer.import_data(file_path, **options)
        
        dataset = DataSet(
            id="",
            name=Path(file_path).name,
            source_path=file_path,
            data=df
        )
        
        return dataset
    
    def register_importer(self, importer_class: Type[BaseImporter]):
        ImporterRegistry.register(importer_class)
        for ext in importer_class.extensions:
            self._importers[ext.lower()] = importer_class()


class DataTransformService:
    def __init__(self):
        pass
    
    def auto_detect_time_column(self, df: pd.DataFrame) -> Optional[str]:
        time_keywords = ["time", "timestamp", "date", "时间", "日期", "时标", "datetime"]
        
        for col in df.columns:
            col_lower = str(col).lower()
            if any(kw in col_lower for kw in time_keywords):
                return col
            
            if pd.api.types.is_datetime64_any_dtype(df[col]):
                return col
            
            try:
                sample = df[col].dropna().head(100)
                if len(sample) > 0:
                    pd.to_datetime(sample, errors="coerce")
                    converted = pd.to_datetime(sample, errors="coerce")
                    if converted.notna().sum() > len(sample) * 0.5:
                        return col
            except:
                pass
        
        return None
    
    def convert_time_column(self, df: pd.DataFrame, column: str) -> pd.DataFrame:
        if column not in df.columns:
            return df
        
        df = df.copy()
        try:
            df[column] = pd.to_datetime(df[column], errors="coerce")
        except:
            pass
        
        return df
    
    def prepare_for_chart(self, dataset: DataSet) -> Dict[str, Any]:
        time_col = dataset.get_time_column()
        time_column_name = time_col.name if time_col else None
        
        numeric_cols = []
        for col in dataset.columns:
            if col.name != time_column_name and not col.skip:
                if pd.api.types.is_numeric_dtype(dataset.data[col.name]):
                    numeric_cols.append(col.name)
        
        return {
            "time_column": time_column_name,
            "numeric_columns": numeric_cols,
            "column_configs": {col.name: col for col in dataset.columns}
        }
