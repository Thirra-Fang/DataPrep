"""Offscreen PySide6 desktop smoke test verifying UI wiring, plotting, and help dialog."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import matplotlib

matplotlib.use("QtAgg")

from PySide6.QtWidgets import QApplication

from dataprep.core.io_utils import resolve_resource_path
from dataprep.desktop.main import _run_self_check
from dataprep.desktop.presenter import DesktopPresenter
from dataprep.desktop.window import DesktopMainWindow
from examples.generate_sample_data import build_synthetic_dataset


def test_desktop_window_smoke(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    presenter = DesktopPresenter()
    window = DesktopMainWindow(presenter)

    # Load synthetic df directly into presenter and sync UI
    raw_df = build_synthetic_dataset(seed=11)
    presenter.set_raw_dataframe(raw_df)
    window._set_preview_dataframe(raw_df)
    window._refresh_columns(auto_select_numeric=True)

    selected = window._selected_items(window.columns_list)
    assert "Output_Value" in selected
    assert "Timestamp" not in selected

    # Add steps and run preprocess through UI action
    presenter.import_pipeline_steps(
        [
            {"step_id": "mark_data", "params": {"identify_feature": "Output_Value", "lower_bound": 10.0}},
            {"step_id": "trim_startup_shutdown", "params": {"trim_front": 5, "trim_back": 5}},
        ]
    )
    window._refresh_steps()
    window.on_run_preprocess()

    assert presenter.state.dataset is not None
    assert window.chart_panel is not None and window.chart_panel.has_chart()
    assert window.exp_csv_btn.isEnabled()
    assert window.plot_scatter_btn.isEnabled()

    # Trigger scatter & correlation plots
    window.on_plot_scatter()
    window.on_plot_correlation()

    # Verify offline help markdown resolves cleanly
    help_path = resolve_resource_path("docs/GUI_HELP.md")
    assert help_path.is_file()

    window.close()
    app.processEvents()

    # Verify CLI --self-check helper end-to-end
    check_out = tmp_path / "self_check.txt"
    assert _run_self_check(str(check_out)) == 0
    assert "SELF_CHECK_OK" in check_out.read_text(encoding="utf-8")
