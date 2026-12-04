"""Versioned JSON serializer and validator for preprocessing pipelines."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class PipelineFileCodec:
    """Pipeline JSON payload encode/decode helpers."""

    PIPELINE_SCHEMA = "dataprep_pipeline"
    PIPELINE_VERSION = 1

    @classmethod
    def build_payload(cls, steps: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "schema": cls.PIPELINE_SCHEMA,
            "version": cls.PIPELINE_VERSION,
            "steps": steps,
        }

    @classmethod
    def validate_payload(cls, payload: Any) -> list[dict[str, Any]]:
        if not isinstance(payload, dict):
            raise ValueError("流程文件格式错误：顶层必须是 JSON 对象。")
        schema = payload.get("schema")
        if schema != cls.PIPELINE_SCHEMA:
            raise ValueError(
                f"流程文件 schema 不匹配：期望 '{cls.PIPELINE_SCHEMA}'，实际 '{schema}'。"
            )
        version = payload.get("version")
        if version != cls.PIPELINE_VERSION:
            raise ValueError(f"不支持的流程文件版本: {version}")
        steps = payload.get("steps")
        if not isinstance(steps, list):
            raise ValueError("流程文件格式错误：steps 必须是列表。")
        return steps

    @classmethod
    def save(cls, file_path: str | Path, steps: list[dict[str, Any]]) -> None:
        payload = cls.build_payload(steps)
        with Path(file_path).open("w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls, file_path: str | Path) -> list[dict[str, Any]]:
        with Path(file_path).open("r", encoding="utf-8") as f:
            payload = json.load(f)
        return cls.validate_payload(payload)
