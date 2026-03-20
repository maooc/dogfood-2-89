#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
统计分析功能 - 区间统计、描述统计
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
from scipy import stats


@dataclass
class IntervalStats:
    """区间统计结果"""
    start: float
    end: float
    count: int
    mean: float
    std: float
    min: float
    max: float
    median: float
    q25: float
    q75: float
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'start': self.start,
            'end': self.end,
            'count': self.count,
            'mean': self.mean,
            'std': self.std,
            'min': self.min,
            'max': self.max,
            'median': self.median,
            'q25': self.q25,
            'q75': self.q75,
        }


class StatisticsAnalyzer:
    """统计分析器"""
    
    def __init__(self):
        self._results: Dict[str, Any] = {}
        
    def descriptive_stats(self, df: pd.DataFrame, 
                         columns: Optional[List[str]] = None) -> pd.DataFrame:
        """
        描述性统计
        
        Args:
            df: 数据框
            columns: 要统计的列
            
        Returns:
            统计结果 DataFrame
        """
        cols = columns or df.select_dtypes(include=[np.number]).columns.tolist()
        
        stats_list = []
        for col in cols:
            if col not in df.columns:
                continue
                
            data = df[col].dropna()
            if len(data) == 0:
                continue
                
            stat = {
                'column': col,
                'count': len(data),
                'mean': data.mean(),
                'std': data.std(),
                'min': data.min(),
                'max': data.max(),
                'median': data.median(),
                'q25': data.quantile(0.25),
                'q75': data.quantile(0.75),
                'skewness': data.skew(),
                'kurtosis': data.kurtosis(),
                'range': data.max() - data.min(),
                'cv': data.std() / data.mean() if data.mean() != 0 else np.nan,
            }
            stats_list.append(stat)
            
        return pd.DataFrame(stats_list)
        
    def interval_statistics(self, df: pd.DataFrame,
                           x_column: str,
                           y_column: str,
                           intervals: Optional[List[Tuple[float, float]]] = None,
                           interval_count: int = 10) -> List[IntervalStats]:
        """
        区间统计
        
        Args:
            df: 数据框
            x_column: X 轴列（用于划分区间）
            y_column: Y 轴列（用于统计）
            intervals: 预定义的区间列表 [(start, end), ...]
            interval_count: 自动划分的区间数量
            
        Returns:
            区间统计结果列表
        """
        if x_column not in df.columns or y_column not in df.columns:
            return []
            
        data = df[[x_column, y_column]].dropna()
        
        if len(data) == 0:
            return []
            
        # 自动生成区间
        if intervals is None:
            x_min = data[x_column].min()
            x_max = data[x_column].max()
            interval_size = (x_max - x_min) / interval_count
            intervals = [(x_min + i * interval_size, x_min + (i + 1) * interval_size) 
                        for i in range(interval_count)]
            
        results = []
        for start, end in intervals:
            mask = (data[x_column] >= start) & (data[x_column] < end)
            subset = data[mask][y_column]
            
            if len(subset) == 0:
                continue
                
            stats_result = IntervalStats(
                start=start,
                end=end,
                count=len(subset),
                mean=subset.mean(),
                std=subset.std(),
                min=subset.min(),
                max=subset.max(),
                median=subset.median(),
                q25=subset.quantile(0.25),
                q75=subset.quantile(0.75)
            )
            results.append(stats_result)
            
        return results
        
    def correlation_analysis(self, df: pd.DataFrame,
                           columns: Optional[List[str]] = None,
                           method: str = 'pearson') -> pd.DataFrame:
        """
        相关性分析
        
        Args:
            df: 数据框
            columns: 要分析的列
            method: 方法 - pearson, spearman, kendall
            
        Returns:
            相关系数矩阵
        """
        cols = columns or df.select_dtypes(include=[np.number]).columns.tolist()
        
        # 过滤有效列
        valid_cols = [c for c in cols if c in df.columns]
        
        if len(valid_cols) < 2:
            return pd.DataFrame()
            
        numeric_df = df[valid_cols].select_dtypes(include=[np.number])
        
        return numeric_df.corr(method=method)
        
    def trend_analysis(self, df: pd.DataFrame,
                      x_column: str,
                      y_column: str,
                      degree: int = 1) -> Dict[str, Any]:
        """
        趋势分析 - 多项式拟合
        
        Args:
            df: 数据框
            x_column: X 轴列
            y_column: Y 轴列
            degree: 多项式次数
            
        Returns:
            拟合结果字典
        """
        if x_column not in df.columns or y_column not in df.columns:
            return {}
            
        data = df[[x_column, y_column]].dropna()
        
        if len(data) < degree + 1:
            return {}
            
        x = data[x_column].values
        y = data[y_column].values
        
        # 多项式拟合
        coeffs = np.polyfit(x, y, degree)
        poly = np.poly1d(coeffs)
        
        # 计算 R²
        y_pred = poly(x)
        ss_res = np.sum((y - y_pred) ** 2)
        ss_tot = np.sum((y - np.mean(y)) ** 2)
        r_squared = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0
        
        # 计算 RMSE
        rmse = np.sqrt(np.mean((y - y_pred) ** 2))
        
        return {
            'coefficients': coeffs.tolist(),
            'polynomial': poly,
            'r_squared': r_squared,
            'rmse': rmse,
            'degree': degree,
        }
        
    def frequency_analysis(self, df: pd.DataFrame,
                          column: str,
                          bins: Optional[int] = None) -> Dict[str, Any]:
        """
        频率分析
        
        Args:
            df: 数据框
            column: 要分析的列
            bins: 分箱数量
            
        Returns:
            频率分析结果
        """
        if column not in df.columns:
            return {}
            
        data = df[column].dropna()
        
        if len(data) == 0:
            return {}
            
        # 自动确定分箱数
        if bins is None:
            bins = min(int(np.sqrt(len(data))), 50)
            
        counts, bin_edges = np.histogram(data, bins=bins)
        
        # 计算概率密度
        hist, _ = np.histogram(data, bins=bins, density=True)
        
        return {
            'counts': counts.tolist(),
            'bin_edges': bin_edges.tolist(),
            'bin_centers': ((bin_edges[:-1] + bin_edges[1:]) / 2).tolist(),
            'probability_density': hist.tolist(),
            'cumulative': np.cumsum(counts).tolist(),
        }
        
    def detect_peaks(self, df: pd.DataFrame,
                    column: str,
                    height: Optional[float] = None,
                    distance: int = 1,
                    prominence: Optional[float] = None) -> pd.DataFrame:
        """
        峰值检测
        
        Args:
            df: 数据框
            column: 要分析的列
            height: 最小峰值高度
            distance: 峰值间最小距离
            prominence: 最小峰值 prominence
            
        Returns:
            峰值信息 DataFrame
        """
        from scipy.signal import find_peaks
        
        if column not in df.columns:
            return pd.DataFrame()
            
        data = df[column].dropna()
        
        if len(data) == 0:
            return pd.DataFrame()
            
        peaks, properties = find_peaks(
            data.values,
            height=height,
            distance=distance,
            prominence=prominence
        )
        
        if len(peaks) == 0:
            return pd.DataFrame()
            
        peak_data = {
            'index': peaks,
            'value': data.iloc[peaks].values,
        }
        
        if 'peak_heights' in properties:
            peak_data['height'] = properties['peak_heights']
        if 'prominences' in properties:
            peak_data['prominence'] = properties['prominences']
            
        return pd.DataFrame(peak_data)
        
    def compare_datasets(self, df1: pd.DataFrame,
                        df2: pd.DataFrame,
                        column: str,
                        test_type: str = 'ttest') -> Dict[str, Any]:
        """
        数据集比较
        
        Args:
            df1: 第一个数据框
            df2: 第二个数据框
            column: 要比较的列
            test_type: 检验类型 - ttest, mannwhitney, ks
            
        Returns:
            比较结果
        """
        if column not in df1.columns or column not in df2.columns:
            return {}
            
        data1 = df1[column].dropna()
        data2 = df2[column].dropna()
        
        if len(data1) == 0 or len(data2) == 0:
            return {}
            
        result = {
            'dataset1': {
                'count': len(data1),
                'mean': data1.mean(),
                'std': data1.std(),
            },
            'dataset2': {
                'count': len(data2),
                'mean': data2.mean(),
                'std': data2.std(),
            },
        }
        
        if test_type == 'ttest':
            statistic, pvalue = stats.ttest_ind(data1, data2)
            result['test'] = 'Independent t-test'
            result['statistic'] = statistic
            result['pvalue'] = pvalue
            
        elif test_type == 'mannwhitney':
            statistic, pvalue = stats.mannwhitneyu(data1, data2)
            result['test'] = 'Mann-Whitney U test'
            result['statistic'] = statistic
            result['pvalue'] = pvalue
            
        elif test_type == 'ks':
            statistic, pvalue = stats.ks_2samp(data1, data2)
            result['test'] = 'Kolmogorov-Smirnov test'
            result['statistic'] = statistic
            result['pvalue'] = pvalue
            
        return result
