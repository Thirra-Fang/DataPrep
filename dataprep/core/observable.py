"""Lightweight observable value wrappers for runtime configuration flags."""

from __future__ import annotations

from typing import Any, Callable


class Observable:
    """Wrapper that notifies registered listeners when its value changes."""

    def __init__(
        self,
        value: Any = None,
        func: Callable[[Any, Any], None] | None = None,
    ) -> None:
        self.__value = value
        self.__on_change_value: list[Callable[[Any, Any], None]] = []
        if func is not None:
            self.add_listener(func)

    @property
    def value(self) -> Any:
        return self.__value

    @value.setter
    def value(self, value: Any) -> None:
        old_value = self.__value
        self.__value = value
        for callback in self.__on_change_value:
            callback(old_value, value)

    def add_listener(self, func: Callable[[Any, Any], None]) -> None:
        self.__on_change_value.append(func)

    def remove_listener(self, func: Callable[[Any, Any], None]) -> None:
        if func in self.__on_change_value:
            self.__on_change_value.remove(func)


class ObservableBool(Observable):
    """Boolean observable flag with optional state-change logging."""

    def __init__(
        self,
        value: bool = True,
        func: Callable[[Any, Any], None] | None = None,
        name: str = "",
        verbose: bool = False,
    ) -> None:
        super().__init__(bool(value), func)
        if verbose and name:
            self.add_listener(
                lambda _old, new: print(f"[Config] {name}: {'ON' if new else 'OFF'}")
            )
