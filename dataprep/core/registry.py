"""Step registry, built-in operations, safe AST formula evaluator, and pipeline builder."""

from __future__ import annotations

import ast
import operator as op_mod
import re
from typing import Any, Callable

import numpy as np

from dataprep.core.methods import (
    PreprocessIdentifyPhysicalOutliers,
    PreprocessIdentifyStatisticalOutliers,
    PreprocessIdentifySteadyState,
    PreprocessMakeNewEntry,
    PreprocessMarkData,
    PreprocessSmoothing,
    PreprocessSmoothingAll,
    PreprocessTrimStartupShutdown,
)

# ParamField: (key, type, default_value, display_label)
ParamField = tuple[str, str, Any, str]

NEW_ENTRY_BUILTIN: dict[str, tuple[Callable[..., Any], int]] = {
    "subtract": (lambda a, b: a - b, 2),
    "add": (lambda a, b: a + b, 2),
    "multiply": (lambda a, b: a * b, 2),
    "ratio_safe": (lambda a, b: a / (b + 1e-5), 2),
    "abs_diff": (lambda a, b: np.abs(a - b), 2),
    "rel_diff_safe": (lambda a, b: (a - b) / (np.abs(b) + 1e-5), 2),
    "elem_min": (lambda a, b: np.minimum(a, b), 2),
    "elem_max": (lambda a, b: np.maximum(a, b), 2),
    "sum3": (lambda a, b, c: a + b + c, 3),
    "mean3": (lambda a, b, c: (a + b + c) / 3.0, 3),
}

NEW_ENTRY_OPERATION_ORDER: tuple[str, ...] = (
    "subtract",
    "add",
    "multiply",
    "ratio_safe",
    "abs_diff",
    "rel_diff_safe",
    "elem_min",
    "elem_max",
    "sum3",
    "mean3",
    "formula",
)

NEW_ENTRY_OPERATION_LABELS: dict[str, str] = {
    "subtract": "差值 x0 − x1",
    "add": "求和 x0 + x1",
    "multiply": "乘积 x0 × x1",
    "ratio_safe": "安全商 x0 / (x1 + ε)",
    "abs_diff": "绝对差 |x0 − x1|",
    "rel_diff_safe": "相对差 (x0 − x1) / (|x1| + ε)",
    "elem_min": "逐元素最小 min(x0, x1)",
    "elem_max": "逐元素最大 max(x0, x1)",
    "sum3": "三列求和 x0 + x1 + x2",
    "mean3": "三列均值 (x0 + x1 + x2) / 3",
    "formula": "自定义公式",
}

_VALID_NEW_ENTRY_OPERATIONS: frozenset[str] = frozenset(NEW_ENTRY_BUILTIN) | frozenset(
    {"formula"}
)

STEP_SPECS: dict[str, dict[str, Any]] = {
    "mark_data": {
        "display": PreprocessMarkData.name,
        "cls": PreprocessMarkData,
        "params": [
            ("identify_feature", "column", "", "判别活跃/停机的列名"),
            ("lower_bound", "float", 0.0, "活跃状态下该列下限"),
        ],
        "requires_columns": [],
    },
    "trim_startup_shutdown": {
        "display": PreprocessTrimStartupShutdown.name,
        "cls": PreprocessTrimStartupShutdown,
        "params": [
            ("trim_front", "int", 0, "每段开头丢弃行数"),
            ("trim_back", "int", 0, "每段末尾丢弃行数"),
        ],
        "requires_columns": [],
        "requires_prior": ["Preprocess_Block_ID"],
    },
    "steady_state": {
        "display": PreprocessIdentifySteadyState.name,
        "cls": PreprocessIdentifySteadyState,
        "params": [
            ("identify_feature", "column", "", "判别稳态/动态的列名"),
            ("window_size", "int", 20, "滑动窗口长度"),
            ("threshold", "float", 0.05, "标准差阈值（见相对模式开关）"),
            ("b_relative", "bool", True, "阈值按均值相对比例计算"),
        ],
        "requires_columns": [],
    },
    "physical_outlier": {
        "display": PreprocessIdentifyPhysicalOutliers.name,
        "cls": PreprocessIdentifyPhysicalOutliers,
        "params": [
            ("identify_feature", "column", "", "检验列名"),
            ("lower_bound", "float", -1e12, "下界（小于视为异常）"),
            ("upper_bound", "float", 1e12, "上界（大于视为异常）"),
        ],
        "requires_columns": [],
    },
    "statistical_outlier": {
        "display": PreprocessIdentifyStatisticalOutliers.name,
        "cls": PreprocessIdentifyStatisticalOutliers,
        "params": [
            ("identify_feature", "column", "", "统计异常检验列名"),
            ("sigma_factor", "float", 3.0, "Sigma 倍数（默认 3.0）"),
        ],
        "requires_columns": [],
    },
    "smoothing": {
        "display": PreprocessSmoothing.name,
        "cls": PreprocessSmoothing,
        "params": [
            ("process_feature", "column", "", "平滑列名"),
            ("alpha", "float", 0.85, "EWMA 系数 alpha (0~1]"),
        ],
        "requires_columns": [],
    },
    "smoothing_all": {
        "display": PreprocessSmoothingAll.name,
        "cls": PreprocessSmoothingAll,
        "params": [
            ("alpha", "float", 0.85, "EWMA 系数 alpha（全部选中数值列）"),
        ],
        "requires_columns": [],
    },
    "new_entry": {
        "display": PreprocessMakeNewEntry.name,
        "cls": PreprocessMakeNewEntry,
        "params": [
            ("new_feature_name", "str", "", "新列名"),
            ("operation", "choice", "subtract", "运算方式"),
            (
                "formula",
                "str",
                "x0 - x1",
                "自定义公式（x0、x1… 依次对应下方所选列）",
            ),
        ],
        "requires_columns": [],
        "choices": {"operation": list(NEW_ENTRY_OPERATION_ORDER)},
    },
}

_FORMULA_VAR_RE = re.compile(r"\bx(\d+)\b")

_ALLOWED_BINOPS: dict[type[ast.operator], Any] = {
    ast.Add: op_mod.add,
    ast.Sub: op_mod.sub,
    ast.Mult: op_mod.mul,
    ast.Div: op_mod.truediv,
    ast.FloorDiv: op_mod.floordiv,
    ast.Mod: op_mod.mod,
    ast.Pow: op_mod.pow,
    ast.BitAnd: op_mod.and_,
    ast.BitOr: op_mod.or_,
}

_ALLOWED_UNARYOPS: dict[type[ast.unaryop], Any] = {
    ast.UAdd: op_mod.pos,
    ast.USub: op_mod.neg,
    ast.Invert: op_mod.invert,
}

_ALLOWED_CMPOPS: dict[type[ast.cmpop], Any] = {
    ast.Eq: op_mod.eq,
    ast.NotEq: op_mod.ne,
    ast.Lt: op_mod.lt,
    ast.LtE: op_mod.le,
    ast.Gt: op_mod.gt,
    ast.GtE: op_mod.ge,
}

_ALLOWED_CALLS: dict[str, Callable[..., Any]] = {
    "abs": abs,
    "pow": pow,
    "minimum": np.minimum,
    "maximum": np.maximum,
    "sqrt": np.sqrt,
    "log": np.log,
    "exp": np.exp,
}


def normalize_new_entry_params(params: dict[str, Any] | None) -> dict[str, Any]:
    """Normalize ``new_entry`` step parameters across legacy and current formats."""
    p = dict(params or {})
    op = str(p.get("operation", "subtract")).strip()
    if op == "lambda_expr":
        p["operation"] = "formula"
    if "formula" not in p and p.get("expression") is not None:
        p["formula"] = p["expression"]
    p.pop("expression", None)
    op = str(p.get("operation", "subtract")).strip()
    if op not in _VALID_NEW_ENTRY_OPERATIONS:
        p["operation"] = "subtract"
    return p


def formula_placeholder_indices(formula: str) -> set[int]:
    return {int(m.group(1)) for m in _FORMULA_VAR_RE.finditer(formula or "")}


def infer_formula_var_count(formula: str) -> int:
    text = (formula or "").strip()
    if not text:
        return 1
    ids = formula_placeholder_indices(text)
    if not ids:
        return 1
    return max(ids) + 1


def infer_new_entry_feature_count(params: dict[str, Any] | None) -> int:
    p = normalize_new_entry_params(params or {})
    op = str(p.get("operation", "subtract")).strip()
    if op in NEW_ENTRY_BUILTIN:
        return NEW_ENTRY_BUILTIN[op][1]
    if op == "formula":
        return infer_formula_var_count(str(p.get("formula", "")))
    cols = p.get("feature_columns")
    if isinstance(cols, list) and cols:
        return len(cols)
    return 2


def _resolve_new_entry_features(
    params: dict[str, Any], required_count: int
) -> list[str]:
    raw = params.get("feature_columns")
    features: list[str] = []
    if isinstance(raw, list):
        features = [str(x).strip() for x in raw if str(x).strip()]
    if not features:
        a = str(params.get("column_a", "")).strip()
        b = str(params.get("column_b", "")).strip()
        features = [x for x in [a, b] if x]
    if len(features) != required_count:
        raise ValueError(
            f"新建派生列所需输入列数量应为 {required_count}，当前为 {len(features)}。"
        )
    return features


def _eval_formula_ast(node: ast.AST, env: dict[str, Any]) -> Any:
    if isinstance(node, ast.Expression):
        return _eval_formula_ast(node.body, env)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float, complex, bool)) or node.value is None:
            return node.value
        raise ValueError("公式中仅允许数值或布尔常量。")
    if isinstance(node, ast.Name):
        if node.id in env:
            return env[node.id]
        raise ValueError(f"公式中存在未识别的变量名: {node.id}")
    if isinstance(node, ast.UnaryOp):
        if type(node.op) not in _ALLOWED_UNARYOPS:
            raise ValueError(f"不支持的单目运算符: {type(node.op).__name__}")
        return _ALLOWED_UNARYOPS[type(node.op)](
            _eval_formula_ast(node.operand, env)
        )
    if isinstance(node, ast.BinOp):
        if type(node.op) not in _ALLOWED_BINOPS:
            raise ValueError(f"不支持的二元运算符: {type(node.op).__name__}")
        return _ALLOWED_BINOPS[type(node.op)](
            _eval_formula_ast(node.left, env),
            _eval_formula_ast(node.right, env),
        )
    if isinstance(node, ast.Compare):
        if len(node.ops) != 1 or len(node.comparators) != 1:
            raise ValueError("暂不支持链式比较，请拆成多步或使用位与 &。")
        cop = node.ops[0]
        if type(cop) not in _ALLOWED_CMPOPS:
            raise ValueError(f"不支持的比较运算符: {type(cop).__name__}")
        return _ALLOWED_CMPOPS[type(cop)](
            _eval_formula_ast(node.left, env),
            _eval_formula_ast(node.comparators[0], env),
        )
    if isinstance(node, ast.Call):
        if node.keywords:
            raise ValueError("公式函数调用不支持关键字参数。")
        if isinstance(node.func, ast.Name):
            name = node.func.id
            if name not in _ALLOWED_CALLS:
                raise ValueError(f"不允许调用的函数: {name}")
            args = [_eval_formula_ast(a, env) for a in node.args]
            return _ALLOWED_CALLS[name](*args)
        raise ValueError("仅支持直接调用受信任的数学函数，如 abs(x0)。")
    raise ValueError(f"不支持的公式语法节点: {type(node).__name__}")


def eval_new_entry_formula(formula: str, series_args: tuple[Any, ...]) -> Any:
    """Safely evaluate a column arithmetic formula using an AST whitelist."""
    text = (formula or "").strip()
    if not text:
        raise ValueError("计算公式不能为空。")
    tree = ast.parse(text, mode="eval")
    env: dict[str, Any] = {f"x{i}": s for i, s in enumerate(series_args)}
    return _eval_formula_ast(tree, env)


def pipeline_derived_new_column_names(steps: list[dict[str, Any]]) -> frozenset[str]:
    """Return column names that will be created dynamically by ``new_entry`` steps."""
    names: set[str] = set()
    for step in steps:
        if step.get("step_id") != "new_entry":
            continue
        name = str((step.get("params") or {}).get("new_feature_name", "")).strip()
        if name:
            names.add(name)
    return frozenset(names)


def list_step_ids() -> list[str]:
    return list(STEP_SPECS.keys())


def get_step_spec(step_id: str) -> dict[str, Any]:
    if step_id not in STEP_SPECS:
        raise KeyError(f"未知预处理步骤: {step_id}")
    return STEP_SPECS[step_id]


def default_params_for_step(step_id: str) -> dict[str, Any]:
    spec = get_step_spec(step_id)
    return {key: default for key, _typ, default, _label in spec["params"]}


def pipeline_order_warnings(steps: list[dict[str, Any]]) -> list[str]:
    """Return non-fatal advisory warnings about step ordering."""
    warnings: list[str] = []
    seen_blocks = False
    for step in steps:
        sid = step.get("step_id", "")
        if sid == "mark_data":
            seen_blocks = True
        if sid == "trim_startup_shutdown" and not seen_blocks:
            warnings.append(
                "「连续段首尾截断」需要在「活跃/停机状态分段标记」之后执行。"
            )
    return warnings


def build_pipeline_from_ui_state(steps: list[dict[str, Any]]) -> list[list[Any]]:
    """Compile serialized UI step dicts into executable ``[StepClass, args]`` entries."""
    pipeline: list[list[Any]] = []
    for step in steps:
        step_id = step["step_id"]
        spec = get_step_spec(step_id)
        cls = spec["cls"]
        p = step.get("params") or default_params_for_step(step_id)

        if step_id == "new_entry":
            p = normalize_new_entry_params(p)
            op = str(p.get("operation", "subtract")).strip()
            if op in NEW_ENTRY_BUILTIN:
                fn, required_count = NEW_ENTRY_BUILTIN[op]
            elif op == "formula":
                formula_text = str(p.get("formula", ""))
                required_count = infer_formula_var_count(formula_text)

                def _make_formula_fn(ft: str) -> Callable[..., Any]:
                    def _fn(*series: Any) -> Any:
                        return eval_new_entry_formula(ft, series)

                    return _fn

                fn = _make_formula_fn(formula_text)
            else:
                raise ValueError(f"不支持的派生列运算类型: {op}")
            features = _resolve_new_entry_features(p, required_count)
            pipeline.append([cls, [p.get("new_feature_name", ""), fn, *features]])
        elif step_id == "smoothing_all":
            pipeline.append([cls, [float(p["alpha"])]])
        elif step_id == "mark_data":
            pipeline.append([cls, [p["identify_feature"], float(p["lower_bound"])]])
        elif step_id == "trim_startup_shutdown":
            pipeline.append([cls, [int(p["trim_front"]), int(p["trim_back"])]])
        elif step_id == "steady_state":
            pipeline.append(
                [
                    cls,
                    [
                        p["identify_feature"],
                        int(p["window_size"]),
                        float(p["threshold"]),
                        bool(p["b_relative"]),
                    ],
                ]
            )
        elif step_id == "physical_outlier":
            pipeline.append(
                [
                    cls,
                    [
                        p["identify_feature"],
                        float(p["lower_bound"]),
                        float(p["upper_bound"]),
                    ],
                ]
            )
        elif step_id == "statistical_outlier":
            sigma_factor = float(p.get("sigma_factor", 3.0))
            pipeline.append([cls, [p["identify_feature"], sigma_factor]])
        elif step_id == "smoothing":
            pipeline.append([cls, [p["process_feature"], float(p["alpha"])]])
        else:
            raise KeyError(step_id)
    return pipeline
