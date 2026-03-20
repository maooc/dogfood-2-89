# 实验数据分析工具

面向测试工程师的实验数据分析桌面程序，基于 Python + PySide6 + pandas + pyqtgraph 开发。

## 功能特性

### 数据导入
- 支持 CSV、Excel（.xlsx/.xls）格式
- 自动检测文件编码和分隔符
- 大文件分块处理，不阻塞主线程
- 数据预览功能

### 字段映射
- 自动识别标准字段（时间、温度、压力、流量等）
- 支持中英文列名映射
- 灵活的数据类型转换

### 数据清洗
- **缺失值处理**：删除、填充、前向/后向填充、插值
- **异常值过滤**：IQR、Z-Score、修正 Z-Score 方法
- **数据平滑**：移动平均、Savitzky-Golay、高斯滤波
- **单位换算**：长度、时间、温度、压力、力、功率等常用单位
- **时间对齐**：重采样到统一时间间隔

### 图表展示
- 多曲线对比显示
- 鼠标滚轮缩放、框选缩放
- 图例开关控制（可单独显示/隐藏每条曲线）
- 鼠标悬停读值（十字光标跟随，实时显示最近曲线值）
- 双 Y 轴支持（可将曲线分配到左/右 Y 轴）
- 游标线功能（点击放置垂直游标线）
- 区域选择（框选数据区间）

### 缩略图预览
- 所有数值列的缩略图展示
- 点击缩略图快速选中列
- 批量添加到主图表
- 数据概览统计信息

### 区间统计
- 按区间统计分析
- 均值、标准差、最值、分位数等统计量

### 报告导出
- Excel 格式（支持多工作表）
- CSV 格式
- HTML 格式报告

## 项目结构

```
.
├── main.py                      # 程序入口
├── requirements.txt             # 依赖包
├── src/
│   ├── core/
│   │   └── data_model.py        # 数据模型
│   ├── importers/
│   │   ├── base_importer.py     # 导入器基类
│   │   ├── csv_importer.py      # CSV 导入器
│   │   ├── excel_importer.py    # Excel 导入器
│   │   └── importer_factory.py  # 导入器工厂
│   ├── processors/
│   │   ├── cleaning.py          # 数据清洗
│   │   └── mapping.py           # 字段映射
│   ├── analyzers/
│   │   └── statistics.py        # 统计分析
│   ├── plotting/
│   │   └── plot_widget.py       # 图表组件
│   ├── reporters/
│   │   └── exporters.py         # 报告导出
│   ├── utils/
│   │   ├── async_worker.py      # 异步工作线程
│   │   ├── data_preview.py      # 数据预览
│   │   └── thumbnail_preview.py # 缩略图预览
│   └── gui/
│       ├── main_window.py       # 主窗口
│       └── dialogs.py           # 对话框组件
└── examples/
    └── generate_sample_data.py  # 示例数据生成脚本
```

## 安装

### 环境要求
- Python 3.8+
- Windows/Linux/macOS

### 安装依赖

```bash
pip install -r requirements.txt
```

## 使用

### 启动程序

```bash
python main.py
```

### 生成示例数据

```bash
python examples/generate_sample_data.py
```

生成的示例数据位于 `examples/sample_data/` 目录。

### 基本操作流程

1. **导入数据**：点击"导入"按钮或菜单 文件 -> 导入数据，选择 CSV 或 Excel 文件
2. **查看数据**：在"数据预览"标签页查看导入的数据
3. **数据清洗**：通过菜单 处理 -> 数据清洗，选择清洗方法
4. **字段映射**：通过菜单 处理 -> 字段映射，自动映射标准字段
5. **绘制图表**：点击"绘图"按钮，自动生成曲线图
6. **统计分析**：点击"统计"按钮或选择菜单 分析 -> 描述统计
7. **导出报告**：通过菜单 报告 -> 导出报告

## 模块说明

### 导入模块 (importers)
采用工厂模式设计，支持扩展新的文件格式：
- 实现 `BaseImporter` 接口
- 注册到 `ImporterFactory`

### 处理模块 (processors)
- **cleaning.py**: 提供各种数据清洗函数
- **mapping.py**: 字段映射和自动识别

### 分析模块 (analyzers)
- **statistics.py**: 描述统计、区间统计、趋势分析、相关性分析

### 图表模块 (plotting)
基于 pyqtgraph 实现：
- 高性能大数据量渲染
- 丰富的交互功能
- 双 Y 轴支持

### 异步处理 (utils/async_worker)
- 大文件导入后台处理
- 进度反馈
- 任务管理

## 扩展开发

### 添加新的导入格式

```python
from src.importers.base_importer import BaseImporter

class JSONImporter(BaseImporter):
    SUPPORTED_EXTENSIONS = ['.json']
    
    def import_file(self, file_path: str, **kwargs):
        # 实现导入逻辑
        pass
```

然后在 `importer_factory.py` 中注册：

```python
ImporterFactory.register_importer(JSONImporter)
```

### 添加新的清洗方法

在 `processors/cleaning.py` 中添加新的处理函数：

```python
def custom_clean(df: pd.DataFrame, **params) -> pd.DataFrame:
    # 实现清洗逻辑
    return df
```

## 技术栈

- **GUI**: PySide6
- **数据处理**: pandas, numpy
- **图表**: pyqtgraph
- **科学计算**: scipy
- **Excel 处理**: openpyxl, xlsxwriter

## 许可证

MIT License
