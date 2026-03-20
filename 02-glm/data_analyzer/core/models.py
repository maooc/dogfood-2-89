from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime
import pandas as pd
import numpy as np


@dataclass
class DataColumn:
    name: str
    dtype: str
    original_name: str = ""
    mapped_name: str = ""
    unit: str = ""
    is_time_column: bool = False
    is_primary_y: bool = True
    visible: bool = True
    color: str = ""
    
    def __post_init__(self):
        if not self.original_name:
            self.original_name = self.name
        if not self.mapped_name:
            self.mapped_name = self.name


@dataclass
class DataSet:
    id: str
    name: str
    source_path: str
    data: pd.DataFrame
    columns: List[DataColumn] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    modified_at: datetime = field(default_factory=datetime.now)
    
    def __post_init__(self):
        if not self.columns and self.data is not None:
            self._init_columns()
    
    def _init_columns(self):
        self.columns = []
        for col in self.data.columns:
            dtype = str(self.data[col].dtype)
            dc = DataColumn(name=col, dtype=dtype)
            self.columns.append(dc)
    
    def get_column(self, name: str) -> Optional[DataColumn]:
        for col in self.columns:
            if col.name == name or col.mapped_name == name:
                return col
        return None
    
    def get_time_column(self) -> Optional[DataColumn]:
        for col in self.columns:
            if col.is_time_column:
                return col
        return None
    
    def get_preview(self, rows: int = 100) -> pd.DataFrame:
        return self.data.head(rows)
    
    def get_stats(self) -> Dict[str, Any]:
        stats = {}
        for col in self.data.columns:
            col_data = self.data[col]
            if pd.api.types.is_numeric_dtype(col_data):
                stats[col] = {
                    "count": int(col_data.count()),
                    "mean": float(col_data.mean()) if not col_data.empty else None,
                    "std": float(col_data.std()) if not col_data.empty else None,
                    "min": float(col_data.min()) if not col_data.empty else None,
                    "max": float(col_data.max()) if not col_data.empty else None,
                    "median": float(col_data.median()) if not col_data.empty else None,
                }
        return stats


@dataclass
class AnalysisResult:
    id: str
    name: str
    dataset_id: str
    analysis_type: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    results: Dict[str, Any] = field(default_factory=dict)
    statistics: Dict[str, float] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "dataset_id": self.dataset_id,
            "analysis_type": self.analysis_type,
            "parameters": self.parameters,
            "results": self.results,
            "statistics": self.statistics,
            "created_at": self.created_at.isoformat(),
        }
