from pathlib import Path

APP_NAME = "实验数据分析器"
APP_VERSION = "1.0.0"

DEFAULT_ENCODING = "utf-8"
SUPPORTED_CSV_ENCODINGS = ["utf-8", "gbk", "gb2312", "latin-1"]

CHART_COLORS = [
    "#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd",
    "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#17becf"
]

MAX_PREVIEW_ROWS = 100
MAX_DISPLAY_ROWS = 10000

SMOOTHING_METHODS = ["移动平均", "Savitzky-Golay", "指数平滑", "高斯滤波"]
MISSING_VALUE_METHODS = ["删除", "均值填充", "中位数填充", "线性插值", "前向填充", "后向填充"]
OUTLIER_METHODS = ["IQR法", "Z-Score法", "百分位法"]

REPORT_TEMPLATE_DIR = Path(__file__).parent / "reports" / "templates"
