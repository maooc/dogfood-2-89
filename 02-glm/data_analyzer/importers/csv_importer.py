import pandas as pd
from typing import Dict, Any, Optional, Callable
from pathlib import Path
from .base import BaseImporter, ImporterRegistry
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config


@ImporterRegistry.register
class CSVImporter(BaseImporter):
    name = "CSV Importer"
    extensions = [".csv", ".txt"]
    
    def can_import(self, file_path: str) -> bool:
        return Path(file_path).suffix.lower() in self.extensions
    
    def _detect_encoding(self, file_path: str) -> str:
        for encoding in config.SUPPORTED_CSV_ENCODINGS:
            try:
                with open(file_path, "r", encoding=encoding) as f:
                    f.read(1024)
                return encoding
            except UnicodeDecodeError:
                continue
        return config.DEFAULT_ENCODING
    
    def _detect_separator(self, file_path: str, encoding: str) -> str:
        with open(file_path, "r", encoding=encoding) as f:
            first_line = f.readline()
        
        separators = [",", "\t", ";", "|", " "]
        counts = {sep: first_line.count(sep) for sep in separators}
        return max(counts, key=counts.get)
    
    def import_data(self, file_path: str, 
                    encoding: str = None,
                    separator: str = None,
                    header: int = 0,
                    skip_rows: int = 0,
                    **options) -> pd.DataFrame:
        
        self._report_progress(10, "检测文件编码...")
        
        if encoding is None:
            encoding = self._detect_encoding(file_path)
        
        self._report_progress(20, "检测分隔符...")
        
        if separator is None:
            separator = self._detect_separator(file_path, encoding)
        
        self._report_progress(30, "读取数据...")
        
        chunksize = options.get("chunksize", 10000)
        use_chunks = options.get("use_chunks", False)
        
        if use_chunks:
            chunks = []
            reader = pd.read_csv(
                file_path,
                encoding=encoding,
                sep=separator,
                header=header,
                skiprows=skip_rows,
                chunksize=chunksize,
                **{k: v for k, v in options.items() 
                   if k not in ["chunksize", "use_chunks"]}
            )
            total_chunks = None
            for i, chunk in enumerate(reader):
                chunks.append(chunk)
                if total_chunks:
                    progress = 30 + int(60 * (i + 1) / total_chunks)
                else:
                    progress = 30 + min(60, i * 5)
                self._report_progress(progress, f"读取数据块 {i + 1}...")
            
            df = pd.concat(chunks, ignore_index=True)
        else:
            df = pd.read_csv(
                file_path,
                encoding=encoding,
                sep=separator,
                header=header,
                skiprows=skip_rows,
                **{k: v for k, v in options.items() 
                   if k not in ["chunksize", "use_chunks"]}
            )
        
        self._report_progress(90, "处理数据类型...")
        df = self._optimize_dtypes(df)
        
        self._report_progress(100, "导入完成")
        return df
    
    def get_preview(self, file_path: str, rows: int = 100, **options) -> pd.DataFrame:
        encoding = options.get("encoding") or self._detect_encoding(file_path)
        separator = options.get("separator") or self._detect_separator(file_path, encoding)
        
        return pd.read_csv(
            file_path,
            encoding=encoding,
            sep=separator,
            nrows=rows,
            header=options.get("header", 0),
            skiprows=options.get("skip_rows", 0)
        )
    
    def get_file_info(self, file_path: str) -> Dict[str, Any]:
        info = super().get_file_info(file_path)
        try:
            encoding = self._detect_encoding(file_path)
            separator = self._detect_separator(file_path, encoding)
            
            with open(file_path, "r", encoding=encoding) as f:
                first_line = f.readline()
                columns = first_line.strip().split(separator)
            
            info["encoding"] = encoding
            info["separator"] = separator
            info["columns"] = columns
            info["column_count"] = len(columns)
            
            total_rows = sum(1 for _ in open(file_path, "r", encoding=encoding))
            info["row_count"] = total_rows - 1
            
        except Exception as e:
            info["error"] = str(e)
        
        return info
    
    def _optimize_dtypes(self, df: pd.DataFrame) -> pd.DataFrame:
        for col in df.columns:
            col_type = df[col].dtype
            
            if col_type == "object":
                try:
                    df[col] = pd.to_numeric(df[col], errors="ignore")
                except:
                    pass
            
            if df[col].dtype == "float64":
                df[col] = pd.to_numeric(df[col], downcast="float")
            elif df[col].dtype == "int64":
                df[col] = pd.to_numeric(df[col], downcast="integer")
        
        return df
