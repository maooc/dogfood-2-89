#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
导入测试脚本 - 验证所有模块是否能正确导入
"""
import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

print("=" * 60)
print("模块导入测试")
print("=" * 60)

# 测试核心模块
modules_to_test = [
    ("app.core.data_importer", ["DataImporter", "DataSourceFactory"]),
    ("app.core.data_processor", ["DataProcessor", "ProcessingPipeline"]),
    ("app.core.chart_manager", ["ChartManager", "CurveManager"]),
    ("app.core.report_exporter", ["ReportExporter", "ReportData"]),
    ("app.widgets.import_widget", ["ImportWidget"]),
    ("app.widgets.processing_widget", ["ProcessingWidget"]),
    ("app.widgets.chart_widget", ["ChartWidget", "CurveListItemWidget"]),
    ("app.widgets.analysis_report_widget", ["AnalysisReportWidget", "IntervalStatisticsWidget"]),
    ("app.widgets.main_window", ["MainWindow"]),
]

all_passed = True
for module_name, classes in modules_to_test:
    try:
        module = __import__(module_name, fromlist=classes)
        for cls in classes:
            if hasattr(module, cls):
                print(f"✓ {module_name}.{cls}")
            else:
                print(f"✗ {module_name}.{cls} - 类不存在")
                all_passed = False
    except ImportError as e:
        print(f"✗ {module_name} - 导入失败: {e}")
        all_passed = False
    except Exception as e:
        print(f"✗ {module_name} - 错误: {e}")
        all_passed = False

print("=" * 60)
if all_passed:
    print("所有模块导入成功!")
else:
    print("部分模块导入失败!")
print("=" * 60)
