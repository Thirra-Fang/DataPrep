"""Unit tests for pipeline JSON codec and validation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dataprep.desktop.persistence.pipeline_io import PipelineFileCodec
from dataprep.desktop.presenter import DesktopPresenter


def test_pipeline_save_load_roundtrip(tmp_path: Path) -> None:
    steps = [
        {"step_id": "mark_data", "params": {"identify_feature": "Output", "lower_bound": 5.0}},
        {
            "step_id": "new_entry",
            "params": {
                "new_feature_name": "Diff",
                "operation": "formula",
                "formula": "x0 - x1",
                "feature_columns": ["A", "B"],
            },
        },
    ]
    out_file = tmp_path / "pipeline.json"
    PipelineFileCodec.save(out_file, steps)

    loaded = PipelineFileCodec.load(out_file)
    assert loaded == steps

    presenter = DesktopPresenter()
    presenter.import_pipeline_steps(loaded)
    assert len(presenter.export_pipeline_steps()) == 2


def test_pipeline_validation_rejects_bad_schema_and_unknown_step(tmp_path: Path) -> None:
    bad_schema = tmp_path / "bad_schema.json"
    bad_schema.write_text(
        json.dumps({"schema": "other_schema", "version": 1, "steps": []}),
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        PipelineFileCodec.load(bad_schema)

    presenter = DesktopPresenter()
    with pytest.raises(ValueError):
        presenter.import_pipeline_steps([{"step_id": "nonexistent_step", "params": {}}])
