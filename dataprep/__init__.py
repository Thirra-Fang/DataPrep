"""DataPrep - General-purpose tabular & time-series preprocessing and plotting."""

from __future__ import annotations

from dataprep.core.dataset import ConfigurableDataset, TabularDataset
from dataprep.core.merge import MergeOptions, merge_tabular_files
from dataprep.core.plotting import DataPlot
from dataprep.core.state import PreprocessState

__version__ = "1.0.0"

__all__ = [
    "__version__",
    "TabularDataset",
    "ConfigurableDataset",
    "PreprocessState",
    "DataPlot",
    "MergeOptions",
    "merge_tabular_files",
]
