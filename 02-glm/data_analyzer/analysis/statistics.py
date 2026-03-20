from typing import Dict, List, Optional, Tuple, Any, Callable
import pandas as pd
import numpy as np
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class IntervalStats:
    column: str
    start_idx: int
    end_idx: int
    start_value: float
    end_value: float
    count: int
    mean: float
    std: float
    min: float
    max: float
    median: float
    sum: float
    range: float
    variance: float
    rms: float
    peak_to_peak: float
    slope: float = 0.0
    intercept: float = 0.0
    r_squared: float = 0.0
    custom_stats: Dict[str, float] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "column": self.column,
            "start_idx": self.start_idx,
            "end_idx": self.end_idx,
            "start_value": self.start_value,
            "end_value": self.end_value,
            "count": self.count,
            "mean": self.mean,
            "std": self.std,
            "min": self.min,
            "max": self.max,
            "median": self.median,
            "sum": self.sum,
            "range": self.range,
            "variance": self.variance,
            "rms": self.rms,
            "peak_to_peak": self.peak_to_peak,
            "slope": self.slope,
            "intercept": self.intercept,
            "r_squared": self.r_squared,
            "custom_stats": self.custom_stats,
        }


@dataclass
class AnalysisReport:
    id: str
    name: str
    created_at: datetime
    intervals: List[IntervalStats]
    summary: Dict[str, Any]
    parameters: Dict[str, Any]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "created_at": self.created_at.isoformat(),
            "intervals": [i.to_dict() for i in self.intervals],
            "summary": self.summary,
            "parameters": self.parameters,
        }


class IntervalAnalyzer:
    def __init__(self):
        self._progress_callback: Optional[Callable] = None
    
    def set_progress_callback(self, callback: Callable[[int, str], None]):
        self._progress_callback = callback
    
    def _report_progress(self, percent: int, message: str = ""):
        if self._progress_callback:
            self._progress_callback(percent, message)
    
    def analyze_interval(self, data: pd.Series, 
                         start_idx: int, end_idx: int,
                         include_regression: bool = True) -> IntervalStats:
        
        interval_data = data.iloc[start_idx:end_idx + 1].dropna()
        
        if len(interval_data) == 0:
            return None
        
        values = interval_data.values
        x = np.arange(len(values))
        
        stats = IntervalStats(
            column=data.name,
            start_idx=start_idx,
            end_idx=end_idx,
            start_value=float(values[0]),
            end_value=float(values[-1]),
            count=len(values),
            mean=float(np.mean(values)),
            std=float(np.std(values)),
            min=float(np.min(values)),
            max=float(np.max(values)),
            median=float(np.median(values)),
            sum=float(np.sum(values)),
            range=float(np.max(values) - np.min(values)),
            variance=float(np.var(values)),
            rms=float(np.sqrt(np.mean(values ** 2))),
            peak_to_peak=float(np.ptp(values)),
        )
        
        if include_regression and len(values) > 1:
            coeffs = np.polyfit(x, values, 1)
            stats.slope = float(coeffs[0])
            stats.intercept = float(coeffs[1])
            
            y_pred = np.polyval(coeffs, x)
            ss_res = np.sum((values - y_pred) ** 2)
            ss_tot = np.sum((values - np.mean(values)) ** 2)
            stats.r_squared = float(1 - (ss_res / ss_tot)) if ss_tot > 0 else 0.0
        
        return stats
    
    def analyze_multiple_intervals(self, data: pd.DataFrame,
                                   columns: List[str],
                                   intervals: List[Tuple[int, int]],
                                   include_regression: bool = True) -> List[IntervalStats]:
        
        all_stats = []
        total = len(columns) * len(intervals)
        current = 0
        
        for col in columns:
            if col not in data.columns:
                continue
            
            series = data[col]
            if not pd.api.types.is_numeric_dtype(series):
                continue
            
            for start_idx, end_idx in intervals:
                stats = self.analyze_interval(series, start_idx, end_idx, include_regression)
                if stats:
                    all_stats.append(stats)
                
                current += 1
                self._report_progress(int(100 * current / total), f"分析区间 {current}/{total}")
        
        return all_stats
    
    def auto_detect_intervals(self, data: pd.Series,
                              method: str = "threshold",
                              **params) -> List[Tuple[int, int]]:
        
        values = data.dropna().values
        
        if method == "threshold":
            threshold = params.get("threshold", np.mean(values))
            min_duration = params.get("min_duration", 5)
            
            above = values > threshold
            intervals = []
            start = None
            
            for i, is_above in enumerate(above):
                if is_above and start is None:
                    start = i
                elif not is_above and start is not None:
                    if i - start >= min_duration:
                        intervals.append((start, i - 1))
                    start = None
            
            if start is not None and len(values) - start >= min_duration:
                intervals.append((start, len(values) - 1))
            
            return intervals
        
        elif method == "change_point":
            threshold = params.get("threshold", np.std(values))
            min_duration = params.get("min_duration", 5)
            
            diff = np.abs(np.diff(values))
            change_points = np.where(diff > threshold)[0]
            
            intervals = []
            prev = 0
            
            for cp in change_points:
                if cp - prev >= min_duration:
                    intervals.append((prev, cp))
                prev = cp + 1
            
            if len(values) - prev >= min_duration:
                intervals.append((prev, len(values) - 1))
            
            return intervals
        
        elif method == "fixed":
            window_size = params.get("window_size", 100)
            overlap = params.get("overlap", 0)
            
            intervals = []
            start = 0
            
            while start < len(values):
                end = min(start + window_size - 1, len(values) - 1)
                intervals.append((start, end))
                start += window_size - overlap
            
            return intervals
        
        return []
    
    def compare_intervals(self, stats_list: List[IntervalStats]) -> Dict[str, Any]:
        if not stats_list:
            return {}
        
        comparison = {
            "count": len(stats_list),
            "columns": list(set(s.column for s in stats_list)),
            "mean_range": {},
            "mean_std": {},
            "mean_slope": {},
            "overall_mean": {},
            "overall_std": {},
        }
        
        for col in comparison["columns"]:
            col_stats = [s for s in stats_list if s.column == col]
            
            comparison["mean_range"][col] = np.mean([s.range for s in col_stats])
            comparison["mean_std"][col] = np.mean([s.std for s in col_stats])
            comparison["mean_slope"][col] = np.mean([s.slope for s in col_stats])
            comparison["overall_mean"][col] = np.mean([s.mean for s in col_stats])
            comparison["overall_std"][col] = np.std([s.mean for s in col_stats])
        
        return comparison


class StatisticsCalculator:
    @staticmethod
    def calculate_basic_stats(data: pd.Series) -> Dict[str, float]:
        values = data.dropna().values
        
        if len(values) == 0:
            return {}
        
        return {
            "count": len(values),
            "mean": float(np.mean(values)),
            "std": float(np.std(values)),
            "min": float(np.min(values)),
            "max": float(np.max(values)),
            "median": float(np.median(values)),
            "sum": float(np.sum(values)),
            "variance": float(np.var(values)),
            "rms": float(np.sqrt(np.mean(values ** 2))),
            "range": float(np.max(values) - np.min(values)),
            "iqr": float(np.percentile(values, 75) - np.percentile(values, 25)),
            "skewness": float(pd.Series(values).skew()),
            "kurtosis": float(pd.Series(values).kurtosis()),
        }
    
    @staticmethod
    def calculate_percentiles(data: pd.Series, 
                              percentiles: List[float] = None) -> Dict[str, float]:
        if percentiles is None:
            percentiles = [1, 5, 10, 25, 50, 75, 90, 95, 99]
        
        values = data.dropna().values
        
        if len(values) == 0:
            return {}
        
        result = {}
        for p in percentiles:
            result[f"p{p}"] = float(np.percentile(values, p))
        
        return result
    
    @staticmethod
    def calculate_histogram(data: pd.Series, 
                            bins: int = 20) -> Tuple[np.ndarray, np.ndarray]:
        values = data.dropna().values
        return np.histogram(values, bins=bins)
    
    @staticmethod
    def calculate_correlation(data: pd.DataFrame,
                              columns: List[str] = None) -> pd.DataFrame:
        if columns:
            data = data[columns]
        return data.corr()
    
    @staticmethod
    def calculate_rolling_stats(data: pd.Series,
                                window: int = 10) -> pd.DataFrame:
        result = pd.DataFrame(index=data.index)
        
        result["rolling_mean"] = data.rolling(window=window).mean()
        result["rolling_std"] = data.rolling(window=window).std()
        result["rolling_min"] = data.rolling(window=window).min()
        result["rolling_max"] = data.rolling(window=window).max()
        
        return result
    
    @staticmethod
    def detect_peaks(data: pd.Series,
                     height: float = None,
                     distance: int = 1,
                     prominence: float = None) -> Tuple[np.ndarray, Dict]:
        from scipy.signal import find_peaks
        
        values = data.dropna().values
        peaks, properties = find_peaks(
            values,
            height=height,
            distance=distance,
            prominence=prominence
        )
        
        return peaks, properties
    
    @staticmethod
    def calculate_fft(data: pd.Series, 
                      sample_rate: float = 1.0) -> Tuple[np.ndarray, np.ndarray]:
        values = data.dropna().values
        
        n = len(values)
        fft_values = np.fft.fft(values)
        freqs = np.fft.fftfreq(n, 1.0 / sample_rate)
        
        positive_mask = freqs >= 0
        return freqs[positive_mask], np.abs(fft_values[positive_mask])
