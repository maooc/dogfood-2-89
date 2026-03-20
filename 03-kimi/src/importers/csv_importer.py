#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CSV 文件导入器
"""

import pandas as pd
import chardet
from typing import Optional, Dict, Any, List
from pathlib import Path
from .base_importer import BaseImporter, ImportError, ImportCancelledError


class CSVImporter(BaseImporter):
    """CSV 文件导入器"""
    
    SUPPORTED_EXTENSIONS = ['.csv', '.txt', '.tsv']
    
    def __init__(self):
        super().__init__()
        self._encoding: Optional[str] = None
        self._delimiter: Optional[str] = None
        
    def _detect_encoding(self, file_path: str) -> str:
        """检测文件编码"""
        with open(file_path, 'rb') as f:
            raw_data = f.read(100000)  # 读取前100KB
            result = chardet.detect(raw_data)
            return result.get('encoding', 'utf-8') or 'utf-8'
            
    def _detect_delimiter(self, file_path: str, encoding: str) -> str:
        """检测分隔符"""
        with open(file_path, 'r', encoding=encoding, errors='replace') as f:
            first_line = f.readline()
            # 常见分隔符
            delimiters = [',', '\t', ';', '|', ' ']
            counts = {d: first_line.count(d) for d in delimiters}
            return max(counts, key=counts.get)
            
    def get_file_info(self, file_path: str) -> Dict[str, Any]:
        """获取 CSV 文件信息"""
        path = Path(file_path)
        
        try:
            encoding = self._detect_encoding(file_path)
            delimiter = self._detect_delimiter(file_path, encoding)
            
            # 获取行数（快速统计）
            with open(file_path, 'r', encoding=encoding, errors='replace') as f:
                row_count = sum(1 for _ in f) - 1  # 减去表头
                
            # 读取表头
            df_preview = pd.read_csv(
                file_path, 
                nrows=0, 
                encoding=encoding,
                delimiter=delimiter
            )
            
            return {
                'file_path': str(path),
                'file_name': path.name,
                'file_size': path.stat().st_size,
                'encoding': encoding,
                'delimiter': delimiter,
                'row_count': row_count,
                'column_count': len(df_preview.columns),
                'columns': list(df_preview.columns)
            }
        except Exception as e:
            raise ImportError(f"无法读取 CSV 文件信息: {e}")
            
    def get_preview(self, file_path: str, rows: int = 10) -> Optional[pd.DataFrame]:
        """获取 CSV 预览"""
        try:
            encoding = self._encoding or self._detect_encoding(file_path)
            delimiter = self._delimiter or self._detect_delimiter(file_path, encoding)
            
            df = pd.read_csv(
                file_path,
                nrows=rows,
                encoding=encoding,
                delimiter=delimiter,
                low_memory=False
            )
            return df
        except Exception as e:
            raise ImportError(f"无法预览 CSV 文件: {e}")
            
    def import_file(self, file_path: str, **kwargs) -> Optional[pd.DataFrame]:
        """
        导入 CSV 文件
        
        Args:
            file_path: 文件路径
            encoding: 编码（可选）
            delimiter: 分隔符（可选）
            usecols: 要导入的列
            dtype: 数据类型
            parse_dates: 要解析为日期的列
            chunksize: 分块大小（用于大文件）
            
        Returns:
            DataFrame
        """
        self.reset()
        
        try:
            # 获取参数
            encoding = kwargs.get('encoding') or self._detect_encoding(file_path)
            delimiter = kwargs.get('delimiter') or self._detect_delimiter(file_path, encoding)
            usecols = kwargs.get('usecols')
            dtype = kwargs.get('dtype')
            parse_dates = kwargs.get('parse_dates')
            chunksize = kwargs.get('chunksize')
            
            self._encoding = encoding
            self._delimiter = delimiter
            
            # 大文件分块处理
            if chunksize:
                chunks = []
                for i, chunk in enumerate(pd.read_csv(
                    file_path,
                    encoding=encoding,
                    delimiter=delimiter,
                    usecols=usecols,
                    dtype=dtype,
                    parse_dates=parse_dates,
                    chunksize=chunksize,
                    low_memory=False
                )):
                    if self._check_cancelled():
                        raise ImportCancelledError("导入已取消")
                    chunks.append(chunk)
                    self._report_progress(i * chunksize, i * chunksize + len(chunk), 
                                        f"已读取 {i * chunksize + len(chunk)} 行")
                df = pd.concat(chunks, ignore_index=True)
            else:
                df = pd.read_csv(
                    file_path,
                    encoding=encoding,
                    delimiter=delimiter,
                    usecols=usecols,
                    dtype=dtype,
                    parse_dates=parse_dates,
                    low_memory=False
                )
                
            self._report_progress(100, 100, "导入完成")
            return df
            
        except ImportCancelledError:
            raise
        except Exception as e:
            raise ImportError(f"导入 CSV 失败: {e}")
            
    def set_encoding(self, encoding: str):
        """设置编码"""
        self._encoding = encoding
        
    def set_delimiter(self, delimiter: str):
        """设置分隔符"""
        self._delimiter = delimiter
