# DataPrep

**简体中文** | [English](README_EN.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](pyproject.toml)
[![GUI: PySide6](https://img.shields.io/badge/GUI-PySide6-41CD52.svg)](requirements.txt)

**DataPrep** 是一款面向通用表格与时间序列数据的开源**数据预处理与可视化分析桌面小软件**（同时提供可独立调用的纯 Python 核心库）。

它支持 CSV / Excel 导入与多文件合并、可视化的清洗流水线编排（含安全自定义公式派生列与 JSON 流程复用）、自动空白压缩的紧凑时序总览图、任意两列清洗状态散点对比以及特征相关性热力图，并支持一键导出清洗结果与高清矢量/位图。

---

## 核心特性

- **通用数据接入与多文件合并**
  - 支持读取 `.csv`（自动兼容 UTF-8 / UTF-8-SIG / GB18030 / GBK 编码）与 `.xlsx` / `.xls`（首工作表）。
  - 内置**多文件数据整理/合并**工具：支持**按时间轴横向对齐拼接列**（外连接并自动加文件名前缀）与**按列名纵向对齐追加行**。
  - 自动识别常见中英文时间列（`Timestamp`/`Time`/`Date`/`时间`/`日期` 等），自动清理 BOM 与零宽字符，可选按分钟重采样及限长线性时间插值。
- **可编排的 8 种通用预处理算子**
  - 全部步骤以**非破坏性状态标注**（`PreprocessState`：有效数据、动态非稳态、范围异常值、统计异常值、停机/非活跃、段首尾截断）运行，方便对比清洗前后效果。
  - 支持将编排好的预处理步骤导出/导入为版本化 JSON（`dataprep_pipeline` v1），跨会话一键复用。
- **开箱即用的可视化分析**
  - **紧凑时序 / 索引总览图**：支持任意选中数值列自动分组绘制；对时间序列可开启**空白断层自动压缩**，并用橙色虚线（小时级）/红色实线（跨天级）标注数据断层。
  - **清洗状态散点图（X vs Y）**：自由选择任意两列绘制散点对比，按清洗状态分级着色并置顶有效数据点，支持单图覆盖或多图追加对比。
  - **特征相关性热力图**：支持 Pearson / Spearman / Kendall 相关系数，可在「仅有效数据」与「全部对齐数据」之间自由切换。
  - 支持将任意图表导出为 **PNG / SVG / PDF**。
- **灵活导出与离线帮助**
  - 支持导出 **CSV (UTF-8-SIG)** 与 **Excel (XLSX)**，可选择导出「仅有效数据（Pass 行）」或「全部对齐数据（含状态标注列）」。
  - 界面内置离线帮助文档，独立打包版无需联网与 Python 环境即可直接使用。

---

## 快速开始

### 方式一：直接运行免安装独立版（推荐普通用户）

本项目 `releases/` 目录（或 GitHub Releases）提供 Windows 与 Linux 单文件无依赖可执行程序，**无需安装 Python**：

- **Windows (x86_64)**：直接双击运行 `releases/DataPrep-windows-x86_64.exe`
- **Linux (x86_64)**：赋予可执行权限后运行：
  ```bash
  chmod +x releases/DataPrep-linux-x86_64
  ./releases/DataPrep-linux-x86_64
  ```

> 首次启动单文件版时需要短暂解压运行环境（约 2~5 秒），属正常现象。

### 方式二：从源码运行（推荐开发者）

需要 **Python 3.10 及以上**（推荐 Python 3.12）：

```bash
# 1. 安装依赖
pip install -r requirements.txt
# 或以可编辑模式安装（同时注册 `dataprep` 命令）
pip install -e .

# 2. 启动桌面端 GUI
python -m dataprep.desktop.main
# 若已执行 pip install -e .，也可直接运行：
dataprep
```

### 体验合成示例数据

为保护数据隐私，本仓库不包含任何真实业务数据，但提供纯数学函数生成的合成演示脚本：

```bash
# 生成示例 CSV（含主文件与多文件合并测试文件）
python examples/generate_sample_data.py

# 或直接运行纯 Python 核心库 API 示例（无需打开 GUI）
python examples/run_core_api_example.py
```

在桌面端中加载生成的 `examples/sample_data.csv`，并在「预处理流程」页签点击「加载流程」选择 `examples/sample_pipeline.json`，即可立即体验完整清洗与绘图流程。

---

## 支持的预处理步骤

| 步骤 ID | 界面名称 | 功能说明 |
|---------|----------|----------|
| `mark_data` | 活跃/停机状态分段标记 | 根据指定列是否大于阈值划分活跃/停机状态，并生成连续段编号 `Preprocess_Block_ID` |
| `trim_startup_shutdown` | 连续段首尾截断（瞬态过渡过滤） | 丢弃每个连续活跃段开头 N 行与末尾 M 行（需在 `mark_data` 之后执行） |
| `steady_state` | 滑动窗口稳态识别（动态数据过滤） | 计算滑动窗口标准差，超过绝对阈值或相对均值比例阈值则标记为动态非稳态 |
| `physical_outlier` | 范围/物理异常值识别与剔除 | 将超出 `[lower_bound, upper_bound]` 范围的数据标记为范围异常值 |
| `statistical_outlier` | N-Sigma 统计异常值识别与剔除 | 基于当前有效数据的均值与标准差，剔除偏离超过 `N × σ`（默认 `3.0`）的离群点 |
| `smoothing` | 单列指数平滑 (EWMA) | 对指定列应用指数加权移动平均：`Y(n) = α·X(n) + (1-α)·Y(n-1)` |
| `smoothing_all` | 全选列批量指数平滑 (EWMA) | 对全部选中的数值列批量执行 EWMA 平滑 |
| `new_entry` | 新建派生列/特征 | 支持 10 种内置二元/三元运算与基于 AST 白名单的安全自定义公式 |

### 自定义公式语法 (`new_entry` → `自定义公式`)

- 使用 `x0`、`x1`、`x2`... 作为列占位符，界面在回车或失焦后会自动识别所需列数。
- 支持运算符：`+`、`-`、`*`、`/`、`//`、`%`、`**`、`&`、`|`、比较运算（`< <= > >= == !=`）。
- 支持安全数学函数：`abs()`、`pow()`、`minimum()`、`maximum()`、`sqrt()`、`log()`、`exp()`。
- 示例：`(x0 - x1) / (abs(x2) + 1e-5)`、`sqrt(x0 ** 2 + x1 ** 2)`。

---

## Python 核心库调用示例

除桌面软件外，`dataprep.core` 与 `dataprep.app` 可直接嵌入你的脚本或自动化批处理流水线：

```python
from dataprep.app.plot_bridge import close_figures
from dataprep.app.service import DataPrepService, PlotSettings, PreprocessConfig

service = DataPrepService()
raw_df = service.load_dataframe("examples/sample_data.csv")

result = service.run_preprocess(
    raw_df,
    PreprocessConfig(
        selected_columns=["Sensor_A", "Sensor_B", "Flow_Rate", "Output_Value"],
        steps=[
            {"step_id": "mark_data", "params": {"identify_feature": "Output_Value", "lower_bound": 10.0}},
            {"step_id": "trim_startup_shutdown", "params": {"trim_front": 10, "trim_back": 10}},
            {"step_id": "statistical_outlier", "params": {"identify_feature": "Output_Value", "sigma_factor": 3.0}},
        ],
        enable_resample=True,
        interval_minutes=1,
        interp_limit=10,
        plot=PlotSettings(plot_overview=True, compact_time_axis=True, gap_hours=4.0),
    ),
)

print(result.summary_text)
for idx, fig in enumerate(result.figures, start=1):
    fig.savefig(f"overview_{idx}.png", dpi=150, bbox_inches="tight")
close_figures(result.figures)
```

---

## 项目结构

```text
DataPrep/
├── dataprep/
│   ├── core/               # 核心库：I/O、多文件合并、8种预处理算子、AST公式注册表、绘图引擎
│   ├── app/                # 应用服务层与 Matplotlib 图像捕获桥接
│   └── desktop/            # PySide6 桌面端（actions / controllers / persistence / ui）
├── docs/
│   └── GUI_HELP.md         # 桌面端内置帮助手册
├── examples/               # 纯合成数据生成脚本、示例流程 JSON 与 API 示例
├── scripts/                # Linux 与 Windows 独立无依赖打包脚本
├── tests/                  # 核心逻辑、绘图与桌面端自动化测试
├── releases/               # 打包产出的无依赖可执行文件（不提交至 Git）
├── README.md               # 中文说明（默认）
├── README_EN.md            # English README
├── pyproject.toml
├── requirements.txt
└── LICENSE                 # MIT License
```

---

## 自行构建独立发布包

项目 `scripts/` 目录下提供完整的一键打包脚本，产物自动输出至 `releases/`：

- **Linux 端构建**（默认使用 Debian 12 Docker 容器构建以获得更广泛的 glibc 兼容性；添加 `--local` 可直接在宿主机环境构建）：
  ```bash
  bash scripts/build_linux.sh
  # 或本机构建：
  bash scripts/build_linux.sh --local
  ```
- **Windows 端构建（在 Windows 原生 PowerShell 中）**：
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\scripts\build_windows.ps1
  ```
- **Windows 端交叉构建（在 Linux 宿主机通过 Wine）**：
  ```bash
  bash scripts/build_windows_wine.sh
  ```

---

## 自动化测试

```bash
pip install -e ".[dev]"
pytest -v tests/
```

---

## 许可证

本项目基于 **[MIT License](LICENSE)** 开源，欢迎自由使用、修改与分发。
