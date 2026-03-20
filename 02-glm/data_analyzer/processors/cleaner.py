from typing import Dict, List, Optional, Callable, Any, Tuple
import pandas as pd
import numpy as np
from scipy import signal
from scipy.ndimage import gaussian_filter1d
from dataclasses import dataclass, field
import re


@dataclass
class CleaningStep:
    step_type: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    enabled: bool = True


@dataclass
class CleaningResult:
    original_rows: int
    cleaned_rows: int
    removed_rows: int
    modifications: Dict[str, Any] = field(default_factory=dict)
    warnings: List[str] = field(default_factory=list)


class DataCleaner:
    def __init__(self):
        self._steps: List[CleaningStep] = []
        self._progress_callback: Optional[Callable] = None
    
    def set_progress_callback(self, callback: Callable[[int, str], None]):
        self._progress_callback = callback
    
    def _report_progress(self, percent: int, message: str = ""):
        if self._progress_callback:
            self._progress_callback(percent, message)
    
    def add_step(self, step: CleaningStep):
        self._steps.append(step)
    
    def set_steps(self, steps: List[CleaningStep]):
        self._steps = steps
    
    def clear_steps(self):
        self._steps.clear()
    
    def clean(self, df: pd.DataFrame, 
              time_column: str = None) -> Tuple[pd.DataFrame, CleaningResult]:
        
        result = CleaningResult(
            original_rows=len(df),
            cleaned_rows=len(df),
            removed_rows=0
        )
        
        current_df = df.copy()
        total_steps = len([s for s in self._steps if s.enabled])
        
        if total_steps == 0:
            return current_df, result
        
        step_progress = 100 / total_steps
        current_progress = 0
        
        for step in self._steps:
            if not step.enabled:
                continue
            
            self._report_progress(int(current_progress), f"执行: {step.step_type}")
            
            try:
                current_df, step_result = self._execute_step(
                    current_df, step, time_column, result
                )
                result.modifications[step.step_type] = step_result
            except Exception as e:
                result.warnings.append(f"{step.step_type} 执行失败: {str(e)}")
            
            current_progress += step_progress
        
        result.cleaned_rows = len(current_df)
        result.removed_rows = result.original_rows - result.cleaned_rows
        
        self._report_progress(100, "清洗完成")
        return current_df, result
    
    def _execute_step(self, df: pd.DataFrame, step: CleaningStep,
                      time_column: str, result: CleaningResult) -> Tuple[pd.DataFrame, Dict]:
        
        handlers = {
            "missing_value": self._handle_missing_values,
            "outlier": self._handle_outliers,
            "smoothing": self._handle_smoothing,
            "unit_conversion": self._handle_unit_conversion,
            "time_alignment": self._handle_time_alignment,
            "deduplication": self._handle_deduplication,
            "filter_range": self._handle_filter_range,
        }
        
        handler = handlers.get(step.step_type)
        if handler:
            return handler(df, step.parameters, time_column)
        
        return df, {}
    
    def _handle_missing_values(self, df: pd.DataFrame, params: Dict,
                               time_column: str) -> Tuple[pd.DataFrame, Dict]:
        method = params.get("method", "删除")
        columns = params.get("columns", df.columns.tolist())
        fill_value = params.get("fill_value")
        
        result_info = {"method": method, "affected_columns": []}
        
        numeric_cols = df[columns].select_dtypes(include=[np.number]).columns.tolist()
        
        if method == "删除":
            before = len(df)
            df = df.dropna(subset=columns)
            result_info["removed_count"] = before - len(df)
        
        elif method == "均值填充":
            for col in numeric_cols:
                if df[col].isna().any():
                    df[col] = df[col].fillna(df[col].mean())
                    result_info["affected_columns"].append(col)
        
        elif method == "中位数填充":
            for col in numeric_cols:
                if df[col].isna().any():
                    df[col] = df[col].fillna(df[col].median())
                    result_info["affected_columns"].append(col)
        
        elif method == "线性插值":
            for col in numeric_cols:
                if df[col].isna().any():
                    df[col] = df[col].interpolate(method="linear")
                    result_info["affected_columns"].append(col)
        
        elif method == "前向填充":
            for col in columns:
                if df[col].isna().any():
                    df[col] = df[col].ffill()
                    result_info["affected_columns"].append(col)
        
        elif method == "后向填充":
            for col in columns:
                if df[col].isna().any():
                    df[col] = df[col].bfill()
                    result_info["affected_columns"].append(col)
        
        elif method == "指定值填充":
            for col in columns:
                if df[col].isna().any():
                    df[col] = df[col].fillna(fill_value)
                    result_info["affected_columns"].append(col)
        
        return df, result_info
    
    def _handle_outliers(self, df: pd.DataFrame, params: Dict,
                         time_column: str) -> Tuple[pd.DataFrame, Dict]:
        method = params.get("method", "IQR法")
        columns = params.get("columns", [])
        action = params.get("action", "标记")
        threshold = params.get("threshold", 1.5)
        
        if not columns:
            columns = df.select_dtypes(include=[np.number]).columns.tolist()
            if time_column and time_column in columns:
                columns.remove(time_column)
        
        result_info = {"method": method, "outliers_found": {}}
        outlier_mask = pd.Series([False] * len(df), index=df.index)
        
        for col in columns:
            if col not in df.columns:
                continue
            if not pd.api.types.is_numeric_dtype(df[col]):
                continue
            
            col_data = df[col].dropna()
            
            if method == "IQR法":
                Q1 = col_data.quantile(0.25)
                Q3 = col_data.quantile(0.75)
                IQR = Q3 - Q1
                lower = Q1 - threshold * IQR
                upper = Q3 + threshold * IQR
                col_outliers = (df[col] < lower) | (df[col] > upper)
            
            elif method == "Z-Score法":
                mean = col_data.mean()
                std = col_data.std()
                z_scores = np.abs((df[col] - mean) / std)
                col_outliers = z_scores > threshold
            
            elif method == "百分位法":
                lower_percentile = params.get("lower_percentile", 1)
                upper_percentile = params.get("upper_percentile", 99)
                lower = col_data.quantile(lower_percentile / 100)
                upper = col_data.quantile(upper_percentile / 100)
                col_outliers = (df[col] < lower) | (df[col] > upper)
            
            else:
                continue
            
            outlier_count = col_outliers.sum()
            if outlier_count > 0:
                result_info["outliers_found"][col] = int(outlier_count)
                outlier_mask = outlier_mask | col_outliers.fillna(False)
        
        if action == "删除":
            before = len(df)
            df = df[~outlier_mask]
            result_info["removed_count"] = before - len(df)
        elif action == "替换为边界值":
            for col in columns:
                if col in df.columns and pd.api.types.is_numeric_dtype(df[col]):
                    col_data = df[col].dropna()
                    if method == "IQR法":
                        Q1 = col_data.quantile(0.25)
                        Q3 = col_data.quantile(0.75)
                        IQR = Q3 - Q1
                        lower = Q1 - threshold * IQR
                        upper = Q3 + threshold * IQR
                    else:
                        lower = col_data.min()
                        upper = col_data.max()
                    
                    df[col] = df[col].clip(lower=lower, upper=upper)
        
        result_info["total_outliers"] = int(outlier_mask.sum())
        return df, result_info
    
    def _handle_smoothing(self, df: pd.DataFrame, params: Dict,
                          time_column: str) -> Tuple[pd.DataFrame, Dict]:
        method = params.get("method", "移动平均")
        columns = params.get("columns", [])
        window_size = params.get("window_size", 5)
        
        if not columns:
            columns = df.select_dtypes(include=[np.number]).columns.tolist()
            if time_column and time_column in columns:
                columns.remove(time_column)
        
        result_info = {"method": method, "smoothed_columns": []}
        
        for col in columns:
            if col not in df.columns:
                continue
            if not pd.api.types.is_numeric_dtype(df[col]):
                continue
            
            original = df[col].copy()
            
            if method == "移动平均":
                df[col] = df[col].rolling(window=window_size, center=True).mean()
                df[col] = df[col].fillna(original)
            
            elif method == "Savitzky-Golay":
                if len(df) > window_size:
                    try:
                        df[col] = signal.savgol_filter(df[col].fillna(method="ffill").fillna(method="bfill"), 
                                                        window_size, min(3, window_size - 1))
                    except:
                        pass
            
            elif method == "指数平滑":
                alpha = params.get("alpha", 0.3)
                df[col] = df[col].ewm(alpha=alpha).mean()
            
            elif method == "高斯滤波":
                sigma = params.get("sigma", 1.0)
                df[col] = gaussian_filter1d(df[col].fillna(method="ffill").fillna(method="bfill"), sigma)
            
            result_info["smoothed_columns"].append(col)
        
        return df, result_info
    
    def _handle_unit_conversion(self, df: pd.DataFrame, params: Dict,
                                time_column: str) -> Tuple[pd.DataFrame, Dict]:
        conversions = params.get("conversions", [])
        result_info = {"conversions": []}
        
        for conv in conversions:
            col = conv.get("column")
            from_unit = conv.get("from_unit")
            to_unit = conv.get("to_unit")
            factor = conv.get("factor")
            offset = conv.get("offset", 0)
            
            if col not in df.columns:
                continue
            
            if factor is not None:
                df[col] = df[col] * factor + offset
                result_info["conversions"].append({
                    "column": col,
                    "from": from_unit,
                    "to": to_unit
                })
            else:
                factor = self._get_conversion_factor(from_unit, to_unit)
                if factor:
                    df[col] = df[col] * factor
                    result_info["conversions"].append({
                        "column": col,
                        "from": from_unit,
                        "to": to_unit
                    })
        
        return df, result_info
    
    def _get_conversion_factor(self, from_unit: str, to_unit: str) -> Optional[float]:
        conversions = {
            ("m", "cm"): 100,
            ("cm", "m"): 0.01,
            ("m", "mm"): 1000,
            ("mm", "m"): 0.001,
            ("km", "m"): 1000,
            ("m", "km"): 0.001,
            ("kg", "g"): 1000,
            ("g", "kg"): 0.001,
            ("lb", "kg"): 0.453592,
            ("kg", "lb"): 2.20462,
            ("c", "f"): None,
            ("f", "c"): None,
            ("k", "c"): None,
            ("c", "k"): None,
            ("s", "ms"): 1000,
            ("ms", "s"): 0.001,
            ("min", "s"): 60,
            ("s", "min"): 1/60,
            ("h", "s"): 3600,
            ("s", "h"): 1/3600,
        }
        
        key = (from_unit.lower(), to_unit.lower())
        return conversions.get(key)
    
    def _handle_time_alignment(self, df: pd.DataFrame, params: Dict,
                               time_column: str) -> Tuple[pd.DataFrame, Dict]:
        if time_column is None or time_column not in df.columns:
            return df, {"error": "未指定时间列"}
        
        method = params.get("method", "重采样")
        freq = params.get("freq", "1S")
        agg_method = params.get("agg_method", "mean")
        
        result_info = {"method": method, "freq": freq}
        
        try:
            df[time_column] = pd.to_datetime(df[time_column])
            df = df.set_index(time_column)
            df = df.sort_index()
            
            if method == "重采样":
                if agg_method == "mean":
                    df = df.resample(freq).mean()
                elif agg_method == "sum":
                    df = df.resample(freq).sum()
                elif agg_method == "first":
                    df = df.resample(freq).first()
                elif agg_method == "last":
                    df = df.resample(freq).last()
                elif agg_method == "max":
                    df = df.resample(freq).max()
                elif agg_method == "min":
                    df = df.resample(freq).min()
            
            elif method == "插值":
                df = df.asfreq(freq)
                numeric_cols = df.select_dtypes(include=[np.number]).columns
                df[numeric_cols] = df[numeric_cols].interpolate(method="time")
            
            df = df.reset_index()
            result_info["aligned_rows"] = len(df)
            
        except Exception as e:
            result_info["error"] = str(e)
        
        return df, result_info
    
    def _handle_deduplication(self, df: pd.DataFrame, params: Dict,
                              time_column: str) -> Tuple[pd.DataFrame, Dict]:
        subset = params.get("subset", None)
        keep = params.get("keep", "first")
        
        before = len(df)
        df = df.drop_duplicates(subset=subset, keep=keep)
        
        result_info = {
            "removed_count": before - len(df),
            "keep": keep
        }
        
        return df, result_info
    
    def _handle_filter_range(self, df: pd.DataFrame, params: Dict,
                             time_column: str) -> Tuple[pd.DataFrame, Dict]:
        column = params.get("column")
        min_val = params.get("min")
        max_val = params.get("max")
        
        if column not in df.columns:
            return df, {"error": f"列 {column} 不存在"}
        
        before = len(df)
        mask = pd.Series([True] * len(df), index=df.index)
        
        if min_val is not None:
            mask = mask & (df[column] >= min_val)
        if max_val is not None:
            mask = mask & (df[column] <= max_val)
        
        df = df[mask]
        
        result_info = {
            "column": column,
            "min": min_val,
            "max": max_val,
            "removed_count": before - len(df)
        }
        
        return df, result_info
