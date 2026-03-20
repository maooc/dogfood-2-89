#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Excel 文件导入器
"""

import pandas as pd
from typing import Optional, Dict, Any, List
from pathlib import Path
from .base_importer import BaseImporter, ImportError, ImportCancelledError


class ExcelImporter(BaseImporter):
    """Excel 文件导入器"""
    
    SUPPORTED_EXTENSIONS = ['.xlsx', '.xls', '.xlsm', '.xlsb']
    
    def __init__(self):
        super().__init__()
        self._sheet_name: Optional[str] = None
        
    def get_file_info(self, file_path: str) -> Dict[str, Any]:
        """获取 Excel 文件信息"""
        path = Path(file_path)
        
        try:
            # 使用 ExcelFile 获取信息
            xl = pd.ExcelFile(file_path)
            sheets = xl.sheet_names
            
            # 默认使用第一个工作表
            sheet = sheets[0] if sheets else None
            
            # 获取行列数
            df_preview = pd.read_excel(file_path, sheet_name=sheet, nrows=0)
            
            # 估算总行数（读取所有数据）
            df_full = pd.read_excel(file_path, sheet_name=sheet, usecols=[0])
            row_count = len(df_full)
            
            return {
                'file_path': str(path),
                'file_name': path.name,
                'file_size': path.stat().st_size,
                'sheets': sheets,
                'current_sheet': sheet,
                'row_count': row_count,
                'column_count': len(df_preview.columns),
                'columns': list(df_preview.columns)
            }
        except Exception as e:
            raise ImportError(f"无法读取 Excel 文件信息: {e}")
            
    def get_preview(self, file_path: str, rows: int = 10, 
                   sheet_name: Optional[str] = None) -> Optional[pd.DataFrame]:
        """获取 Excel 预览"""
        try:
            xl = pd.ExcelFile(file_path)
            sheet = sheet_name or xl.sheet_names[0]
            
            df = pd.read_excel(file_path, sheet_name=sheet, nrows=rows)
            return df
        except Exception as e:
            raise ImportError(f"无法预览 Excel 文件: {e}")
            
    def get_sheet_names(self, file_path: str) -> List[str]:
        """获取所有工作表名称"""
        try:
            xl = pd.ExcelFile(file_path)
            return xl.sheet_names
        except Exception as e:
            raise ImportError(f"无法读取工作表列表: {e}")
            
    def import_file(self, file_path: str, **kwargs) -> Optional[pd.DataFrame]:
        """
        导入 Excel 文件
        
        Args:
            file_path: 文件路径
            sheet_name: 工作表名称
            usecols: 要导入的列
            dtype: 数据类型
            parse_dates: 要解析为日期的列
            header: 表头行号
            skiprows: 跳过的行
            
        Returns:
            DataFrame
        """
        self.reset()
        
        try:
            # 获取参数
            xl = pd.ExcelFile(file_path)
            sheet_name = kwargs.get('sheet_name') or xl.sheet_names[0]
            usecols = kwargs.get('usecols')
            dtype = kwargs.get('dtype')
            parse_dates = kwargs.get('parse_dates')
            header = kwargs.get('header', 0)
            skiprows = kwargs.get('skiprows')
            
            self._sheet_name = sheet_name
            
            self._report_progress(0, 100, "开始读取 Excel...")
            
            df = pd.read_excel(
                file_path,
                sheet_name=sheet_name,
                usecols=usecols,
                dtype=dtype,
                parse_dates=parse_dates,
                header=header,
                skiprows=skiprows,
                engine='openpyxl'
            )
            
            if self._check_cancelled():
                raise ImportCancelledError("导入已取消")
                
            self._report_progress(100, 100, "导入完成")
            return df
            
        except ImportCancelledError:
            raise
        except Exception as e:
            raise ImportError(f"导入 Excel 失败: {e}")
            
    def set_sheet(self, sheet_name: str):
        """设置工作表"""
        self._sheet_name = sheet_name
