"""Entrypoint for the DataPrep PySide6 desktop application."""

from __future__ import annotations

import argparse
import io
import os
import sys
from pathlib import Path

# Support launching directly via `python dataprep/desktop/main.py`
_repo_root = Path(__file__).resolve().parent.parent.parent
if str(_repo_root) not in sys.path:
    sys.path.insert(0, str(_repo_root))

# In PyInstaller --windowed builds stdout/stderr may be None
if getattr(sys, "frozen", False):
    if sys.stdout is None:
        sys.stdout = io.StringIO()
    if sys.stderr is None:
        sys.stderr = io.StringIO()


def _run_self_check(output_file: str | None = None) -> int:
    """Headless end-to-end verification for packaged binaries and CI."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    import matplotlib

    matplotlib.use("QtAgg")

    import numpy as np
    import pandas as pd
    from PySide6.QtWidgets import QApplication

    from dataprep.app.plot_bridge import close_figures
    from dataprep.app.service import PlotSettings
    from dataprep.core.io_utils import resolve_resource_path
    from dataprep.desktop.presenter import DesktopPresenter
    from dataprep.desktop.window import DesktopMainWindow

    help_path = resolve_resource_path("docs/GUI_HELP.md")
    if not help_path.is_file():
        raise FileNotFoundError(f"Bundled help file missing: {help_path}")

    app = QApplication.instance() or QApplication([])
    presenter = DesktopPresenter()
    window = DesktopMainWindow(presenter)

    # Synthetic in-memory data with time gap, stop segment, and outlier
    t1 = pd.date_range("2026-01-01 08:00:00", periods=80, freq="1min")
    t2 = pd.date_range("2026-01-02 10:00:00", periods=80, freq="1min")
    ts = t1.append(t2)
    rng = np.random.default_rng(7)
    x = np.linspace(0, 6, len(ts))
    sig_a = 20.0 + 3.0 * np.sin(x) + rng.normal(0, 0.1, len(ts))
    sig_b = 10.0 + 2.0 * np.cos(x) + rng.normal(0, 0.1, len(ts))
    out = 50.0 + 2.0 * sig_a - sig_b + rng.normal(0, 0.3, len(ts))
    out[:10] = 0.5
    sig_b[40] = 999.0

    raw_df = pd.DataFrame(
        {"Timestamp": ts, "Signal_A": sig_a, "Signal_B": sig_b, "Output": out}
    )
    presenter.set_raw_dataframe(raw_df)
    presenter.import_pipeline_steps(
        [
            {"step_id": "mark_data", "params": {"identify_feature": "Output", "lower_bound": 5.0}},
            {"step_id": "trim_startup_shutdown", "params": {"trim_front": 2, "trim_back": 2}},
            {"step_id": "physical_outlier", "params": {"identify_feature": "Signal_B", "lower_bound": 0.0, "upper_bound": 50.0}},
            {
                "step_id": "new_entry",
                "params": {
                    "new_feature_name": "Delta",
                    "operation": "formula",
                    "formula": "x0 - x1",
                    "feature_columns": ["Signal_A", "Signal_B"],
                },
            },
            {"step_id": "statistical_outlier", "params": {"identify_feature": "Output", "sigma_factor": 3.0}},
        ]
    )

    result = presenter.run_preprocess(
        selected_columns=["Signal_A", "Signal_B", "Output"],
        enable_resample=True,
        interval_minutes=1,
        interp_limit=5,
        min_valid_rows=10,
        plot=PlotSettings(plot_overview=True, compact_time_axis=True, gap_hours=4.0),
    )
    assert result.dataset.df is not None and len(result.dataset.df) >= 10
    assert len(result.figures) >= 1
    scatter_figs = presenter.generate_scatter_plot(x_col="Signal_A", y_col="Output")
    corr_figs = presenter.generate_correlation_plot(use_clean_only=True)
    assert len(scatter_figs) == 1 and len(corr_figs) == 1
    close_figures(result.figures + scatter_figs + corr_figs)

    csv_bytes = presenter.service.export_dataframe(result.dataset.df, "csv")
    xlsx_bytes = presenter.service.export_dataframe(result.dataset.df, "xlsx")
    assert len(csv_bytes) > 50 and len(xlsx_bytes) > 100

    window.close()
    app.processEvents()

    report = (
        f"SELF_CHECK_OK rows_valid={len(result.dataset.df)} "
        f"overview_figs={len(result.figures)} help={help_path.name}\n"
    )
    print(report, end="")
    if output_file:
        Path(output_file).write_text(report, encoding="utf-8")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="DataPrep",
        description="DataPrep - General-purpose data preprocessing and visualization tool.",
    )
    parser.add_argument(
        "--self-check",
        action="store_true",
        help="Run headless self-check and exit.",
    )
    parser.add_argument(
        "--self-check-out",
        default=None,
        help="Optional file path to write self-check output (useful for Windows GUI builds).",
    )
    args, qt_args = parser.parse_known_args(argv)

    if args.self_check:
        try:
            return _run_self_check(args.self_check_out)
        except Exception as exc:  # noqa: BLE001
            err_msg = f"SELF_CHECK_FAILED: {exc!r}\n"
            print(err_msg, file=sys.stderr, end="")
            if args.self_check_out:
                Path(args.self_check_out).write_text(err_msg, encoding="utf-8")
            return 1

    import matplotlib

    matplotlib.use("QtAgg")

    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication

    from dataprep.desktop.presenter import DesktopPresenter
    from dataprep.desktop.window import DesktopMainWindow

    app = QApplication([sys.argv[0], *qt_args])
    app.setStyle("Fusion")
    if sys.platform.startswith("win"):
        app.setFont(QFont("Microsoft YaHei UI", 10))
    presenter = DesktopPresenter()
    window = DesktopMainWindow(presenter)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
