from typing import Dict, List, Optional, Any
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime
import json
import os


class ReportExporter:
    def __init__(self):
        self._template_vars: Dict[str, Any] = {}
    
    def set_template_var(self, name: str, value: Any):
        self._template_vars[name] = value
    
    def export_to_html(self, output_path: str, 
                       data: pd.DataFrame = None,
                       stats: Dict[str, Any] = None,
                       charts: List[str] = None,
                       title: str = "数据分析报告",
                       **kwargs):
        
        html_content = self._generate_html_report(
            data=data,
            stats=stats,
            charts=charts or [],
            title=title,
            **kwargs
        )
        
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html_content)
    
    def export_to_excel(self, output_path: str,
                        data: pd.DataFrame = None,
                        stats: Dict[str, Any] = None,
                        sheets: Dict[str, pd.DataFrame] = None):
        
        with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
            if data is not None:
                data.to_excel(writer, sheet_name="数据", index=False)
            
            if stats:
                stats_df = self._stats_to_dataframe(stats)
                stats_df.to_excel(writer, sheet_name="统计", index=False)
            
            if sheets:
                for sheet_name, df in sheets.items():
                    df.to_excel(writer, sheet_name=sheet_name[:31], index=False)
    
    def export_to_csv(self, output_path: str, data: pd.DataFrame, **kwargs):
        data.to_csv(output_path, index=False, encoding="utf-8-sig", **kwargs)
    
    def export_to_json(self, output_path: str, 
                       data: pd.DataFrame = None,
                       stats: Dict[str, Any] = None,
                       metadata: Dict[str, Any] = None):
        
        export_data = {
            "export_time": datetime.now().isoformat(),
            "metadata": metadata or {},
        }
        
        if data is not None:
            export_data["data"] = data.to_dict(orient="records")
        
        if stats:
            export_data["statistics"] = stats
        
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(export_data, f, ensure_ascii=False, indent=2, default=str)
    
    def _generate_html_report(self, data: pd.DataFrame, stats: Dict[str, Any],
                              charts: List[str], title: str, **kwargs) -> str:
        
        html_parts = [
            "<!DOCTYPE html>",
            "<html lang='zh-CN'>",
            "<head>",
            "    <meta charset='UTF-8'>",
            f"    <title>{title}</title>",
            "    <style>",
            self._get_html_styles(),
            "    </style>",
            "</head>",
            "<body>",
            f"    <h1>{title}</h1>",
            f"    <p class='timestamp'>生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>",
        ]
        
        if kwargs.get("summary"):
            html_parts.append("    <div class='section'>")
            html_parts.append("        <h2>摘要</h2>")
            html_parts.append(f"        <p>{kwargs['summary']}</p>")
            html_parts.append("    </div>")
        
        if stats:
            html_parts.append("    <div class='section'>")
            html_parts.append("        <h2>统计信息</h2>")
            html_parts.append(self._stats_to_html_table(stats))
            html_parts.append("    </div>")
        
        if charts:
            html_parts.append("    <div class='section'>")
            html_parts.append("        <h2>图表</h2>")
            for i, chart_path in enumerate(charts):
                if os.path.exists(chart_path):
                    import base64
                    with open(chart_path, "rb") as f:
                        img_data = base64.b64encode(f.read()).decode()
                    html_parts.append(f"        <img src='data:image/png;base64,{img_data}' alt='Chart {i+1}'>")
            html_parts.append("    </div>")
        
        if data is not None and kwargs.get("include_data", False):
            html_parts.append("    <div class='section'>")
            html_parts.append("        <h2>数据预览</h2>")
            html_parts.append(self._dataframe_to_html_table(data.head(100)))
            html_parts.append("    </div>")
        
        html_parts.extend([
            "</body>",
            "</html>"
        ])
        
        return "\n".join(html_parts)
    
    def _get_html_styles(self) -> str:
        return """
            body {
                font-family: 'Microsoft YaHei', Arial, sans-serif;
                margin: 20px;
                background-color: #f5f5f5;
            }
            h1 {
                color: #333;
                border-bottom: 2px solid #007bff;
                padding-bottom: 10px;
            }
            h2 {
                color: #555;
                margin-top: 30px;
            }
            .timestamp {
                color: #888;
                font-size: 0.9em;
            }
            .section {
                background-color: white;
                padding: 20px;
                margin: 20px 0;
                border-radius: 5px;
                box-shadow: 0 2px 5px rgba(0,0,0,0.1);
            }
            table {
                border-collapse: collapse;
                width: 100%;
                margin-top: 10px;
            }
            th, td {
                border: 1px solid #ddd;
                padding: 8px;
                text-align: left;
            }
            th {
                background-color: #007bff;
                color: white;
            }
            tr:nth-child(even) {
                background-color: #f9f9f9;
            }
            tr:hover {
                background-color: #f1f1f1;
            }
            img {
                max-width: 100%;
                margin: 10px 0;
                border: 1px solid #ddd;
            }
        """
    
    def _stats_to_html_table(self, stats: Dict[str, Any]) -> str:
        rows = []
        for col, col_stats in stats.items():
            if isinstance(col_stats, dict):
                for stat_name, value in col_stats.items():
                    if isinstance(value, float):
                        value = f"{value:.4g}"
                    rows.append(f"<tr><td>{col}</td><td>{stat_name}</td><td>{value}</td></tr>")
        
        if not rows:
            return "<p>无统计数据</p>"
        
        return f"""
            <table>
                <tr><th>列名</th><th>统计项</th><th>值</th></tr>
                {''.join(rows)}
            </table>
        """
    
    def _dataframe_to_html_table(self, df: pd.DataFrame) -> str:
        if df.empty:
            return "<p>无数据</p>"
        
        headers = "".join(f"<th>{col}</th>" for col in df.columns)
        rows = []
        
        for _, row in df.iterrows():
            cells = "".join(f"<td>{self._format_cell(v)}</td>" for v in row)
            rows.append(f"<tr>{cells}</tr>")
        
        return f"""
            <table>
                <tr>{headers}</tr>
                {''.join(rows)}
            </table>
        """
    
    def _format_cell(self, value) -> str:
        if pd.isna(value):
            return ""
        elif isinstance(value, float):
            return f"{value:.4g}"
        elif isinstance(value, datetime):
            return value.strftime("%Y-%m-%d %H:%M:%S")
        else:
            return str(value)
    
    def _stats_to_dataframe(self, stats: Dict[str, Any]) -> pd.DataFrame:
        rows = []
        for col, col_stats in stats.items():
            if isinstance(col_stats, dict):
                row = {"列名": col}
                row.update(col_stats)
                rows.append(row)
        
        if rows:
            return pd.DataFrame(rows)
        return pd.DataFrame()


class PDFExporter:
    def __init__(self):
        pass
    
    def export(self, output_path: str, 
               data: pd.DataFrame = None,
               stats: Dict[str, Any] = None,
               charts: List[str] = None,
               title: str = "数据分析报告"):
        
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, Image
            from reportlab.lib.units import inch
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
            
            doc = SimpleDocTemplate(output_path, pagesize=A4)
            styles = getSampleStyleSheet()
            
            elements = []
            
            elements.append(Paragraph(title, styles["Title"]))
            elements.append(Paragraph(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", styles["Normal"]))
            elements.append(Spacer(1, 0.2 * inch))
            
            if stats:
                elements.append(Paragraph("统计信息", styles["Heading2"]))
                table_data = self._stats_to_table_data(stats)
                if table_data:
                    t = Table(table_data)
                    elements.append(t)
                elements.append(Spacer(1, 0.2 * inch))
            
            if charts:
                elements.append(Paragraph("图表", styles["Heading2"]))
                for chart_path in charts:
                    if os.path.exists(chart_path):
                        img = Image(chart_path, width=6*inch, height=4*inch)
                        elements.append(img)
                        elements.append(Spacer(1, 0.1 * inch))
            
            if data is not None:
                elements.append(Paragraph("数据预览", styles["Heading2"]))
                table_data = self._dataframe_to_table_data(data.head(20))
                if table_data:
                    t = Table(table_data)
                    elements.append(t)
            
            doc.build(elements)
            
        except ImportError:
            raise ImportError("PDF导出需要安装 reportlab 库: pip install reportlab")
    
    def _stats_to_table_data(self, stats: Dict[str, Any]) -> List[List[str]]:
        data = [["列名", "统计项", "值"]]
        for col, col_stats in stats.items():
            if isinstance(col_stats, dict):
                for stat_name, value in col_stats.items():
                    if isinstance(value, float):
                        value = f"{value:.4g}"
                    data.append([col, stat_name, str(value)])
        return data
    
    def _dataframe_to_table_data(self, df: pd.DataFrame) -> List[List[str]]:
        data = [list(df.columns)]
        for _, row in df.iterrows():
            data.append([str(v) if not pd.isna(v) else "" for v in row])
        return data
