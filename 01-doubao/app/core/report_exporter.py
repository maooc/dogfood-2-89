#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
报告导出核心模块 - 支持HTML、PDF、Excel、CSV格式
"""
import os
import pandas as pd
import numpy as np
from typing import Optional, Dict, List, Any, Tuple
from datetime import datetime
from PySide6.QtCore import QObject, Signal, Slot, QRunnable, QThreadPool
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg as FigureCanvas
import matplotlib.pyplot as plt

# 设置matplotlib后端
plt.switch_backend('Agg')

class ReportData:
    """报告数据容器"""
    
    def __init__(self, title: str = "数据分析报告", content: str = "",
                 data: Optional[pd.DataFrame] = None, include_chart: bool = True,
                 include_stats: bool = True, include_raw: bool = False,
                 region: Optional[Tuple[float, float]] = None,
                 selected_metrics: Optional[List[str]] = None,
                 chart_data: Optional[Dict[str, np.ndarray]] = None):
        self.title = title
        self.content = content
        self.data = data
        self.include_chart = include_chart
        self.include_stats = include_stats
        self.include_raw = include_raw
        self.region = region
        self.selected_metrics = selected_metrics or ['mean', 'std', 'min', 'max']
        self.chart_data = chart_data
        self.statistics: Optional[Dict[str, Dict[str, float]]] = None

class ChartGenerator:
    """图表生成器 - 使用matplotlib生成报告用图表"""
    
    @staticmethod
    def generate_line_chart(x_data: np.ndarray, y_data_list: List[np.ndarray],
                          labels: List[str], title: str = "", x_label: str = "X",
                          y_label: str = "Y", figsize: Tuple[int, int] = (10, 6),
                          dpi: int = 100) -> Figure:
        """生成折线图"""
        fig = Figure(figsize=figsize, dpi=dpi)
        canvas = FigureCanvas(fig)
        ax = fig.add_subplot(111)
        
        # 设置样式
        ax.set_facecolor('white')
        fig.patch.set_facecolor('white')
        
        # 颜色循环
        colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd',
                  '#8c564b', '#e377c2', '#7f7f7f', '#bcbd22', '#17becf']
        
        # 绘制曲线
        for i, (y_data, label) in enumerate(zip(y_data_list, labels)):
            color = colors[i % len(colors)]
            ax.plot(x_data, y_data, label=label, color=color, linewidth=2, alpha=0.8)
        
        # 设置标题和标签
        ax.set_title(title, fontsize=14, pad=20)
        ax.set_xlabel(x_label, fontsize=12)
        ax.set_ylabel(y_label, fontsize=12)
        
        # 设置网格
        ax.grid(True, linestyle='--', alpha=0.6)
        
        # 设置图例
        if labels:
            ax.legend(loc='best', fontsize=10)
        
        # 自动调整布局
        fig.tight_layout()
        
        return fig
    
    @staticmethod
    def figure_to_base64(fig: Figure) -> str:
        """将matplotlib图表转换为base64编码"""
        import io
        import base64
        
        buf = io.BytesIO()
        fig.savefig(buf, format='png', dpi=100, bbox_inches='tight')
        buf.seek(0)
        img_str = base64.b64encode(buf.read()).decode('utf-8')
        return img_str

class HTMLReportGenerator:
    """HTML报告生成器"""
    
    @staticmethod
    def generate(report_data: ReportData) -> str:
        """生成HTML报告"""
        html_parts = []
        
        # HTML头部
        html_parts.append("""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>
        body {{
            font-family: 'Microsoft YaHei', Arial, sans-serif;
            margin: 0;
            padding: 20px;
            background-color: #f5f5f5;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background-color: white;
            padding: 30px;
            border-radius: 8px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        h1 {{
            color: #333;
            text-align: center;
            border-bottom: 3px solid #1f77b4;
            padding-bottom: 15px;
        }}
        .section {{
            margin: 25px 0;
        }}
        .section h2 {{
            color: #1f77b4;
            border-left: 4px solid #1f77b4;
            padding-left: 12px;
        }}
        .content {{
            line-height: 1.8;
            color: #555;
            padding: 10px;
            background-color: #f9f9f9;
            border-radius: 4px;
        }}
        .chart-container {{
            text-align: center;
            margin: 20px 0;
        }}
        .chart-container img {{
            max-width: 100%;
            height: auto;
            border: 1px solid #ddd;
            border-radius: 4px;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 15px 0;
        }}
        th, td {{
            border: 1px solid #ddd;
            padding: 12px;
            text-align: right;
        }}
        th {{
            background-color: #1f77b4;
            color: white;
            font-weight: bold;
        }}
        tr:nth-child(even) {{
            background-color: #f9f9f9;
        }}
        tr:hover {{
            background-color: #f0f0f0;
        }}
        .stats-table th:first-child,
        .stats-table td:first-child {{
            text-align: left;
            font-weight: bold;
            background-color: #e8f4f8;
        }}
        .raw-data {{
            max-height: 300px;
            overflow: auto;
        }}
        .footer {{
            text-align: center;
            margin-top: 30px;
            padding-top: 15px;
            border-top: 1px solid #ddd;
            color: #888;
            font-size: 12px;
        }}
        .region-info {{
            background-color: #e8f4f8;
            padding: 10px;
            border-radius: 4px;
            margin: 10px 0;
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>{title}</h1>
        <div class="footer">生成时间: {generate_time}</div>
""".format(title=report_data.title, generate_time=datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        
        # 报告内容
        if report_data.content:
            html_parts.append("""
        <div class="section">
            <h2>报告摘要</h2>
            <div class="content">{content}</div>
        </div>
""".format(content=report_data.content.replace('\n', '<br>')))
        
        # 区间信息
        if report_data.region:
            start, end = report_data.region
            html_parts.append("""
        <div class="section">
            <h2>分析区间</h2>
            <div class="region-info">
                <strong>X轴区间:</strong> [{start:.6f}, {end:.6f}]
            </div>
        </div>
""".format(start=start, end=end))
        
        # 图表
        if report_data.include_chart and report_data.chart_data:
            # 生成图表
            x_data = None
            y_data_list = []
            labels = []
            
            for label, data in report_data.chart_data.items():
                if x_data is None:
                    x_data = data[:, 0]
                y_data_list.append(data[:, 1])
                labels.append(label)
            
            if x_data is not None and y_data_list:
                fig = ChartGenerator.generate_line_chart(
                    x_data, y_data_list, labels, title=report_data.title
                )
                img_str = ChartGenerator.figure_to_base64(fig)
                
                html_parts.append("""
        <div class="section">
            <h2>数据图表</h2>
            <div class="chart-container">
                <img src="data:image/png;base64,{img_data}" alt="数据图表">
            </div>
        </div>
""".format(img_data=img_str))
        
        # 统计数据
        if report_data.include_stats and report_data.statistics:
            stats_html = HTMLReportGenerator._generate_stats_table(report_data.statistics)
            html_parts.append("""
        <div class="section">
            <h2>统计分析</h2>
            {stats_table}
        </div>
""".format(stats_table=stats_html))
        
        # 原始数据摘要
        if report_data.include_raw and report_data.data is not None:
            raw_html = HTMLReportGenerator._generate_raw_data_table(report_data.data.head(50))
            html_parts.append("""
        <div class="section">
            <h2>原始数据摘要</h2>
            <div class="raw-data">
                {raw_table}
            </div>
            <p style="color: #888; font-size: 12px;">（显示前50行数据）</p>
        </div>
""".format(raw_table=raw_html))
        
        # HTML尾部
        html_parts.append("""
    </div>
</body>
</html>
""")
        
        return ''.join(html_parts)
    
    @staticmethod
    def _generate_stats_table(stats: Dict[str, Dict[str, float]]) -> str:
        """生成统计表格HTML"""
        if not stats:
            return "<p>暂无统计数据</p>"
        
        # 获取所有指标
        metrics = list(next(iter(stats.values())).keys())
        columns = list(stats.keys())
        
        html = ['<table class="stats-table"><thead><tr><th>指标</th>']
        
        # 表头
        for col in columns:
            html.append(f'<th>{col}</th>')
        html.append('</tr></thead><tbody>')
        
        # 数据行
        for metric in metrics:
            html.append(f'<tr><td>{metric}</td>')
            for col in columns:
                value = stats[col].get(metric, np.nan)
                if isinstance(value, (float, np.floating)):
                    if np.isnan(value):
                        html.append('<td>NaN</td>')
                    else:
                        html.append(f'<td>{value:.6f}</td>')
                else:
                    html.append(f'<td>{value}</td>')
            html.append('</tr>')
        
        html.append('</tbody></table>')
        return ''.join(html)
    
    @staticmethod
    def _generate_raw_data_table(data: pd.DataFrame) -> str:
        """生成原始数据表格HTML"""
        if data.empty:
            return "<p>暂无数据</p>"
        
        html = ['<table><thead><tr>']
        
        # 表头
        for col in data.columns:
            html.append(f'<th>{col}</th>')
        html.append('</tr></thead><tbody>')
        
        # 数据行
        for _, row in data.iterrows():
            html.append('<tr>')
            for col in data.columns:
                value = row[col]
                if isinstance(value, (float, np.floating)):
                    html.append(f'<td>{value:.6f}</td>')
                else:
                    html.append(f'<td>{value}</td>')
            html.append('</tr>')
        
        html.append('</tbody></table>')
        return ''.join(html)

class ExportWorker(QRunnable):
    """报告导出工作线程"""
    
    def __init__(self, report_data: ReportData, file_path: str, fmt: str = 'html'):
        super().__init__()
        self.report_data = report_data
        self.file_path = file_path
        self.fmt = fmt.lower()
        self.signals = ExportWorkerSignals()
    
    def run(self):
        """执行导出任务"""
        try:
            self.signals.started.emit()
            self.signals.progress.emit(10)
            
            # 预处理：计算统计数据
            if self.report_data.include_stats and self.report_data.data is not None:
                self.report_data.statistics = self._calculate_statistics()
            
            self.signals.progress.emit(30)
            
            # 根据格式导出
            if self.fmt == 'html':
                self._export_html()
            elif self.fmt == 'excel':
                self._export_excel()
            elif self.fmt == 'csv':
                self._export_csv()
            elif self.fmt == 'pdf':
                self._export_pdf()
            else:
                raise ValueError(f"不支持的导出格式: {self.fmt}")
            
            self.signals.progress.emit(100)
            self.signals.finished.emit(self.file_path)
            
        except Exception as e:
            self.signals.error.emit(str(e))
    
    def _calculate_statistics(self) -> Dict[str, Dict[str, float]]:
        """计算统计指标"""
        data = self.report_data.data
        
        # 如果指定了区间，只计算该区间内的数据
        if self.report_data.region and data is not None and len(data.columns) > 0:
            start, end = self.report_data.region
            x_col = data.columns[0]
            if pd.api.types.is_numeric_dtype(data[x_col]):
                mask = (data[x_col] >= start) & (data[x_col] <= end)
                data = data[mask]
        
        # 计算统计值
        result = {}
        numeric_columns = data.select_dtypes(include=[np.number]).columns
        
        for col in numeric_columns:
            col_data = data[col].dropna()
            stats = {}
            
            for metric in self.report_data.selected_metrics:
                if metric == 'count':
                    stats[metric] = len(col_data)
                elif metric == 'mean':
                    stats[metric] = col_data.mean()
                elif metric == 'std':
                    stats[metric] = col_data.std()
                elif metric == 'min':
                    stats[metric] = col_data.min()
                elif metric == 'max':
                    stats[metric] = col_data.max()
                elif metric == 'median':
                    stats[metric] = col_data.median()
                elif metric == 'sum':
                    stats[metric] = col_data.sum()
            
            result[col] = stats
        
        return result
    
    def _export_html(self):
        """导出为HTML格式"""
        html_content = HTMLReportGenerator.generate(self.report_data)
        
        with open(self.file_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        self.signals.progress.emit(80)
    
    def _export_excel(self):
        """导出为Excel格式"""
        if self.report_data.data is None:
            raise ValueError("没有可导出的数据")
        
        with pd.ExcelWriter(self.file_path, engine='openpyxl') as writer:
            # 原始数据
            self.report_data.data.to_excel(writer, sheet_name='原始数据', index=False)
            self.signals.progress.emit(40)
            
            # 统计数据
            if self.report_data.include_stats and self.report_data.statistics:
                stats_df = pd.DataFrame(self.report_data.statistics).T
                stats_df.to_excel(writer, sheet_name='统计分析')
            self.signals.progress.emit(60)
            
            # 区间信息
            if self.report_data.region:
                start, end = self.report_data.region
                region_df = pd.DataFrame({
                    '项目': ['分析区间开始', '分析区间结束'],
                    '值': [start, end]
                })
                region_df.to_excel(writer, sheet_name='区间信息', index=False)
            self.signals.progress.emit(80)
    
    def _export_csv(self):
        """导出为CSV格式"""
        if self.report_data.data is None:
            raise ValueError("没有可导出的数据")
        
        # 导出原始数据
        base_path = os.path.splitext(self.file_path)[0]
        self.report_data.data.to_csv(self.file_path, index=False, encoding='utf-8-sig')
        self.signals.progress.emit(60)
        
        # 导出统计数据（如果需要）
        if self.report_data.include_stats and self.report_data.statistics:
            stats_df = pd.DataFrame(self.report_data.statistics).T
            stats_file = f"{base_path}_stats.csv"
            stats_df.to_csv(stats_file, encoding='utf-8-sig')
        self.signals.progress.emit(80)
    
    def _export_pdf(self):
        """导出为PDF格式"""
        # 先生成HTML，然后转换为PDF
        # 这里简化处理，实际项目中可以使用wkhtmltopdf或其他工具
        html_content = HTMLReportGenerator.generate(self.report_data)
        
        # 保存为HTML（PDF转换需要额外依赖，这里先导出HTML）
        pdf_path = os.path.splitext(self.file_path)[0] + '.html'
        with open(pdf_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        # 提示用户PDF转换需要额外工具
        raise NotImplementedError(
            "PDF导出需要额外依赖（如wkhtmltopdf）。\n"
            f"已生成HTML文件：{pdf_path}\n"
            "可以使用浏览器打开后打印为PDF"
        )

class ExportWorkerSignals(QObject):
    """导出工作线程信号"""
    started = Signal()
    progress = Signal(int)
    finished = Signal(str)  # 文件路径
    error = Signal(str)

class ReportExporter(QObject):
    """报告导出器"""
    
    # 信号
    export_started = Signal()
    export_progress = Signal(int)
    export_finished = Signal(str)  # 导出完成，返回文件路径
    export_error = Signal(str)
    
    def __init__(self):
        super().__init__()
        self._thread_pool = QThreadPool.globalInstance()
        self._current_worker: Optional[ExportWorker] = None
    
    def export_async(self, report_data: ReportData, file_path: str, fmt: str = 'html'):
        """异步导出报告"""
        # 确保目录存在
        os.makedirs(os.path.dirname(os.path.abspath(file_path)), exist_ok=True)
        
        # 创建工作线程
        self._current_worker = ExportWorker(report_data, file_path, fmt)
        
        # 连接信号
        self._current_worker.signals.started.connect(self._on_export_started)
        self._current_worker.signals.progress.connect(self._on_export_progress)
        self._current_worker.signals.finished.connect(self._on_export_finished)
        self._current_worker.signals.error.connect(self._on_export_error)
        
        # 启动线程
        self._thread_pool.start(self._current_worker)
    
    def export_sync(self, report_data: ReportData, file_path: str, fmt: str = 'html') -> bool:
        """同步导出报告（阻塞调用）"""
        try:
            # 确保目录存在
            os.makedirs(os.path.dirname(os.path.abspath(file_path)), exist_ok=True)
            
            # 创建worker并直接运行
            worker = ExportWorker(report_data, file_path, fmt)
            worker.run()
            return True
            
        except Exception as e:
            raise RuntimeError(f"导出失败: {e}")
    
    @Slot()
    def _on_export_started(self):
        """导出开始"""
        self.export_started.emit()
    
    @Slot(int)
    def _on_export_progress(self, progress: int):
        """导出进度更新"""
        self.export_progress.emit(progress)
    
    @Slot(str)
    def _on_export_finished(self, file_path: str):
        """导出完成"""
        self.export_finished.emit(file_path)
    
    @Slot(str)
    def _on_export_error(self, error: str):
        """导出错误"""
        self.export_error.emit(error)
