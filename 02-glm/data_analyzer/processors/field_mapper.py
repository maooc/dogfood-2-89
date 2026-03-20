from typing import Dict, List, Optional, Callable
import pandas as pd
from dataclasses import dataclass


@dataclass
class FieldMapping:
    original_name: str
    mapped_name: str
    data_type: str = "auto"
    unit: str = ""
    is_time: bool = False
    is_primary_y: bool = True
    skip: bool = False


class FieldMapper:
    def __init__(self):
        self._mappings: Dict[str, FieldMapping] = {}
        self._progress_callback: Optional[Callable] = None
    
    def set_progress_callback(self, callback: Callable[[int, str], None]):
        self._progress_callback = callback
    
    def _report_progress(self, percent: int, message: str = ""):
        if self._progress_callback:
            self._progress_callback(percent, message)
    
    def add_mapping(self, mapping: FieldMapping):
        self._mappings[mapping.original_name] = mapping
    
    def set_mappings(self, mappings: List[FieldMapping]):
        self._mappings = {m.original_name: m for m in mappings}
    
    def get_mapping(self, original_name: str) -> Optional[FieldMapping]:
        return self._mappings.get(original_name)
    
    def get_all_mappings(self) -> List[FieldMapping]:
        return list(self._mappings.values())
    
    def clear_mappings(self):
        self._mappings.clear()
    
    def auto_detect_time_column(self, df: pd.DataFrame) -> Optional[str]:
        time_keywords = ["time", "timestamp", "date", "时间", "日期", "时标"]
        
        for col in df.columns:
            col_lower = str(col).lower()
            if any(kw in col_lower for kw in time_keywords):
                return col
            
            if pd.api.types.is_datetime64_any_dtype(df[col]):
                return col
            
            try:
                pd.to_datetime(df[col].head(100), errors="coerce")
                if df[col].head(100).notna().sum() > 50:
                    return col
            except:
                pass
        
        return None
    
    def auto_detect_mappings(self, df: pd.DataFrame) -> List[FieldMapping]:
        mappings = []
        time_col = self.auto_detect_time_column(df)
        
        for col in df.columns:
            is_time = (col == time_col)
            dtype = self._infer_type(df[col])
            
            mapping = FieldMapping(
                original_name=col,
                mapped_name=col,
                data_type=dtype,
                is_time=is_time,
                is_primary_y=True,
                skip=False
            )
            mappings.append(mapping)
        
        return mappings
    
    def apply_mappings(self, df: pd.DataFrame, 
                       progress_callback: Callable = None) -> pd.DataFrame:
        if progress_callback:
            self._progress_callback = progress_callback
        
        self._report_progress(10, "开始应用字段映射...")
        
        result_df = df.copy()
        rename_map = {}
        columns_to_drop = []
        
        for original_name, mapping in self._mappings.items():
            if mapping.skip:
                columns_to_drop.append(original_name)
            else:
                if mapping.mapped_name and mapping.mapped_name != original_name:
                    rename_map[original_name] = mapping.mapped_name
        
        self._report_progress(30, "重命名列...")
        if rename_map:
            result_df = result_df.rename(columns=rename_map)
        
        self._report_progress(50, "删除跳过的列...")
        for col in columns_to_drop:
            if col in result_df.columns:
                result_df = result_df.drop(columns=[col])
        
        self._report_progress(70, "转换数据类型...")
        for mapping in self._mappings.values():
            if mapping.skip:
                continue
            
            col_name = mapping.mapped_name if mapping.mapped_name else mapping.original_name
            if col_name in result_df.columns:
                result_df = self._convert_column_type(
                    result_df, col_name, mapping.data_type, mapping.is_time
                )
        
        self._report_progress(100, "字段映射完成")
        return result_df
    
    def _infer_type(self, series: pd.Series) -> str:
        if pd.api.types.is_datetime64_any_dtype(series):
            return "datetime"
        elif pd.api.types.is_numeric_dtype(series):
            if series.dtype in ["int64", "int32", "int16", "int8"]:
                return "integer"
            return "float"
        elif pd.api.types.is_bool_dtype(series):
            return "boolean"
        else:
            return "string"
    
    def _convert_column_type(self, df: pd.DataFrame, col_name: str, 
                             data_type: str, is_time: bool) -> pd.DataFrame:
        if col_name not in df.columns:
            return df
        
        try:
            if is_time or data_type == "datetime":
                df[col_name] = pd.to_datetime(df[col_name], errors="coerce")
            elif data_type == "integer":
                df[col_name] = pd.to_numeric(df[col_name], errors="coerce").astype("Int64")
            elif data_type == "float":
                df[col_name] = pd.to_numeric(df[col_name], errors="coerce")
            elif data_type == "boolean":
                df[col_name] = df[col_name].astype("boolean")
        except Exception as e:
            print(f"类型转换失败 {col_name}: {e}")
        
        return df
