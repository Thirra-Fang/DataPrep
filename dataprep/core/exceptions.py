"""Domain-specific exceptions for the DataPrep preprocessing pipeline."""

from __future__ import annotations


class DataPrepError(Exception):
    """Base class for user-facing preprocessing and data validation errors."""

    def __init__(self, prefix: str, info: str) -> None:
        super().__init__(prefix, info)
        self.prefix = prefix
        self.info = info

    def __str__(self) -> str:
        return f"{self.prefix}: {self.info}"


class DataFrameSizeError(DataPrepError):
    """Raised when remaining valid rows do not meet the minimum threshold."""

    def __init__(self, info: str) -> None:
        super().__init__("数据长度不满足要求", info)


class DataMissingEntryError(DataPrepError):
    """Raised when required columns are missing from the dataset."""

    def __init__(self, info: str) -> None:
        super().__init__("数据缺少必要列", info)


class ProcessSequenceError(DataPrepError):
    """Raised when a preprocessing step depends on an earlier step that was not executed."""

    def __init__(self, info: str) -> None:
        super().__init__("数据处理步骤顺序有误", info)


class DataNotLoadedError(DataPrepError):
    """Raised when an operation requires data that has not been loaded yet."""

    def __init__(self, info: str) -> None:
        super().__init__("数据尚未加载或状态未就绪", info)


class DataLengthMismatchError(DataPrepError):
    """Raised when a derived column's length does not match the dataset row count."""

    def __init__(self, info: str) -> None:
        super().__init__("数据行数或长度不一致", info)


UI_FRIENDLY_EXCEPTIONS: tuple[type[Exception], ...] = (
    DataFrameSizeError,
    DataMissingEntryError,
    ProcessSequenceError,
    DataNotLoadedError,
    DataLengthMismatchError,
)
