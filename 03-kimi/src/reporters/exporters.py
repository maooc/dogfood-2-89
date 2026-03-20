#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
报告导出功能 - 支持 Excel、CSV、HTML 等格式
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Callable
from pathlib import Path
from datetime import datetime
import json


class ReportExporter:
    """报告导出器"""
    
    def __init__(self):
        self._progress_callback: Optional[Callable] = None
        
    def set_progress_callback(self, callback: Callable):
        """设置进度回调"""
        self._progress_callback = callback
        
    def _report_progress(self, current: int, total: int, message: str = ""):
        """报告进度"""
        if self._progress_callback:
            self._progress_callback(current, total, message)
            
    def export_to_excel(self, 
                       file_path: str,
                       data_dict: Dict[str, pd.DataFrame],
                       charts: Optional[List[Dict]] = None,
                       metadata: Optional[Dict] = None) -> bool:
        """
        导出到 Excel
        
        Args:
            file_path: 输出文件路径
            data_dict: {sheet_name: DataFrame} 字典
            charts: 图表配置列表
            metadata: 元数据
            
        Returns:
            是否成功
        """
        try:
            self._report_progress(0, 100, "开始导出 Excel...")
            
            with pd.ExcelWriter(file_path, engine='xlsxwriter') as writer:
                workbook = writer.book
                
                # 创建格式
                header_format = workbook.add_format({
                    'bold': True,
                    'bg_color': '#4472C4',
                    'font_color': 'white',
                    'border': 1
                })
                
                cell_format = workbook.add_format({'border': 1})
                
                total_sheets = len(data_dict)
                for idx, (sheet_name, df) in enumerate(data_dict.items()):
                    self._report_progress(
                        int(idx / total_sheets * 80),
                        100,
                        f"正在写入工作表: {sheet_name}"
                    )
                    
                    # 写入数据
                    df.to_excel(writer, sheet_name=sheet_name, index=False)
                    
                    # 获取工作表
                    worksheet = writer.sheets[sheet_name]
                    
                    # 设置列宽
                    for i, col in enumerate(df.columns):
                        max_len = max(
                            df[col].astype(str).map(len).max(),
                            len(str(col))
                        ) + 2
                        worksheet.set_column(i, i, min(max_len, 50))
                        
                    # 添加表头格式
                    for col_num, value in enumerate(df.columns.values):
                        worksheet.write(0, col_num, value, header_format)
                        
                # 添加元数据工作表
                if metadata:
                    self._report_progress(90, 100, "添加元数据...")
                    meta_df = pd.DataFrame([
                        {'Key': k, 'Value': str(v)}
                        for k, v in metadata.items()
                    ])
                    meta_df.to_excel(writer, sheet_name='元数据', index=False)
                    
                self._report_progress(100, 100, "导出完成")
                
            return True
            
        except Exception as e:
            print(f"导出 Excel 失败: {e}")
            return False
            
    def export_to_csv(self,
                     file_path: str,
                     df: pd.DataFrame,
                     encoding: str = 'utf-8-sig',
                     sep: str = ',') -> bool:
        """
        导出到 CSV
        
        Args:
            file_path: 输出文件路径
            df: 数据框
            encoding: 编码
            sep: 分隔符
            
        Returns:
            是否成功
        """
        try:
            self._report_progress(0, 100, "开始导出 CSV...")
            
            df.to_csv(file_path, index=False, encoding=encoding, sep=sep)
            
            self._report_progress(100, 100, "导出完成")
            return True
            
        except Exception as e:
            print(f"导出 CSV 失败: {e}")
            return False
            
    def export_statistics_report(self,
                                file_path: str,
                                stats_df: pd.DataFrame,
                                interval_stats: Optional[List] = None,
                                metadata: Optional[Dict] = None) -> bool:
        """
        导出统计报告
        
        Args:
            file_path: 输出文件路径
            stats_df: 描述统计 DataFrame
            interval_stats: 区间统计结果列表
            metadata: 元数据
            
        Returns:
            是否成功
        """
        try:
            ext = Path(file_path).suffix.lower()
            
            if ext == '.xlsx':
                data_dict = {'描述统计': stats_df}
                
                if interval_stats:
                    interval_df = pd.DataFrame([s.to_dict() for s in interval_stats])
                    data_dict['区间统计'] = interval_df
                    
                return self.export_to_excel(file_path, data_dict, metadata=metadata)
                
            elif ext == '.csv':
                return self.export_to_csv(file_path, stats_df)
                
            elif ext == '.html':
                return self._export_stats_to_html(file_path, stats_df, interval_stats, metadata)
                
            else:
                print(f"不支持的文件格式: {ext}")
                return False
                
        except Exception as e:
            print(f"导出统计报告失败: {e}")
            return False
            
    def _export_stats_to_html(self,
                             file_path: str,
                             stats_df: pd.DataFrame,
                             interval_stats: Optional[List],
                             metadata: Optional[Dict]) -> bool:
        """导出统计报告为 HTML"""
        try:
            html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>数据分析报告</title>
    <style>
        body {{
            font-family: Arial, sans-serif;
            margin: 20px;
            background-color: #f5f5f5;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background-color: white;
            padding: 20px;
            box-shadow: 0 0 10px rgba(0,0,0,0.1);
        }}
        h1 {{
            color: #333;
            border-bottom: 2px solid #4472C4;
            padding-bottom: 10px;
        }}
        h2 {{
            color: #4472C4;
            margin-top: 30px;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
        }}
        th, td {{
            border: 1px solid #ddd;
            padding: 8px;
            text-align: left;
        }}
        th {{
            background-color: #4472C4;
            color: white;
        }}
        tr:nth-child(even) {{
            background-color: #f9f9f9;
        }}
        .metadata {{
            background-color: #f0f0f0;
            padding: 15px;
            border-radius: 5px;
            margin-bottom: 20px;
        }}
        .metadata-item {{
            margin: 5px 0;
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>数据分析报告</h1>
        <p>生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
"""
            
            # 元数据
            if metadata:
                html_content += '<div class="metadata">\n<h2>元数据</h2>\n'
                for key, value in metadata.items():
                    html_content += f'<div class="metadata-item"><strong>{key}:</strong> {value}</div>\n'
                html_content += '</div>\n'
                
            # 描述统计
            html_content += '<h2>描述统计</h2>\n'
            html_content += stats_df.to_html(index=False, classes='stats-table')
            
            # 区间统计
            if interval_stats:
                html_content += '<h2>区间统计</h2>\n'
                interval_df = pd.DataFrame([s.to_dict() for s in interval_stats])
                html_content += interval_df.to_html(index=False, classes='interval-table')
                
            html_content += """
    </div>
</body>
</html>
"""
            
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(html_content)
                
            return True
            
        except Exception as e:
            print(f"导出 HTML 失败: {e}")
            return False
            
    def export_comparison_report(self,
                                file_path: str,
                                comparison_result: Dict,
                                df1_name: str = "数据集1",
                                df2_name: str = "数据集2") -> bool:
        """
        导出对比报告
        
        Args:
            file_path: 输出文件路径
            comparison_result: 对比结果字典
            df1_name: 第一个数据集名称
            df2_name: 第二个数据集名称
            
        Returns:
            是否成功
        """
        try:
            ext = Path(file_path).suffix.lower()
            
            if ext == '.html':
                html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>数据对比报告</title>
    <style>
        body {{
            font-family: Arial, sans-serif;
            margin: 20px;
            background-color: #f5f5f5;
        }}
        .container {{
            max-width: 800px;
            margin: 0 auto;
            background-color: white;
            padding: 20px;
            box-shadow: 0 0 10px rgba(0,0,0,0.1);
        }}
        h1 {{
            color: #333;
            border-bottom: 2px solid #4472C4;
            padding-bottom: 10px;
        }}
        .dataset-info {{
            background-color: #f0f0f0;
            padding: 15px;
            margin: 10px 0;
            border-radius: 5px;
        }}
        .test-result {{
            background-color: #e8f4f8;
            padding: 15px;
            margin: 10px 0;
            border-radius: 5px;
        }}
        .significant {{
            color: #d9534f;
            font-weight: bold;
        }}
        .not-significant {{
            color: #5cb85c;
            font-weight: bold;
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>数据对比报告</h1>
        <p>生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        
        <div class="dataset-info">
            <h3>{df1_name}</h3>
            <p>样本数: {comparison_result.get('dataset1', {}).get('count', 'N/A')}</p>
            <p>均值: {comparison_result.get('dataset1', {}).get('mean', 'N/A'):.4f}</p>
            <p>标准差: {comparison_result.get('dataset1', {}).get('std', 'N/A'):.4f}</p>
        </div>
        
        <div class="dataset-info">
            <h3>{df2_name}</h3>
            <p>样本数: {comparison_result.get('dataset2', {}).get('count', 'N/A')}</p>
            <p>均值: {comparison_result.get('dataset2', {}).get('mean', 'N/A'):.4f}</p>
            <p>标准差: {comparison_result.get('dataset2', {}).get('std', 'N/A'):.4f}</p>
        </div>
        
        <div class="test-result">
            <h3>统计检验结果</h3>
            <p>检验方法: {comparison_result.get('test', 'N/A')}</p>
            <p>统计量: {comparison_result.get('statistic', 'N/A'):.4f}</p>
            <p>P值: {comparison_result.get('pvalue', 'N/A'):.4f}</p>
            <p class="{'significant' if comparison_result.get('pvalue', 1) < 0.05 else 'not-significant'}">
                结论: {'存在显著差异' if comparison_result.get('pvalue', 1) < 0.05 else '无显著差异'}
            </p>
        </div>
    </div>
</body>
</html>
"""
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(html_content)
                return True
            else:
                # 导出为 Excel
                data = {
                    '统计量': [df1_name, df2_name],
                    '样本数': [
                        comparison_result.get('dataset1', {}).get('count'),
                        comparison_result.get('dataset2', {}).get('count')
                    ],
                    '均值': [
                        comparison_result.get('dataset1', {}).get('mean'),
                        comparison_result.get('dataset2', {}).get('mean')
                    ],
                    '标准差': [
                        comparison_result.get('dataset1', {}).get('std'),
                        comparison_result.get('dataset2', {}).get('std')
                    ]
                }
                df = pd.DataFrame(data)
                return self.export_to_excel(file_path, {'对比结果': df})
                
        except Exception as e:
            print(f"导出对比报告失败: {e}")
            return False
