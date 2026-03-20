from typing import Dict, List, Optional, Callable, Any
from collections import OrderedDict
import pandas as pd
from .models import DataSet, DataColumn, AnalysisResult
import uuid


class DataManager:
    def __init__(self):
        self._datasets: Dict[str, DataSet] = OrderedDict()
        self._analysis_results: Dict[str, AnalysisResult] = OrderedDict()
        self._current_dataset_id: Optional[str] = None
        self._callbacks: Dict[str, List[Callable]] = {
            "dataset_added": [],
            "dataset_removed": [],
            "dataset_updated": [],
            "current_changed": [],
        }
    
    def add_dataset(self, dataset: DataSet) -> str:
        if not dataset.id:
            dataset.id = str(uuid.uuid4())
        self._datasets[dataset.id] = dataset
        self._notify_callbacks("dataset_added", dataset)
        if self._current_dataset_id is None:
            self.set_current_dataset(dataset.id)
        return dataset.id
    
    def remove_dataset(self, dataset_id: str) -> bool:
        if dataset_id in self._datasets:
            dataset = self._datasets.pop(dataset_id)
            self._notify_callbacks("dataset_removed", dataset)
            if self._current_dataset_id == dataset_id:
                ids = list(self._datasets.keys())
                self.set_current_dataset(ids[0] if ids else None)
            return True
        return False
    
    def get_dataset(self, dataset_id: str) -> Optional[DataSet]:
        return self._datasets.get(dataset_id)
    
    def get_current_dataset(self) -> Optional[DataSet]:
        if self._current_dataset_id:
            return self._datasets.get(self._current_dataset_id)
        return None
    
    def set_current_dataset(self, dataset_id: Optional[str]):
        if dataset_id is None or dataset_id in self._datasets:
            self._current_dataset_id = dataset_id
            dataset = self.get_current_dataset()
            self._notify_callbacks("current_changed", dataset)
    
    def get_all_datasets(self) -> List[DataSet]:
        return list(self._datasets.values())
    
    def update_dataset(self, dataset_id: str, data: pd.DataFrame = None, 
                       columns: List[DataColumn] = None):
        dataset = self._datasets.get(dataset_id)
        if dataset:
            if data is not None:
                dataset.data = data
            if columns is not None:
                dataset.columns = columns
            from datetime import datetime
            dataset.modified_at = datetime.now()
            self._notify_callbacks("dataset_updated", dataset)
    
    def add_analysis_result(self, result: AnalysisResult) -> str:
        if not result.id:
            result.id = str(uuid.uuid4())
        self._analysis_results[result.id] = result
        return result.id
    
    def get_analysis_results(self, dataset_id: str = None) -> List[AnalysisResult]:
        if dataset_id:
            return [r for r in self._analysis_results.values() if r.dataset_id == dataset_id]
        return list(self._analysis_results.values())
    
    def register_callback(self, event: str, callback: Callable):
        if event in self._callbacks:
            self._callbacks[event].append(callback)
    
    def unregister_callback(self, event: str, callback: Callable):
        if event in self._callbacks and callback in self._callbacks[event]:
            self._callbacks[event].remove(callback)
    
    def _notify_callbacks(self, event: str, data: Any = None):
        for callback in self._callbacks.get(event, []):
            try:
                callback(data)
            except Exception as e:
                print(f"Callback error for {event}: {e}")
    
    def clear(self):
        self._datasets.clear()
        self._analysis_results.clear()
        self._current_dataset_id = None
