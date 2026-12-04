"""Application service layer bridging core processing/plotting with UI adapters."""

from __future__ import annotations

from dataprep.app.plot_bridge import close_figures, run_with_plot_capture
from dataprep.app.service import (
    DataPrepService,
    PlotSettings,
    PreprocessConfig,
    PreprocessResult,
)

__all__ = [
    "DataPrepService",
    "PlotSettings",
    "PreprocessConfig",
    "PreprocessResult",
    "run_with_plot_capture",
    "close_figures",
]
