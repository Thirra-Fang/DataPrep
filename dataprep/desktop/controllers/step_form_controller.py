"""Dynamic parameter form renderer for selected preprocessing pipeline steps."""

from __future__ import annotations

from typing import Any, Callable

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QSpinBox,
)

from dataprep.core.registry import (
    NEW_ENTRY_OPERATION_LABELS,
    get_step_spec,
    infer_new_entry_feature_count,
    normalize_new_entry_params,
)


class StepFormController:
    def __init__(
        self,
        *,
        presenter: Any,
        step_form: QFormLayout,
        steps_list_current_row: Callable[[], int],
        refresh_columns: Callable[[], None],
        update_action_states: Callable[[], None],
    ) -> None:
        self.presenter = presenter
        self.step_form = step_form
        self.steps_list_current_row = steps_list_current_row
        self.refresh_columns = refresh_columns
        self.update_action_states = update_action_states
        self.param_widgets: dict[str, Any] = {}
        self._pending_step_form_refresh_row: int | None = None
        self._step_form_refresh_timer = QTimer()
        self._step_form_refresh_timer.setSingleShot(True)
        self._step_form_refresh_timer.timeout.connect(
            self._on_deferred_step_form_refresh
        )

    def on_step_selected(self, row: int) -> None:
        while self.step_form.rowCount():
            self.step_form.removeRow(0)
        self.param_widgets = {}
        if row < 0 or row >= len(self.presenter.state.pipeline_steps):
            return

        step = self.presenter.state.pipeline_steps[row]
        spec = get_step_spec(step["step_id"])
        if step["step_id"] == "new_entry":
            step["params"] = normalize_new_entry_params(step.get("params") or {})
        params = step.get("params") or {}
        cols = self.presenter.available_columns()

        if step["step_id"] == "new_entry":
            self._render_new_entry_step_params(row, spec, params, cols)
            self.update_action_states()
            return

        for key, typ, default, label in spec["params"]:
            value = params.get(key, default)
            if typ == "int":
                w = QSpinBox()
                w.setRange(-1000000, 1000000)
                w.setValue(int(value))
                w.valueChanged.connect(
                    lambda v, k=key: self._update_step_param(row, k, int(v))
                )
            elif typ == "float":
                w = QDoubleSpinBox()
                w.setRange(-1e12, 1e12)
                w.setDecimals(6)
                w.setValue(float(value))
                w.valueChanged.connect(
                    lambda v, k=key: self._update_step_param(row, k, float(v))
                )
            elif typ == "bool":
                w = QCheckBox()
                w.setChecked(bool(value))
                w.toggled.connect(
                    lambda v, k=key: self._update_step_param(row, k, bool(v))
                )
            elif typ == "choice":
                w = QComboBox()
                opts = spec.get("choices", {}).get(key, [])
                for opt in opts:
                    w.addItem(opt)
                if str(value) in opts:
                    w.setCurrentText(str(value))
                w.currentTextChanged.connect(
                    lambda v, k=key: self._update_step_param(row, k, v)
                )
            elif typ == "column":
                w = QComboBox()
                for col in cols:
                    w.addItem(col)
                if str(value) in cols:
                    w.setCurrentText(str(value))
                elif cols:
                    self._update_step_param(row, key, cols[0])
                w.currentTextChanged.connect(
                    lambda v, k=key: self._update_step_param(row, k, v)
                )
            else:
                w = QLineEdit(str(value))
                w.textChanged.connect(
                    lambda v, k=key: self._update_step_param(row, k, v)
                )
            self.param_widgets[key] = w
            self.step_form.addRow(label, w)
        self.update_action_states()

    def _render_new_entry_step_params(
        self,
        row: int,
        spec: dict[str, Any],
        params: dict[str, Any],
        cols: list[str],
    ) -> None:
        op_current = str(params.get("operation", "subtract")).strip()
        for key, typ, default, label in spec["params"]:
            if key == "formula" and op_current != "formula":
                continue
            value = params.get(key, default)
            if typ == "choice" and key == "operation":
                w = QComboBox()
                opts = spec.get("choices", {}).get(key, [])
                for opt in opts:
                    w.addItem(NEW_ENTRY_OPERATION_LABELS.get(opt) or str(opt), opt)
                w.blockSignals(True)
                idx = w.findData(str(value))
                w.setCurrentIndex(idx if idx >= 0 else 0)
                w.blockSignals(False)
                w.currentIndexChanged.connect(
                    lambda _i, r=row, cb=w: self._on_new_entry_operation_changed(r, cb)
                )
            elif typ == "str":
                w = QLineEdit()
                w.blockSignals(True)
                w.setText(str(value))
                w.blockSignals(False)
                w.textChanged.connect(
                    lambda v, k=key: self._update_step_param(row, k, v)
                )
                if key == "formula":
                    w.editingFinished.connect(
                        lambda r=row: self._schedule_step_form_refresh(r)
                    )
                    w.returnPressed.connect(
                        lambda r=row: self._schedule_step_form_refresh(r)
                    )
            else:
                w = QLineEdit(str(value))
                w.textChanged.connect(
                    lambda v, k=key: self._update_step_param(row, k, v)
                )
            self.param_widgets[key] = w
            self.step_form.addRow(label, w)
            if typ == "str" and key == "formula":
                hint_f = QLabel("提示：编辑公式后按回车或点击别处，自动刷新下方输入列数。")
                hint_f.setWordWrap(True)
                self.step_form.addRow("", hint_f)

        required_count = infer_new_entry_feature_count(
            self.presenter.state.pipeline_steps[row].get("params") or {}
        )
        current = params.get("feature_columns")
        if not isinstance(current, list):
            current = []
        current_cols = [str(x) for x in current if str(x)]
        if len(current_cols) < required_count:
            fallback = cols[0] if cols else ""
            current_cols = current_cols + [fallback] * (
                required_count - len(current_cols)
            )
        else:
            current_cols = current_cols[:required_count]
        self.presenter.state.pipeline_steps[row]["params"]["feature_columns"] = list(
            current_cols
        )

        self.step_form.addRow(
            "参数列数量", QLabel(f"当前运算需要选择 {required_count} 个输入列")
        )
        for i in range(required_count):
            cb = QComboBox()
            options = cols if cols else [""]
            for col in options:
                cb.addItem(col)
            selected = current_cols[i] if i < len(current_cols) else options[0]
            cb.blockSignals(True)
            if selected in options:
                cb.setCurrentText(selected)
            cb.blockSignals(False)
            cb.currentTextChanged.connect(
                lambda v, idx=i: self._update_new_entry_feature_column(row, idx, v)
            )
            self.step_form.addRow(f"输入列 x{i}", cb)

    def _schedule_step_form_refresh(self, row: int) -> None:
        self._pending_step_form_refresh_row = row
        self._step_form_refresh_timer.stop()
        self._step_form_refresh_timer.start(220)

    def _on_deferred_step_form_refresh(self) -> None:
        row = self._pending_step_form_refresh_row
        if row is None or self.steps_list_current_row() != row:
            return
        self.on_step_selected(row)

    def _on_new_entry_operation_changed(self, row: int, cb: QComboBox) -> None:
        op = cb.itemData(cb.currentIndex())
        if op is None:
            return
        self._update_step_param(row, "operation", str(op))
        QTimer.singleShot(0, lambda r=row: self._deferred_refresh_step_form(r))

    def _deferred_refresh_step_form(self, row: int) -> None:
        if self.steps_list_current_row() != row:
            return
        if 0 <= row < len(self.presenter.state.pipeline_steps):
            self.on_step_selected(row)

    def _update_step_param(self, row: int, key: str, value: Any) -> None:
        if row < 0 or row >= len(self.presenter.state.pipeline_steps):
            return
        self.presenter.state.pipeline_steps[row]["params"][key] = value
        if (
            self.presenter.state.pipeline_steps[row]["step_id"] == "new_entry"
            and key == "new_feature_name"
        ):
            self.refresh_columns()
            self._schedule_step_form_refresh(row)

    def _update_new_entry_feature_column(
        self, row: int, index: int, value: str
    ) -> None:
        if row < 0 or row >= len(self.presenter.state.pipeline_steps):
            return
        params = self.presenter.state.pipeline_steps[row].setdefault("params", {})
        features = params.get("feature_columns")
        if not isinstance(features, list):
            features = []
        while len(features) <= index:
            features.append("")
        features[index] = value
        params["feature_columns"] = features
