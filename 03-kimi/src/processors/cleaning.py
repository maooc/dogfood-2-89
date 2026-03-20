#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据清洗功能 - 缺失值、异常值处理
"""

import pandas as pd
import numpy as np
from typing import List, Optional, Union, Callable
from scipy import signal
from scipy.interpolate import interp1d


def handle_missing_values(df: pd.DataFrame, 
                         columns: Optional[List[str]] = None,
                         method: str = 'drop',
                         fill_value: Optional[Union[int, float, str]] = None) -> pd.DataFrame:
    """
    处理缺失值
    
    Args:
        df: 数据框
        columns: 要处理的列，None 表示所有列
        method: 处理方法 - drop(删除), fill(填充), ffill(前向填充), bfill(后向填充), interpolate(插值)
        fill_value: 填充值（method='fill' 时使用）
        
    Returns:
        处理后的数据框
    """
    result = df.copy()
    cols = columns or result.columns.tolist()
    
    if method == 'drop':
        result = result.dropna(subset=cols)
    elif method == 'fill':
        result[cols] = result[cols].fillna(fill_value)
    elif method == 'ffill':
        result[cols] = result[cols].ffill()
    elif method == 'bfill':
        result[cols] = result[cols].bfill()
    elif method == 'interpolate':
        # 只对数值列进行插值
        numeric_cols = result[cols].select_dtypes(include=[np.number]).columns
        result[numeric_cols] = result[numeric_cols].interpolate(method='linear')
        # 边界值使用前后填充
        result[numeric_cols] = result[numeric_cols].ffill().bfill()
        
    return result


def remove_outliers(df: pd.DataFrame,
                   columns: Optional[List[str]] = None,
                   method: str = 'iqr',
                   threshold: float = 3.0) -> pd.DataFrame:
    """
    移除异常值
    
    Args:
        df: 数据框
        columns: 要处理的列
        method: 方法 - iqr(四分位距), zscore(Z分数), modified_zscore(修正Z分数)
        threshold: 阈值
        
    Returns:
        处理后的数据框
    """
    result = df.copy()
    cols = columns or result.select_dtypes(include=[np.number]).columns.tolist()
    
    mask = pd.Series([True] * len(result), index=result.index)
    
    for col in cols:
        if col not in result.columns:
            continue
            
        data = result[col].dropna()
        
        if method == 'iqr':
            Q1 = data.quantile(0.25)
            Q3 = data.quantile(0.75)
            IQR = Q3 - Q1
            lower = Q1 - threshold * IQR
            upper = Q3 + threshold * IQR
            col_mask = (result[col] >= lower) & (result[col] <= upper) | result[col].isna()
            
        elif method == 'zscore':
            mean = data.mean()
            std = data.std()
            if std > 0:
                z_scores = np.abs((result[col] - mean) / std)
                col_mask = (z_scores <= threshold) | result[col].isna()
            else:
                col_mask = pd.Series([True] * len(result), index=result.index)
                
        elif method == 'modified_zscore':
            median = data.median()
            mad = np.median(np.abs(data - median))
            if mad > 0:
                modified_z_scores = 0.6745 * (result[col] - median) / mad
                col_mask = (np.abs(modified_z_scores) <= threshold) | result[col].isna()
            else:
                col_mask = pd.Series([True] * len(result), index=result.index)
        else:
            col_mask = pd.Series([True] * len(result), index=result.index)
            
        mask = mask & col_mask
        
    return result[mask].reset_index(drop=True)


def smooth_data(df: pd.DataFrame,
               columns: Optional[List[str]] = None,
               method: str = 'moving_average',
               window: int = 5,
               **kwargs) -> pd.DataFrame:
    """
    数据平滑
    
    Args:
        df: 数据框
        columns: 要处理的列
        method: 方法 - moving_average(移动平均), savgol(Savitzky-Golay), 
                lowess(局部加权回归), gaussian(高斯滤波)
        window: 窗口大小
        **kwargs: 额外参数
        
    Returns:
        处理后的数据框
    """
    result = df.copy()
    cols = columns or result.select_dtypes(include=[np.number]).columns.tolist()
    
    for col in cols:
        if col not in result.columns:
            continue
            
        data = result[col].values
        
        # 处理 NaN
        nan_mask = np.isnan(data)
        if nan_mask.any():
            # 临时插值
            valid_idx = np.where(~nan_mask)[0]
            if len(valid_idx) > 1:
                f = interp1d(valid_idx, data[valid_idx], bounds_error=False, fill_value='extrapolate')
                data = f(np.arange(len(data)))
        
        if method == 'moving_average':
            smoothed = pd.Series(data).rolling(window=window, center=True, min_periods=1).mean().values
            
        elif method == 'savgol':
            polyorder = kwargs.get('polyorder', 2)
            if window % 2 == 0:
                window += 1
            smoothed = signal.savgol_filter(data, window, polyorder)
            
        elif method == 'lowess':
            from statsmodels.nonparametric.smoothers_lowess import lowess
            frac = kwargs.get('frac', window / len(data))
            smoothed = lowess(data, np.arange(len(data)), frac=frac, return_sorted=False)
            
        elif method == 'gaussian':
            from scipy.ndimage import gaussian_filter1d
            sigma = kwargs.get('sigma', window / 6)
            smoothed = gaussian_filter1d(data, sigma=sigma)
            
        else:
            smoothed = data
            
        # 恢复 NaN
        smoothed[nan_mask] = np.nan
        result[col] = smoothed
        
    return result


def convert_units(df: pd.DataFrame,
                 column: str,
                 from_unit: str,
                 to_unit: str,
                 conversion_func: Optional[Callable] = None) -> pd.DataFrame:
    """
    单位换算
    
    Args:
        df: 数据框
        column: 要转换的列
        from_unit: 原单位
        to_unit: 目标单位
        conversion_func: 自定义转换函数
        
    Returns:
        处理后的数据框
    """
    result = df.copy()
    
    if column not in result.columns:
        return result
        
    if conversion_func:
        result[column] = conversion_func(result[column])
    else:
        # 预定义的单位转换
        conversions = {
            # 长度
            ('m', 'mm'): 1000,
            ('mm', 'm'): 0.001,
            ('m', 'cm'): 100,
            ('cm', 'm'): 0.01,
            ('km', 'm'): 1000,
            ('m', 'km'): 0.001,
            # 时间
            ('s', 'ms'): 1000,
            ('ms', 's'): 0.001,
            ('min', 's'): 60,
            ('s', 'min'): 1/60,
            ('h', 's'): 3600,
            ('s', 'h'): 1/3600,
            # 温度
            ('C', 'F'): lambda x: x * 9/5 + 32,
            ('F', 'C'): lambda x: (x - 32) * 5/9,
            ('C', 'K'): lambda x: x + 273.15,
            ('K', 'C'): lambda x: x - 273.15,
            # 压力
            ('Pa', 'kPa'): 0.001,
            ('kPa', 'Pa'): 1000,
            ('MPa', 'Pa'): 1e6,
            ('Pa', 'MPa'): 1e-6,
            ('bar', 'Pa'): 1e5,
            ('Pa', 'bar'): 1e-5,
            # 力
            ('N', 'kN'): 0.001,
            ('kN', 'N'): 1000,
            # 功率
            ('W', 'kW'): 0.001,
            ('kW', 'W'): 1000,
            # 转速
            ('rpm', 'rad/s'): lambda x: x * 2 * np.pi / 60,
            ('rad/s', 'rpm'): lambda x: x * 60 / (2 * np.pi),
        }
        
        key = (from_unit, to_unit)
        if key in conversions:
            conv = conversions[key]
            if callable(conv):
                result[column] = conv(result[column])
            else:
                result[column] = result[column] * conv
                
    return result


def align_time(df: pd.DataFrame,
              time_col: str,
              target_interval: Optional[float] = None,
              method: str = 'interpolate') -> pd.DataFrame:
    """
    时间对齐 - 将数据重采样到统一的时间间隔
    
    Args:
        df: 数据框
        time_col: 时间列名
        target_interval: 目标时间间隔（秒），None 表示自动检测
        method: 插值方法 - interpolate, nearest, mean
        
    Returns:
        处理后的数据框
    """
    result = df.copy()
    
    if time_col not in result.columns:
        return result
        
    # 确保时间列是 datetime 类型
    if not pd.api.types.is_datetime64_any_dtype(result[time_col]):
        result[time_col] = pd.to_datetime(result[time_col], errors='coerce')
        
    # 删除无效时间
    result = result.dropna(subset=[time_col])
    
    # 按时间排序
    result = result.sort_values(by=time_col)
    
    # 删除重复的时间戳
    result = result.drop_duplicates(subset=[time_col], keep='first')
    
    # 自动检测时间间隔
    if target_interval is None:
        time_diffs = result[time_col].diff().dt.total_seconds().dropna()
        target_interval = time_diffs.median() if len(time_diffs) > 0 else 1.0
        
    # 设置时间为索引
    result = result.set_index(time_col)
    
    # 创建新的时间索引
    start_time = result.index.min()
    end_time = result.index.max()
    
    # 使用秒作为频率单位（pandas 2.0+ 使用 's' 而不是 'S'）
    freq_str = f'{target_interval}s'
    new_index = pd.date_range(start=start_time, end=end_time, freq=freq_str)
    
    # 重采样
    if method == 'interpolate':
        # 合并原索引和新索引
        combined_index = result.index.union(new_index)
        result = result.reindex(combined_index)
        numeric_cols = result.select_dtypes(include=[np.number]).columns
        result[numeric_cols] = result[numeric_cols].interpolate(method='time')
        result = result.reindex(new_index)
    elif method == 'nearest':
        result = result.reindex(new_index, method='nearest')
    elif method == 'mean':
        result = result.resample(freq_str).mean()
        
    # 重置索引
    result = result.reset_index()
    result = result.rename(columns={'index': time_col})
    
    return result


def remove_duplicates(df: pd.DataFrame,
                     subset: Optional[List[str]] = None,
                     keep: str = 'first') -> pd.DataFrame:
    """
    删除重复行
    
    Args:
        df: 数据框
        subset: 用于判断重复的列
        keep: 保留哪个 - first, last, False(全部删除)
        
    Returns:
        处理后的数据框
    """
    return df.drop_duplicates(subset=subset, keep=keep).reset_index(drop=True)


def filter_by_range(df: pd.DataFrame,
                   column: str,
                   min_val: Optional[float] = None,
                   max_val: Optional[float] = None) -> pd.DataFrame:
    """
    按数值范围过滤
    
    Args:
        df: 数据框
        column: 列名
        min_val: 最小值
        max_val: 最大值
        
    Returns:
        处理后的数据框
    """
    result = df.copy()
    
    if min_val is not None:
        result = result[result[column] >= min_val]
    if max_val is not None:
        result = result[result[column] <= max_val]
        
    return result.reset_index(drop=True)


def normalize_columns(df: pd.DataFrame,
                     columns: Optional[List[str]] = None,
                     method: str = 'minmax') -> pd.DataFrame:
    """
    数据归一化
    
    Args:
        df: 数据框
        columns: 要归一化的列
        method: 方法 - minmax(最小最大), zscore(Z分数), maxabs(最大绝对值)
        
    Returns:
        处理后的数据框
    """
    result = df.copy()
    cols = columns or result.select_dtypes(include=[np.number]).columns.tolist()
    
    for col in cols:
        if col not in result.columns:
            continue
            
        data = result[col].dropna()
        
        if method == 'minmax':
            min_val = data.min()
            max_val = data.max()
            if max_val > min_val:
                result[col] = (result[col] - min_val) / (max_val - min_val)
                
        elif method == 'zscore':
            mean = data.mean()
            std = data.std()
            if std > 0:
                result[col] = (result[col] - mean) / std
                
        elif method == 'maxabs':
            max_abs = np.abs(data).max()
            if max_abs > 0:
                result[col] = result[col] / max_abs
                
    return result
