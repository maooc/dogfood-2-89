#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
实验数据分析系统 - 主入口
面向测试工程师的专业数据分析工具
"""
import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QTranslator, QLocale
from PySide6.QtGui import QFont, QIcon

# 导入主窗口
from app.widgets.main_window import MainWindow

def setup_environment():
    """设置运行环境"""
    # 设置matplotlib后端
    try:
        import matplotlib
        matplotlib.use('Agg')  # 使用非交互后端
    except ImportError:
        pass
    
    # 设置pandas显示选项
    try:
        import pandas as pd
        pd.set_option('display.max_columns', None)
        pd.set_option('display.width', None)
        pd.set_option('display.float_format', '{:.6f}'.format)
    except ImportError:
        pass

def main():
    """主函数"""
    setup_environment()
    
    # 创建应用
    app = QApplication(sys.argv)
    app.setApplicationName("实验数据分析系统")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("DataAnalysis")
    
    # 设置应用字体
    font = QFont("Microsoft YaHei", 9)
    app.setFont(font)
    
    # 设置窗口图标
    # app.setWindowIcon(QIcon(":/icons/app_icon.png"))
    
    # 创建主窗口
    main_window = MainWindow()
    main_window.show()
    
    # 运行应用
    return app.exec()

if __name__ == "__main__":
    sys.exit(main())
