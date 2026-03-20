from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, Callable, List
import pandas as pd
from pathlib import Path


class BaseImporter(ABC):
    name: str = "Base Importer"
    extensions: List[str] = []
    
    def __init__(self):
        self._progress_callback: Optional[Callable] = None
    
    def set_progress_callback(self, callback: Callable[[int, str], None]):
        self._progress_callback = callback
    
    def _report_progress(self, percent: int, message: str = ""):
        if self._progress_callback:
            self._progress_callback(percent, message)
    
    @abstractmethod
    def can_import(self, file_path: str) -> bool:
        pass
    
    @abstractmethod
    def import_data(self, file_path: str, **options) -> pd.DataFrame:
        pass
    
    def get_preview(self, file_path: str, rows: int = 100, **options) -> pd.DataFrame:
        pass
    
    def get_file_info(self, file_path: str) -> Dict[str, Any]:
        path = Path(file_path)
        return {
            "name": path.name,
            "path": str(path.absolute()),
            "size": path.stat().st_size if path.exists() else 0,
            "extension": path.suffix.lower(),
        }


class ImporterRegistry:
    _importers: Dict[str, type] = {}
    
    @classmethod
    def register(cls, importer_class: type):
        instance = importer_class()
        for ext in importer_class.extensions:
            cls._importers[ext.lower()] = importer_class
        return importer_class
    
    @classmethod
    def get_importer(cls, file_path: str) -> Optional[BaseImporter]:
        ext = Path(file_path).suffix.lower()
        importer_class = cls._importers.get(ext)
        if importer_class:
            return importer_class()
        return None
    
    @classmethod
    def get_supported_extensions(cls) -> List[str]:
        return list(cls._importers.keys())
    
    @classmethod
    def get_all_importers(cls) -> List[type]:
        return list(set(cls._importers.values()))
