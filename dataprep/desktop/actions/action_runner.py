"""Unified busy-cursor, console-capture, and error-dialog wrapper for UI actions."""

from __future__ import annotations

from contextlib import AbstractContextManager
from typing import Callable


class UiActionRunner:
    """Wrap repetitive busy/error/finally UI action handling."""

    def __init__(
        self,
        set_busy: Callable[[bool, str], None],
        update_action_states: Callable[[], None],
        show_error: Callable[[str, str], None],
        set_status_message: Callable[[str], None],
        capture_console_to_log: Callable[[], AbstractContextManager[None]],
    ) -> None:
        self._set_busy = set_busy
        self._update_action_states = update_action_states
        self._show_error = show_error
        self._set_status_message = set_status_message
        self._capture_console_to_log = capture_console_to_log

    def run(
        self,
        *,
        busy_message: str,
        success_message: str,
        failure_title: str,
        failure_status: str,
        action: Callable[[], None],
        capture_console: bool = False,
    ) -> None:
        try:
            self._set_busy(True, busy_message)
            if capture_console:
                with self._capture_console_to_log():
                    action()
            else:
                action()
            self._set_status_message(success_message)
        except Exception as exc:  # noqa: BLE001
            self._show_error(failure_title, str(exc))
            self._set_status_message(failure_status)
        finally:
            self._set_busy(False, "准备就绪")
            self._update_action_states()
