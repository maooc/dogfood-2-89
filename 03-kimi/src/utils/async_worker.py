#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
异步工作线程 - 用于大文件处理和批量计算
"""

from PySide6.QtCore import QObject, Signal, QRunnable, QThreadPool, Slot
from typing import Callable, Any, Optional
import traceback


class WorkerSignals(QObject):
    """工作线程信号"""
    finished = Signal(object)  # 完成信号，传递结果
    error = Signal(str)  # 错误信号
    progress = Signal(int, int, str)  # 进度信号 (current, total, message)
    

class Worker(QRunnable):
    """通用工作线程"""
    
    def __init__(self, fn: Callable, *args, **kwargs):
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.signals = WorkerSignals()
        
        # 添加进度回调到 kwargs
        self.kwargs['progress_callback'] = self._report_progress
        
    def _report_progress(self, current: int, total: int, message: str = ""):
        """报告进度"""
        self.signals.progress.emit(current, total, message)
        
    @Slot()
    def run(self):
        """执行工作"""
        try:
            result = self.fn(*self.args, **self.kwargs)
            self.signals.finished.emit(result)
        except Exception as e:
            error_msg = f"{str(e)}\n{traceback.format_exc()}"
            self.signals.error.emit(error_msg)
            

class AsyncTaskManager(QObject):
    """异步任务管理器"""
    
    task_started = Signal(str)
    task_finished = Signal(str, object)
    task_error = Signal(str, str)
    task_progress = Signal(str, int, int, str)
    
    def __init__(self):
        super().__init__()
        self._thread_pool = QThreadPool()
        self._thread_pool.setMaxThreadCount(4)
        self._active_tasks: dict = {}
        
    def submit_task(self, task_id: str, fn: Callable, *args, **kwargs) -> Worker:
        """
        提交异步任务
        
        Args:
            task_id: 任务 ID
            fn: 执行函数
            *args, **kwargs: 函数参数
            
        Returns:
            Worker 对象
        """
        worker = Worker(fn, *args, **kwargs)
        
        # 连接信号
        worker.signals.finished.connect(
            lambda result: self._on_task_finished(task_id, result))
        worker.signals.error.connect(
            lambda error: self._on_task_error(task_id, error))
        worker.signals.progress.connect(
            lambda c, t, m: self._on_task_progress(task_id, c, t, m))
        
        self._active_tasks[task_id] = worker
        self.task_started.emit(task_id)
        
        self._thread_pool.start(worker)
        return worker
        
    def _on_task_finished(self, task_id: str, result: Any):
        """任务完成处理"""
        if task_id in self._active_tasks:
            del self._active_tasks[task_id]
        self.task_finished.emit(task_id, result)
        
    def _on_task_error(self, task_id: str, error: str):
        """任务错误处理"""
        if task_id in self._active_tasks:
            del self._active_tasks[task_id]
        self.task_error.emit(task_id, error)
        
    def _on_task_progress(self, task_id: str, current: int, total: int, message: str):
        """任务进度处理"""
        self.task_progress.emit(task_id, current, total, message)
        
    def cancel_task(self, task_id: str):
        """取消任务（注：实际上无法真正取消运行中的线程）"""
        if task_id in self._active_tasks:
            # 标记为取消状态
            worker = self._active_tasks[task_id]
            # 这里可以设置一个取消标志
            
    def cancel_all(self):
        """取消所有任务"""
        self._active_tasks.clear()
        self._thread_pool.clear()
        
    def wait_for_done(self):
        """等待所有任务完成"""
        self._thread_pool.waitForDone()
        
    def active_task_count(self) -> int:
        """获取活动任务数"""
        return len(self._active_tasks)
        
    def get_active_tasks(self) -> list:
        """获取活动任务列表"""
        return list(self._active_tasks.keys())


# 全局任务管理器实例
_task_manager: Optional[AsyncTaskManager] = None


def get_task_manager() -> AsyncTaskManager:
    """获取全局任务管理器"""
    global _task_manager
    if _task_manager is None:
        _task_manager = AsyncTaskManager()
    return _task_manager
