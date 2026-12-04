# DataPrep

[简体中文](README.md) | **English**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](pyproject.toml)
[![GUI: PySide6](https://img.shields.io/badge/GUI-PySide6-41CD52.svg)](requirements.txt)

**DataPrep** is an open-source, general-purpose **tabular and time-series data preprocessing & visualization desktop tool** (backed by a clean, reusable Python core library).

It provides CSV/Excel loading, multi-file alignment & merging, a visual composable preprocessing pipeline (including a safe AST custom formula engine and JSON pipeline persistence), compact gap-compressed time-series overview plots, arbitrary X-vs-Y cleaning scatter plots, and feature correlation heatmaps—all exportable with zero external dependencies.

---

## Key Features

- **Flexible Tabular Ingestion & Multi-File Merging**
  - Reads `.csv` (with automatic UTF-8 / UTF-8-SIG / GB18030 / GBK encoding fallback) and `.xlsx` / `.xls` (first worksheet).
  - Built-in **Multi-File Merge** dialog supporting **horizontal alignment by timestamp** (outer join with filename column prefixes) and **vertical row concatenation by column union**.
  - Automatic datetime column detection (`Timestamp`, `Time`, `Date`, `时间`, `日期`, etc.), BOM / zero-width character sanitization, optional minute-level resampling, and bounded time interpolation.
- **8 Composable General-Purpose Preprocessing Steps**
  - Non-destructive row-level state classification (`PreprocessState`: Valid `Pass`, `Dynamic`, `PhysicalOutlier`, `StatisticalOutlier`, `Stop`, and `Trimmed`) so every filtering decision remains inspectable.
  - Versioned JSON pipeline save/load (`dataprep_pipeline` v1) for effortless cross-session reuse.
- **Built-In Visual Analytics**
  - **Compact Time-Series / Index Overview**: Automatically groups arbitrary selected numeric columns into multi-subplot charts; optionally compresses long idle gaps on the time axis and draws dashed orange (multi-hour) or solid red (multi-day) gap dividers.
  - **State-Colored Scatter Analysis (X vs Y)**: Plot any two columns colored by preprocessing state with valid `Pass` points rendered on top; supports replacing or appending multiple comparisons.
  - **Correlation Heatmap**: Computes Pearson, Spearman, or Kendall correlation matrices on either valid `Pass` rows or full aligned data.
  - Export any chart directly to **PNG / SVG / PDF**.
- **Clean Export & Bundled Offline Help**
  - Export cleaned datasets as **CSV (UTF-8-SIG)** or **Excel (XLSX)**, choosing either valid `Pass` rows only or full aligned rows with state annotations.
  - Bundled offline documentation accessible directly inside the app.

---

## Quick Start

### Option 1: Standalone Dependency-Free Executables (No Python Required)

Pre-packaged single-file binaries for Windows and Linux are generated into `releases/` (and distributed via GitHub Releases):

- **Windows (x86_64)**: Double-click `releases/DataPrep-windows-x86_64.exe`
- **Linux (x86_64)**:
  ```bash
  chmod +x releases/DataPrep-linux-x86_64
  ./releases/DataPrep-linux-x86_64
  ```

> Note: Single-file executables take ~2–5 seconds on startup to unpack the embedded runtime; this is expected behavior.

### Option 2: Run from Source (Python 3.10+, recommended 3.12)

```bash
# 1. Install dependencies
pip install -r requirements.txt
# Or install in editable mode (also registers the `dataprep` CLI command)
pip install -e .

# 2. Launch the desktop GUI
python -m dataprep.desktop.main
# Or, if installed via pip:
dataprep
```

### Try with Synthetic Demo Data

To keep the repository clean and free of private datasets, a 100% synthetic generator script is provided:

```bash
# Generate synthetic CSV files (single-file + multi-file merge samples)
python examples/generate_sample_data.py

# Or run the headless Python Core API demo script
python examples/run_core_api_example.py
```

In the desktop GUI, load `examples/sample_data.csv`, switch to the **Preprocessing Pipeline** tab, click **Load Pipeline**, and pick `examples/sample_pipeline.json` to try the full workflow immediately.

---

## Built-In Preprocessing Operators

| Step ID | Purpose |
|---------|---------|
| `mark_data` | Marks active vs inactive (`Stop`) rows based on a threshold and assigns contiguous segment IDs (`Preprocess_Block_ID`) |
| `trim_startup_shutdown` | Trims `trim_front` leading rows and `trim_back` trailing rows from each contiguous active segment (requires `mark_data` first) |
| `steady_state` | Rolling-window standard deviation check (absolute threshold or relative to mean) to flag dynamic transients |
| `physical_outlier` | Range filter marking values outside `[lower_bound, upper_bound]` as range outliers |
| `statistical_outlier` | N-Sigma statistical filter flagging values deviating beyond `N × σ` (default `3.0`) from the current valid mean |
| `smoothing` | Single-column exponentially weighted moving average (EWMA): `Y(n) = α·X(n) + (1-α)·Y(n-1)` |
| `smoothing_all` | Batch EWMA smoothing across all selected numeric columns |
| `new_entry` | Creates derived columns via 10 built-in 2/3-column operations or a safe AST-evaluated custom formula |

### Custom Formula Syntax (`new_entry` → `formula`)

- Use `x0`, `x1`, `x2`, ... as column placeholders; the GUI automatically refreshes the required column selectors after pressing Enter or leaving the field.
- Supported operators: `+`, `-`, `*`, `/`, `//`, `%`, `**`, `&`, `|`, and comparisons (`< <= > >= == !=`).
- Whitelisted math functions: `abs()`, `pow()`, `minimum()`, `maximum()`, `sqrt()`, `log()`, `exp()`.
- Examples: `(x0 - x1) / (abs(x2) + 1e-5)`, `sqrt(x0 ** 2 + x1 ** 2)`.

---

## Python Core API Example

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

## Project Layout

```text
DataPrep/
├── dataprep/
│   ├── core/               # Core library: I/O, multi-file merge, 8 operators, AST registry, plotting
│   ├── app/                # Application service layer & Matplotlib capture bridge
│   └── desktop/            # PySide6 GUI (actions / controllers / persistence / ui)
├── docs/
│   └── GUI_HELP.md         # Bundled offline GUI guide
├── examples/               # Synthetic data generator, sample pipeline JSON, Python API demo
├── scripts/                # Reproducible Linux & Windows standalone packaging scripts
├── tests/                  # Automated unit, plotting, and offscreen GUI tests
├── releases/               # Packaged standalone executables (gitignored)
├── README.md               # Chinese README (default)
├── README_EN.md            # English README
├── pyproject.toml
├── requirements.txt
└── LICENSE                 # MIT License
```

---

## Building Standalone Executables

Build scripts in `scripts/` output self-contained single-file binaries into `releases/`:

- **Linux** (uses Debian 12 Docker container by default for broad glibc compatibility; pass `--local` for native host builds):
  ```bash
  bash scripts/build_linux.sh
  # Or build natively on host:
  bash scripts/build_linux.sh --local
  ```
- **Windows (native PowerShell on Windows)**:
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\scripts\build_windows.ps1
  ```
- **Windows (cross-build on Linux via Wine)**:
  ```bash
  bash scripts/build_windows_wine.sh
  ```

---

## Running Tests

```bash
pip install -e ".[dev]"
pytest -v tests/
```

---

## License

Released under the **[MIT License](LICENSE)**.
