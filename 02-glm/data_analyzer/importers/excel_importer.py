import pandas as pd
from typing import Dict, Any, Optional, List
from pathlib import Path
from .base import BaseImporter, ImporterRegistry


@ImporterRegistry.register
class ExcelImporter(BaseImporter):
    name = "Excel Importer"
    extensions = [".xlsx", ".xls"]
    
    def can_import(self, file_path: str) -> bool:
        return Path(file_path).suffix.lower() in self.extensions
    
    def import_data(self, file_path: str,
                    sheet_name: str = None,
                    sheet_index: int = 0,
                    header: int = 0,
                    skip_rows: int = 0,
                    **options) -> pd.DataFrame:
        
        self._report_progress(10, "打开Excel文件...")
        
        engine = "openpyxl" if file_path.endswith(".xlsx") else "xlrd"
        
        self._report_progress(20, "读取工作表信息...")
        
        if sheet_name is None:
            xl = pd.ExcelFile(file_path, engine=engine)
            sheet_names = xl.sheet_names
            sheet_name = sheet_names[sheet_index] if sheet_index < len(sheet_names) else sheet_names[0]
        
        self._report_progress(40, f"读取工作表: {sheet_name}...")
        
        df = pd.read_excel(
            file_path,
            sheet_name=sheet_name,
            header=header,
            skiprows=skip_rows,
            engine=engine,
            **{k: v for k, v in options.items() if k not in ["sheet_name", "sheet_index"]}
        )
        
        self._report_progress(80, "处理数据类型...")
        df = self._optimize_dtypes(df)
        
        self._report_progress(100, "导入完成")
        return df
    
    def get_preview(self, file_path: str, rows: int = 100, **options) -> pd.DataFrame:
        engine = "openpyxl" if file_path.endswith(".xlsx") else "xlrd"
        sheet_name = options.get("sheet_name")
        sheet_index = options.get("sheet_index", 0)
        
        if sheet_name is None:
            xl = pd.ExcelFile(file_path, engine=engine)
            sheet_names = xl.sheet_names
            sheet_name = sheet_names[sheet_index] if sheet_index < len(sheet_names) else sheet_names[0]
        
        return pd.read_excel(
            file_path,
            sheet_name=sheet_name,
            nrows=rows,
            header=options.get("header", 0),
            skiprows=options.get("skip_rows", 0),
            engine=engine
        )
    
    def get_file_info(self, file_path: str) -> Dict[str, Any]:
        info = super().get_file_info(file_path)
        try:
            engine = "openpyxl" if file_path.endswith(".xlsx") else "xlrd"
            xl = pd.ExcelFile(file_path, engine=engine)
            
            info["sheet_names"] = xl.sheet_names
            info["sheet_count"] = len(xl.sheet_names)
            
            sheet_info = []
            for sheet in xl.sheet_names:
                df = pd.read_excel(file_path, sheet_name=sheet, nrows=1, engine=engine)
                sheet_info.append({
                    "name": sheet,
                    "columns": list(df.columns),
                    "column_count": len(df.columns)
                })
            info["sheets"] = sheet_info
            
        except Exception as e:
            info["error"] = str(e)
        
        return info
    
    def _optimize_dtypes(self, df: pd.DataFrame) -> pd.DataFrame:
        for col in df.columns:
            if df[col].dtype == "object":
                try:
                    df[col] = pd.to_numeric(df[col], errors="ignore")
                except:
                    pass
            
            if df[col].dtype == "float64":
                df[col] = pd.to_numeric(df[col], downcast="float")
            elif df[col].dtype == "int64":
                df[col] = pd.to_numeric(df[col], downcast="integer")
        
        return df
