#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
辅助工具函数
"""
import pandas as pd
import numpy as np
from typing import Optional, Dict, List, Any, Tuple
from PySide6.QtWidgets import QMessageBox
from PySide6.QtCore import Qt

def show_message_box(parent, title: str, message: str, 
                     icon=QMessageBox.Information, buttons=QMessageBox.Ok):
    """显示消息框"""
    msg_box = QMessageBox(parent)
    msg_box.setWindowTitle(title)
    msg_box.setText(message)
    msg_box.setIcon(icon)
    msg_box.setStandardButtons(buttons)
    return msg_box.exec()

def show_error_message(parent, title: str, message: str):
    """显示错误消息"""
    show_message_box(parent, title, message, QMessageBox.Critical)

def show_warning_message(parent, title: str, message: str):
    """显示警告消息"""
    show_message_box(parent, title, message, QMessageBox.Warning)

def show_question_message(parent, title: str, message: str) -> bool:
    """显示确认对话框"""
    result = show_message_box(parent, title, message, 
                              QMessageBox.Question, 
                              QMessageBox.Yes | QMessageBox.No)
    return result == QMessageBox.Yes

def detect_time_column(df: pd.DataFrame) -> Optional[str]:
    """检测时间列"""
    for col in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[col]):
            return col
        # 尝试通过列名判断
        col_lower = col.lower()
        if any(keyword in col_lower for keyword in ['time', '日期', '时间', 'timestamp', 'dt']):
            try:
                pd.to_datetime(df[col])
                return col
            except:
                pass
    return None

def detect_numeric_columns(df: pd.DataFrame) -> List[str]:
    """检测数值列"""
    return df.select_dtypes(include=[np.number]).columns.tolist()

def format_number(value: float, precision: int = 4) -> str:
    """格式化数字显示"""
    if abs(value) < 1e-4 and value != 0:
        return f"{value:.4e}"
    return f"{value:.{precision}f}"

def get_file_extension(file_path: str) -> str:
    """获取文件扩展名"""
    return file_path.split('.')[-1].lower() if '.' in file_path else ''

def get_filename_without_ext(file_path: str) -> str:
    """获取不带扩展名的文件名"""
    import os
    return os.path.splitext(os.path.basename(file_path))[0]

def create_output_path(input_path: str, suffix: str, ext: str) -> str:
    """生成输出路径"""
    import os
    dir_name = os.path.dirname(input_path)
    base_name = get_filename_without_ext(input_path)
    new_name = f"{base_name}_{suffix}.{ext}"
    return os.path.join(dir_name, new_name)

def get_memory_usage(df: pd.DataFrame) -> str:
    """获取DataFrame内存使用情况"""
    memory_usage = df.memory_usage(deep=True).sum()
    if memory_usage < 1024:
        return f"{memory_usage} B"
    elif memory_usage < 1024 * 1024:
        return f"{memory_usage / 1024:.2f} KB"
    elif memory_usage < 1024 * 1024 * 1024:
        return f"{memory_usage / (1024 * 1024):.2f} MB"
    else:
        return f"{memory_usage / (1024 * 1024 * 1024):.2f} GB"
