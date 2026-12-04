"""Data preview table synchronization and console-to-log stream tee."""

from __future__ import annotations

import sys
from contextlib import contextmanager
from typing import Any, Callable, Optional, TextIO

from PySide6.QtWidgets import QTableWidgetItem


class _TeeTextStream:
    """Forwards stdout/stderr writes to both the original stream and UI log widget."""

    def __init__(
        self, original: Optional[TextIO], emit_line: Callable[[str], None]
    ) -> None:
        self._original = original
        self._emit_line = emit_line
        self._buffer = ""

    def write(self, s: str) -> int:
        if self._original is not None:
            self._original.write(s)
        if not s:
            return 0
        self._buffer += s
        while "\n" in self._buffer:
            line, self._buffer = self._buffer.split("\n", 1)
            self._emit_line(line)
        return len(s)

    def flush(self) -> None:
        if self._original is not None:
            self._original.flush()
        if self._buffer:
            self._emit_line(self._buffer)
            self._buffer = ""

    def fileno(self) -> int:
        if self._original is None:
            raise OSError("stream has no file descriptor (windowed / detached)")
        return self._original.fileno()

    def isatty(self) -> bool:
        return False if self._original is None else self._original.isatty()

    def writable(self) -> bool:
        return True if self._original is None else self._original.writable()

    @property
    def encoding(self) -> str | None:
        if self._original is None:
            return "utf-8"
        return getattr(self._original, "encoding", None)


class PreviewLogController:
    def __init__(self, window: Any) -> None:
        self.window = window

    def set_preview_dataframe(self, df: Any) -> None:
        if df is None:
            return
        rows = self.window.preview_rows_spin.value()
        df_head = df.head(rows)

        n_rows = len(df_head)
        n_cols = len(df_head.columns) + 1

        table = self.window.preview_table
        table.clear()
        table.setRowCount(n_rows)
        table.setColumnCount(n_cols)

        headers = ["index"] + [str(c) for c in df_head.columns]
        table.setHorizontalHeaderLabels(headers)

        for r, (idx, row) in enumerate(df_head.iterrows()):
            table.setItem(r, 0, QTableWidgetItem(str(idx)))
            for c, col_name in enumerate(df_head.columns, start=1):
                table.setItem(r, c, QTableWidgetItem(str(row[col_name])))

        table.resizeColumnsToContents()

    def on_preview_rows_changed(self) -> None:
        if self.window.presenter.state.dataset is not None:
            self.set_preview_dataframe(self.window.presenter.state.dataset.df)
            return
        if self.window.presenter.state.raw_df is not None:
            self.set_preview_dataframe(self.window.presenter.state.raw_df)

    def log(self, msg: str) -> None:
        self.window.log_text.append(msg)

    @contextmanager
    def capture_console_to_log(self):
        old_out, old_err = sys.stdout, sys.stderr
        out = _TeeTextStream(old_out, self.log)
        err = _TeeTextStream(old_err, self.log)
        sys.stdout, sys.stderr = out, err
        try:
            yield
        finally:
            out.flush()
            err.flush()
            sys.stdout, sys.stderr = old_out, old_err
