from typing import Callable, Any, Optional
from PySide6.QtCore import QThread, Signal, QObject, QThreadPool, QRunnable
import traceback


class WorkerSignal(QObject):
    started = Signal()
    finished = Signal(object)
    error = Signal(str)
    progress = Signal(int, str)


class AsyncWorker(QRunnable):
    def __init__(self, func: Callable, *args, **kwargs):
        super().__init__()
        self.func = func
        self.args = args
        self.kwargs = kwargs
        self.signals = WorkerSignal()
        self._is_cancelled = False
    
    def run(self):
        self.signals.started.emit()
        try:
            if "progress_callback" in self.kwargs:
                self.kwargs["progress_callback"] = self._progress_callback
            result = self.func(*self.args, **self.kwargs)
            if not self._is_cancelled:
                self.signals.finished.emit(result)
        except Exception as e:
            error_msg = f"{str(e)}\n{traceback.format_exc()}"
            self.signals.error.emit(error_msg)
    
    def _progress_callback(self, percent: int, message: str = ""):
        if not self._is_cancelled:
            self.signals.progress.emit(percent, message)
    
    def cancel(self):
        self._is_cancelled = True


class WorkerPool:
    _instance: Optional["WorkerPool"] = None
    
    def __init__(self, max_threads: int = 4):
        self._thread_pool = QThreadPool()
        self._thread_pool.setMaxThreadCount(max_threads)
        self._active_workers = []
    
    @classmethod
    def instance(cls) -> "WorkerPool":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance
    
    def submit(self, func: Callable, *args, 
               on_finished: Callable = None, 
               on_error: Callable = None,
               on_progress: Callable = None,
               **kwargs) -> AsyncWorker:
        worker = AsyncWorker(func, *args, **kwargs)
        
        if on_finished:
            worker.signals.finished.connect(on_finished)
        if on_error:
            worker.signals.error.connect(on_error)
        if on_progress:
            worker.signals.progress.connect(on_progress)
        
        worker.signals.finished.connect(lambda: self._remove_worker(worker))
        worker.signals.error.connect(lambda: self._remove_worker(worker))
        
        self._active_workers.append(worker)
        self._thread_pool.start(worker)
        return worker
    
    def _remove_worker(self, worker: AsyncWorker):
        if worker in self._active_workers:
            self._active_workers.remove(worker)
    
    def cancel_all(self):
        for worker in self._active_workers:
            worker.cancel()
        self._active_workers.clear()
    
    def active_count(self) -> int:
        return len(self._active_workers)
