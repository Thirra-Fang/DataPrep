"""Matplotlib figure capture helpers for headless and embedded GUI rendering."""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

import matplotlib.pyplot as plt
from matplotlib.figure import Figure

T = TypeVar("T")


def run_with_plot_capture(fn: Callable[[], T]) -> tuple[T, list[Figure]]:
    """Intercept ``plt.show()`` calls during ``fn()`` and collect generated Figures."""
    collected: list[Figure] = []
    original_show = plt.show

    def _capture(*_args, **_kwargs) -> None:
        fig = plt.gcf()
        if fig.get_axes():
            collected.append(fig)

    plt.show = _capture
    try:
        result = fn()
    finally:
        plt.show = original_show
    return result, collected


def close_figures(figures: list[Figure]) -> None:
    """Release Matplotlib figure resources."""
    for fig in figures:
        plt.close(fig)
