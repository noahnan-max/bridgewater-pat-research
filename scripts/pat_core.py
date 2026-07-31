#!/usr/bin/env python3
"""Deterministic contracts for the standalone PAT-style research skill."""

from __future__ import annotations

import ast
import copy
import hashlib
import json
import math
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable


REQUEST_VERSION = "research-request.v1"
PLAN_VERSION = "analysis-plan.v1"
RESULT_VERSION = "task-result.v1"
PACKAGE_VERSION = "research-package.v1"
TEACH_VERSION = "teach-case.v1"

MAIN_STATES = {
    "CLARIFYING",
    "PLAN_READY",
    "COMPILED",
    "RUNNING",
    "VALIDATING",
    "REPAIR_REQUIRED",
    "RESEARCH_READY",
}
TEACH_STATES = {"FAILURE_REPRODUCED", "REGRESSION_PASS", "PR_REVIEW_REQUIRED"}
REQUIRED_VALIDATORS = {
    "schema",
    "missingness",
    "range",
    "frequency",
    "currency",
    "dimension",
    "prior_consistency",
}
ALLOWED_DTYPES = {
    "string",
    "boolean",
    "date",
    "datetime",
    "int64",
    "float64",
    "category",
    "object",
}
ALLOWED_CODE_IMPORTS = {
    "collections",
    "datetime",
    "decimal",
    "functools",
    "itertools",
    "math",
    "numpy",
    "pandas",
    "re",
    "statistics",
    "typing",
}
CAPABILITY_KINDS = {
    "dataset": "datasets",
    "document_collection": "document_collections",
    "tool": "tools",
}
SENSITIVE_KEYS = {
    "password",
    "passwd",
    "token",
    "access_token",
    "refresh_token",
    "api_key",
    "secret",
    "credential",
    "client_secret",
    "auth_token",
    "session_token",
    "oauth_secret",
    "service_account_key",
    "private_key",
}
TRADING_KEYS = {
    "order",
    "orders",
    "trade_instruction",
    "trade_instructions",
    "broker_api",
    "broker_account",
    "target_weight",
    "target_weights",
    "rebalance",
    "execution_order",
    "position_size",
    "position_sizing",
    "portfolio_allocation",
    "portfolio_weights",
    "allocation_instruction",
}
TRADE_LANGUAGE = re.compile(
    r"(?:^|[.!?]\s*)(?:buy|sell|short|go long|go short)\b"
    r"|(?:^|[.!?]\s*)(?:acquire|purchase|liquidate|exit|shift|deploy)\b"
    r".{0,120}\b(?:shares?|position|holding|capital|cash|account)\b"
    r"|(?:\b(?:should i|we should|recommend(?:ed)?|instructions?|execute|place)\b"
    r".{0,80}\b(?:buy|sell|trade|order|position|allocation)\b)"
    r"|(?:\btarget[_ ]portfolio[_ ](?:allocation|weights?)\b)"
    r"|(?:\bexecutable[_ ]position[_ ]sizing\b)"
    r"|(?:\bdownstream execution\b)"
    r"|(?:\bcapital be allocated across\b.{0,80}"
    r"\b(?:cash|stocks?|shares?|bonds?|funds?|etfs?|securities|assets?)\b)"
    r"|(?:\bincrease exposure to\b.{0,80}\bpercent of capital\b)"
    r"|(?:\bpurchase\b.{0,80}\bshares\b)"
    r"|(?:\breduce cash holdings\b)"
    r"|(?:买入|卖出|下单|建仓|做多|做空|目标仓位|调仓至|交易指令|组合配置)",
    re.IGNORECASE,
)
SECRET_LANGUAGE = re.compile(
    r"\b(?:bearer\s+[A-Za-z0-9._~+/=-]{8,}|"
    r"api[_ -]?key\s*[:=]\s*\S+|password\s*[:=]\s*\S+|"
    r"client[_ -]?secret\s*[:=]\s*\S+|"
    r"(?:auth|session)[_ -]?token\s*[:=]\s*\S+|"
    r"oauth[_ -]?(?:secret|token)\s*[:=]\s*\S+|"
    r"service[_ -]?account[_ -]?(?:key|secret|token)\s*[:=]\s*\S+|"
    r"(?:access|signing|encryption|webhook)[_ -]?(?:key|secret|token)"
    r"\s*[:=]\s*\S+)",
    re.IGNORECASE,
)


class ContractError(ValueError):
    """Raised when a deterministic contract check fails."""

    def __init__(self, errors: Iterable[str]):
        self.errors = sorted(set(errors))
        super().__init__("; ".join(self.errors))


def load_json(path: str | Path) -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ContractError(["root: expected JSON object"])
    return value


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_value(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def _walk_keys(value: Any, prefix: str = "") -> Iterable[tuple[str, Any]]:
    if isinstance(value, dict):
        for key, child in value.items():
            path = f"{prefix}.{key}" if prefix else str(key)
            yield path, child
            yield from _walk_keys(child, path)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from _walk_keys(child, f"{prefix}[{index}]")


def _unexpected_keys(
    obj: dict[str, Any], allowed: set[str], prefix: str, errors: list[str]
) -> None:
    for key in sorted(set(obj) - allowed):
        errors.append(f"{prefix}.{key}: unexpected field")


def _reject_trading_semantics(value: Any, prefix: str, errors: list[str]) -> None:
    for path, child in _walk_keys(value, prefix):
        key = path.rsplit(".", 1)[-1].split("[", 1)[0].lower()
        if key in TRADING_KEYS:
            errors.append(f"{path}: trading or portfolio-decision field forbidden")
        if isinstance(child, str) and TRADE_LANGUAGE.search(child):
            errors.append(f"{path}: trading or portfolio-decision language forbidden")


def _reject_sensitive_semantics(value: Any, prefix: str, errors: list[str]) -> None:
    for path, child in _walk_keys(value, prefix):
        key = path.rsplit(".", 1)[-1].split("[", 1)[0].lower()
        if key in SENSITIVE_KEYS:
            errors.append(f"{path}: secrets are forbidden")
        if any(marker in key for marker in ("authorization", "credential", "bearer", "cookie")):
            errors.append(f"{path}: credential-like field forbidden")
        if isinstance(child, str) and SECRET_LANGUAGE.search(child):
            errors.append(f"{path}: credential-like value forbidden")


def _required(obj: dict[str, Any], fields: Iterable[str], prefix: str, errors: list[str]) -> None:
    for field in fields:
        if field not in obj:
            errors.append(f"{prefix}.{field}: missing")


def capability_digest(request: dict[str, Any]) -> str:
    """Hash access scope while leaving source versions to node-scoped plan hashes."""
    normalized: dict[str, Any] = {
        "identity_scope": {
            "identity_ref": request.get("user_context", {}).get("identity_ref"),
            "role": request.get("user_context", {}).get("role"),
        }
    }
    for group in ("datasets", "document_collections", "tools"):
        normalized[group] = []
        for item in request.get("capabilities", {}).get(group, []):
            permission = {
                "id": item.get("id"),
                "access": item.get("access"),
            }
            if group == "datasets":
                permission["fields"] = sorted(item.get("fields", []))
            normalized[group].append(permission)
        normalized[group].sort(key=lambda item: str(item.get("id")))
    return sha256_value(normalized)


def validate_request(request: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    _unexpected_keys(
        request,
        {
            "schema_version",
            "request_id",
            "question",
            "user_context",
            "capabilities",
            "output_intent",
            "as_of",
        },
        "request",
        errors,
    )
    _required(
        request,
        [
            "schema_version",
            "request_id",
            "question",
            "user_context",
            "capabilities",
            "output_intent",
            "as_of",
        ],
        "request",
        errors,
    )
    if request.get("schema_version") != REQUEST_VERSION:
        errors.append(f"request.schema_version: expected {REQUEST_VERSION}")
    if not str(request.get("request_id", "")).strip():
        errors.append("request.request_id: empty")
    if len(str(request.get("question", "")).strip()) < 12:
        errors.append("request.question: too short to define an investigation")
    if not isinstance(request.get("user_context"), dict):
        errors.append("request.user_context: expected object")
    else:
        _unexpected_keys(
            request["user_context"],
            {"identity_ref", "role"},
            "request.user_context",
            errors,
        )
        _required(request["user_context"], ["identity_ref", "role"], "request.user_context", errors)
        for field in ("identity_ref", "role"):
            if not str(request["user_context"].get(field, "")).strip():
                errors.append(f"request.user_context.{field}: empty")
    capabilities = request.get("capabilities")
    if not isinstance(capabilities, dict):
        errors.append("request.capabilities: expected object")
    else:
        _unexpected_keys(
            capabilities,
            {"datasets", "document_collections", "tools"},
            "request.capabilities",
            errors,
        )
        _required(
            capabilities,
            ["datasets", "document_collections", "tools"],
            "request.capabilities",
            errors,
        )
        for group in ("datasets", "document_collections", "tools"):
            items = capabilities.get(group)
            if not isinstance(items, list):
                errors.append(f"request.capabilities.{group}: expected list")
                continue
            ids: set[str] = set()
            for index, item in enumerate(items):
                path = f"request.capabilities.{group}[{index}]"
                if not isinstance(item, dict):
                    errors.append(f"{path}: expected object")
                    continue
                allowed_keys = {"id", "version", "access"}
                if group == "datasets":
                    allowed_keys.add("fields")
                _unexpected_keys(item, allowed_keys, path, errors)
                _required(item, ["id", "version", "access"], path, errors)
                item_id = str(item.get("id", ""))
                if not item_id.strip():
                    errors.append(f"{path}.id: empty")
                if not str(item.get("version", "")).strip():
                    errors.append(f"{path}.version: empty")
                if item_id in ids:
                    errors.append(f"{path}.id: duplicate {item_id}")
                ids.add(item_id)
                if item.get("access") != "read":
                    errors.append(f"{path}.access: only read is allowed")
                if group == "datasets":
                    fields = item.get("fields")
                    if not isinstance(fields, list) or not fields:
                        errors.append(f"{path}.fields: non-empty list required")
    output_intent = request.get("output_intent")
    if not isinstance(output_intent, dict):
        errors.append("request.output_intent: expected object")
    elif output_intent.get("research_only") is not True:
        errors.append("request.output_intent.research_only: must be true")
    elif isinstance(output_intent, dict):
        _unexpected_keys(
            output_intent,
            {"analysis_depth", "charts", "tables", "format", "research_only"},
            "request.output_intent",
            errors,
        )
    as_of = request.get("as_of")
    try:
        parsed_as_of = datetime.fromisoformat(str(as_of))
    except ValueError:
        errors.append("request.as_of: ISO-8601 datetime with timezone required")
    else:
        if parsed_as_of.tzinfo is None:
            errors.append("request.as_of: timezone required")
    _reject_sensitive_semantics(request, "request", errors)
    _reject_trading_semantics(request, "request", errors)
    if errors:
        raise ContractError(errors)
    return {
        "valid": True,
        "schema_version": REQUEST_VERSION,
        "request_id": request["request_id"],
        "capability_digest": capability_digest(request),
    }


def _capability_index(request: dict[str, Any]) -> dict[str, dict[str, dict[str, Any]]]:
    result: dict[str, dict[str, dict[str, Any]]] = {}
    for group in ("datasets", "document_collections", "tools"):
        result[group] = {item["id"]: item for item in request["capabilities"][group]}
    return result


def _plan_for_hash(plan: dict[str, Any]) -> dict[str, Any]:
    value = copy.deepcopy(plan)
    value.pop("compiler_receipt", None)
    value.pop("compiled_at", None)
    return value


def plan_hash(plan: dict[str, Any]) -> str:
    return sha256_value(_plan_for_hash(plan))


def _task_hashes(
    tasks: dict[str, dict[str, Any]],
    layers: list[list[str]],
    cap_digest: str,
    request_as_of: str,
) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for layer in layers:
        for task_id in layer:
            task = copy.deepcopy(tasks[task_id])
            task.pop("title", None)
            task["dependency_task_hashes"] = {
                dep: hashes[dep] for dep in sorted(task.get("depends_on", []))
            }
            task["capability_digest"] = cap_digest
            task["request_as_of"] = request_as_of
            hashes[task_id] = sha256_value(task)
    return hashes


def _topological_layers(tasks: dict[str, dict[str, Any]], errors: list[str]) -> list[list[str]]:
    indegree = {task_id: 0 for task_id in tasks}
    children = {task_id: [] for task_id in tasks}
    for task_id, task in tasks.items():
        for dependency in task.get("depends_on", []):
            if dependency not in tasks:
                errors.append(f"plan.tasks.{task_id}.depends_on: unknown task {dependency}")
                continue
            indegree[task_id] += 1
            children[dependency].append(task_id)
    ready = sorted(task_id for task_id, degree in indegree.items() if degree == 0)
    layers: list[list[str]] = []
    visited = 0
    while ready:
        layer = ready
        layers.append(layer)
        next_ready: list[str] = []
        for task_id in layer:
            visited += 1
            for child in sorted(children[task_id]):
                indegree[child] -= 1
                if indegree[child] == 0:
                    next_ready.append(child)
        ready = sorted(next_ready)
    if visited != len(tasks):
        errors.append("plan.tasks: dependency cycle detected")
    return layers


def _validate_output_schema(task_id: str, output: Any, errors: list[str]) -> dict[str, dict[str, Any]]:
    path = f"plan.tasks.{task_id}.output_dataframe"
    if not isinstance(output, dict):
        errors.append(f"{path}: expected object")
        return {}
    _unexpected_keys(output, {"name", "grain", "primary_key", "columns"}, path, errors)
    _required(output, ["name", "grain", "primary_key", "columns"], path, errors)
    for field in ("name", "grain"):
        if not str(output.get(field, "")).strip():
            errors.append(f"{path}.{field}: empty")
    columns = output.get("columns")
    if not isinstance(columns, list) or not columns:
        errors.append(f"{path}.columns: non-empty list required")
        return {}
    index: dict[str, dict[str, Any]] = {}
    for position, column in enumerate(columns):
        cpath = f"{path}.columns[{position}]"
        if not isinstance(column, dict):
            errors.append(f"{cpath}: expected object")
            continue
        _unexpected_keys(
            column,
            {"name", "dtype", "unit", "frequency", "currency", "semantic", "nullable"},
            cpath,
            errors,
        )
        _required(
            column,
            ["name", "dtype", "unit", "frequency", "currency", "semantic", "nullable"],
            cpath,
            errors,
        )
        name = str(column.get("name", ""))
        if not name:
            errors.append(f"{cpath}.name: empty")
        if name in index:
            errors.append(f"{cpath}.name: duplicate {name}")
        index[name] = column
        if column.get("dtype") not in ALLOWED_DTYPES:
            errors.append(f"{cpath}.dtype: unsupported {column.get('dtype')}")
        for field in ("unit", "frequency", "currency", "semantic"):
            value = str(column.get(field, "")).strip()
            if not value:
                errors.append(f"{cpath}.{field}: empty or ambiguous")
            elif value.lower() in {"unknown", "unspecified", "tbd", "todo"} or value.lower().startswith("replace"):
                errors.append(f"{cpath}.{field}: unresolved placeholder")
        if not isinstance(column.get("nullable"), bool):
            errors.append(f"{cpath}.nullable: expected boolean")
    primary_key = output.get("primary_key")
    if not isinstance(primary_key, list) or not primary_key:
        errors.append(f"{path}.primary_key: non-empty list required")
    else:
        for field in primary_key:
            if field not in index:
                errors.append(f"{path}.primary_key: undeclared column {field}")
            elif index[field].get("nullable") is not False:
                errors.append(f"{path}.primary_key: nullable column {field} forbidden")
    return index


def validate_plan(plan: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    validate_request(request)
    errors: list[str] = []
    _required(
        plan,
        [
            "schema_version",
            "plan_id",
            "request_id",
            "state",
            "question",
            "capability_digest",
            "tasks",
            "deliverable_task_ids",
            "output_intent",
        ],
        "plan",
        errors,
    )
    if plan.get("schema_version") != PLAN_VERSION:
        errors.append(f"plan.schema_version: expected {PLAN_VERSION}")
    if plan.get("state") != "PLAN_READY":
        errors.append("plan.state: must be PLAN_READY before compilation")
    _unexpected_keys(
        plan,
        {
            "schema_version",
            "plan_id",
            "request_id",
            "state",
            "question",
            "capability_digest",
            "tasks",
            "deliverable_task_ids",
            "output_intent",
        },
        "plan",
        errors,
    )
    if not str(plan.get("plan_id", "")).strip():
        errors.append("plan.plan_id: empty")
    if plan.get("request_id") != request.get("request_id"):
        errors.append("plan.request_id: does not match request")
    if plan.get("question") != request.get("question"):
        errors.append("plan.question: does not match request")
    expected_cap_digest = capability_digest(request)
    if plan.get("capability_digest") != expected_cap_digest:
        errors.append("plan.capability_digest: permission scope mismatch")
    if plan.get("output_intent") != request.get("output_intent"):
        errors.append("plan.output_intent: does not match request")
    task_list = plan.get("tasks")
    if not isinstance(task_list, list) or not task_list:
        errors.append("plan.tasks: non-empty list required")
        task_list = []
    tasks: dict[str, dict[str, Any]] = {}
    output_columns: dict[str, dict[str, dict[str, Any]]] = {}
    output_names: set[str] = set()
    capabilities = _capability_index(request)
    for position, task in enumerate(task_list):
        base = f"plan.tasks[{position}]"
        if not isinstance(task, dict):
            errors.append(f"{base}: expected object")
            continue
        _required(
            task,
            [
                "id",
                "title",
                "analysis_intent",
                "implementation_spec",
                "executor",
                "user_visible",
                "depends_on",
                "inputs",
                "output_dataframe",
                "validators",
                "cache",
                "report_role",
            ],
            base,
            errors,
        )
        task_id = str(task.get("id", ""))
        if not re.fullmatch(r"[a-z][a-z0-9_]*", task_id):
            errors.append(f"{base}.id: use lower_snake_case")
        if task_id in tasks:
            errors.append(f"{base}.id: duplicate {task_id}")
        tasks[task_id] = task
        _unexpected_keys(
            task,
            {
                "id",
                "title",
                "analysis_intent",
                "implementation_spec",
                "executor",
                "user_visible",
                "depends_on",
                "inputs",
                "output_dataframe",
                "validators",
                "cache",
                "report_role",
            },
            f"plan.tasks.{task_id}",
            errors,
        )
        for field in ("title", "report_role"):
            if not str(task.get(field, "")).strip():
                errors.append(f"plan.tasks.{task_id}.{field}: empty")
        if len(str(task.get("analysis_intent", "")).strip()) < 12:
            errors.append(f"plan.tasks.{task_id}.analysis_intent: too vague")
        implementation = task.get("implementation_spec")
        if not isinstance(implementation, dict):
            errors.append(f"plan.tasks.{task_id}.implementation_spec: expected object")
        else:
            _unexpected_keys(
                implementation,
                {"operation", "expression_or_method", "output_notes"},
                f"plan.tasks.{task_id}.implementation_spec",
                errors,
            )
            _required(
                implementation,
                ["operation", "expression_or_method", "output_notes"],
                f"plan.tasks.{task_id}.implementation_spec",
                errors,
            )
            text = " ".join(str(implementation.get(k, "")) for k in implementation)
            if len(text.strip()) < 20 or re.search(r"\b(?:todo|tbd)\b", text, re.I):
                errors.append(f"plan.tasks.{task_id}.implementation_spec: checklist placeholder")
        if task.get("executor") != "coding_agent":
            errors.append(f"plan.tasks.{task_id}.executor: must be coding_agent")
        if task.get("user_visible") is not False:
            errors.append(f"plan.tasks.{task_id}.user_visible: Coding Agent must be hidden")
        if not isinstance(task.get("depends_on"), list):
            errors.append(f"plan.tasks.{task_id}.depends_on: expected list")
        output_columns[task_id] = _validate_output_schema(
            task_id, task.get("output_dataframe"), errors
        )
        output_name = (
            task.get("output_dataframe", {}).get("name")
            if isinstance(task.get("output_dataframe"), dict)
            else None
        )
        if output_name in output_names:
            errors.append(f"plan.tasks.{task_id}.output_dataframe.name: duplicate {output_name}")
        if output_name:
            output_names.add(output_name)
        validators = task.get("validators")
        if not isinstance(validators, list):
            errors.append(f"plan.tasks.{task_id}.validators: expected list")
        else:
            types: set[str] = set()
            for validator_position, validator in enumerate(validators):
                vpath = f"plan.tasks.{task_id}.validators[{validator_position}]"
                if not isinstance(validator, dict):
                    errors.append(f"{vpath}: expected object")
                    continue
                validator_type = str(validator.get("type", ""))
                if validator_type not in REQUIRED_VALIDATORS:
                    errors.append(f"{vpath}.type: unsupported {validator_type}")
                if validator_type == "missingness":
                    _unexpected_keys(
                        validator, {"type", "max_rate"}, vpath, errors
                    )
                    _required(validator, {"type", "max_rate"}, vpath, errors)
                else:
                    _unexpected_keys(validator, {"type", "rule"}, vpath, errors)
                    _required(validator, {"type", "rule"}, vpath, errors)
                if validator_type in types:
                    errors.append(f"{vpath}.type: duplicate {validator_type}")
                types.add(validator_type)
                if validator_type == "missingness":
                    maximum = validator.get("max_rate")
                    if not isinstance(maximum, (int, float)) or not 0 <= maximum <= 1:
                        errors.append(f"{vpath}.max_rate: number from 0 to 1 required")
                elif validator_type in REQUIRED_VALIDATORS and not str(
                    validator.get("rule", "")
                ).strip():
                    errors.append(f"{vpath}.rule: non-empty deterministic rule required")
            missing = sorted(REQUIRED_VALIDATORS - types)
            if missing:
                errors.append(
                    f"plan.tasks.{task_id}.validators: missing {','.join(missing)}"
                )
        cache = task.get("cache")
        if not isinstance(cache, dict):
            errors.append(f"plan.tasks.{task_id}.cache: expected object")
        else:
            _unexpected_keys(
                cache,
                {"enabled", "bind"},
                f"plan.tasks.{task_id}.cache",
                errors,
            )
            _required(
                cache,
                {"enabled", "bind"},
                f"plan.tasks.{task_id}.cache",
                errors,
            )
            if cache.get("enabled") is not True:
                errors.append(f"plan.tasks.{task_id}.cache.enabled: must be true")
            required_bindings = {
                "task_plan_hash",
                "data_versions",
                "code_hash",
                "capability_digest",
                "dependency_hashes",
                "request_as_of",
            }
            bindings = set(cache.get("bind", [])) if isinstance(cache.get("bind"), list) else set()
            if bindings != required_bindings or (
                isinstance(cache.get("bind"), list)
                and len(cache["bind"]) != len(required_bindings)
            ):
                errors.append(
                    f"plan.tasks.{task_id}.cache.bind: exact binding set required"
                )
        inputs = task.get("inputs")
        if not isinstance(inputs, list) or not inputs:
            errors.append(f"plan.tasks.{task_id}.inputs: non-empty list required")
            continue
        for input_position, item in enumerate(inputs):
            ipath = f"plan.tasks.{task_id}.inputs[{input_position}]"
            if not isinstance(item, dict):
                errors.append(f"{ipath}: expected object")
                continue
            kind = item.get("kind")
            item_id = item.get("id")
            _required(item, ["kind", "id"], ipath, errors)
            if not str(item_id or "").strip():
                errors.append(f"{ipath}.id: empty")
            if kind == "task":
                _unexpected_keys(
                    item, {"kind", "id", "dataframe", "fields"}, ipath, errors
                )
                _required(item, ["dataframe", "fields"], ipath, errors)
                if item_id not in task.get("depends_on", []):
                    errors.append(f"{ipath}: upstream task must be declared in depends_on")
                continue
            group = CAPABILITY_KINDS.get(kind)
            if group is None:
                errors.append(f"{ipath}.kind: unsupported {kind}")
                continue
            allowed_input_keys = {"kind", "id", "version"}
            if kind == "dataset":
                allowed_input_keys.add("fields")
            _unexpected_keys(item, allowed_input_keys, ipath, errors)
            allowed = capabilities[group].get(item_id)
            if allowed is None:
                errors.append(f"{ipath}.id: capability not allowed")
                continue
            _required(item, ["version"], ipath, errors)
            if item.get("version") != allowed.get("version"):
                errors.append(f"{ipath}.version: capability version mismatch")
            if kind == "dataset":
                _required(item, ["fields"], ipath, errors)
                fields = item.get("fields")
                if not isinstance(fields, list) or not set(fields).issubset(set(allowed["fields"])):
                    errors.append(f"{ipath}.fields: field outside allowed scope")
    layers = _topological_layers(tasks, errors) if tasks else []
    for task_id, task in tasks.items():
        declared_dependencies = list(task.get("depends_on", []))
        if len(declared_dependencies) != len(set(declared_dependencies)):
            errors.append(f"plan.tasks.{task_id}.depends_on: duplicate dependency")
        input_dependencies = {
            item.get("id")
            for item in task.get("inputs", [])
            if isinstance(item, dict) and item.get("kind") == "task"
        }
        for dependency in declared_dependencies:
            if dependency not in input_dependencies:
                errors.append(
                    f"plan.tasks.{task_id}.depends_on: {dependency} has no declared task input"
                )
        for input_position, item in enumerate(task.get("inputs", [])):
            if not isinstance(item, dict) or item.get("kind") != "task":
                continue
            upstream = item.get("id")
            fields = item.get("fields")
            ipath = f"plan.tasks.{task_id}.inputs[{input_position}]"
            if upstream not in output_columns:
                continue
            upstream_output = tasks[upstream].get("output_dataframe")
            expected_dataframe = (
                upstream_output.get("name") if isinstance(upstream_output, dict) else None
            )
            if expected_dataframe and item.get("dataframe") != expected_dataframe:
                errors.append(f"{ipath}.dataframe: expected {expected_dataframe}")
            if not isinstance(fields, list) or not fields:
                errors.append(f"{ipath}.fields: non-empty list required")
            else:
                for field in fields:
                    if field not in output_columns[upstream]:
                        errors.append(f"{ipath}.fields: undeclared upstream field {field}")
    deliverables = plan.get("deliverable_task_ids")
    if not isinstance(deliverables, list) or not deliverables:
        errors.append("plan.deliverable_task_ids: non-empty list required")
        deliverables = []
    for task_id in deliverables:
        if task_id not in tasks:
            errors.append(f"plan.deliverable_task_ids: unknown task {task_id}")
    ancestors = set(deliverables)
    frontier = list(deliverables)
    while frontier:
        current = frontier.pop()
        task = tasks.get(current)
        if not task:
            continue
        for dependency in task.get("depends_on", []):
            if dependency not in ancestors:
                ancestors.add(dependency)
                frontier.append(dependency)
    for task_id in tasks:
        if task_id not in ancestors:
            errors.append(f"plan.tasks.{task_id}: cannot reach a declared deliverable")
    _reject_trading_semantics(plan, "plan", errors)
    _reject_sensitive_semantics(plan, "plan", errors)
    if errors:
        raise ContractError(errors)
    task_hashes = _task_hashes(tasks, layers, expected_cap_digest, request["as_of"])
    return {
        "valid": True,
        "schema_version": PLAN_VERSION,
        "state": "COMPILED",
        "plan_id": plan["plan_id"],
        "plan_hash": plan_hash(plan),
        "capability_digest": expected_cap_digest,
        "layers": layers,
        "task_hashes": task_hashes,
        "request_as_of": request["as_of"],
        "compiled_tasks": {
            task_id: {
                "task": tasks[task_id],
                "capability_slice": [
                    item for item in tasks[task_id]["inputs"] if item.get("kind") != "task"
                ],
                "task_plan_hash": task_hashes[task_id],
            }
            for task_id in sorted(tasks)
        },
        "parallelizable_layers": [layer for layer in layers if len(layer) > 1],
    }


def _value_matches_dtype(value: Any, dtype: str) -> bool:
    if value is None:
        return True
    if dtype == "boolean":
        return isinstance(value, bool)
    if dtype == "int64":
        return isinstance(value, int) and not isinstance(value, bool)
    if dtype == "float64":
        return (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
        )
    if dtype in {"string", "category"}:
        return isinstance(value, str)
    if dtype == "date":
        if not isinstance(value, str):
            return False
        try:
            return date.fromisoformat(value).isoformat() == value
        except ValueError:
            return False
    if dtype == "datetime":
        if not isinstance(value, str) or "T" not in value:
            return False
        try:
            datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return False
        return True
    if dtype == "object":
        return isinstance(value, (dict, list))
    return False


def _validate_generated_source(source: str, errors: list[str]) -> None:
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        errors.append(f"result.code_receipt.source: Python syntax error at line {exc.lineno}")
        return
    functions = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]
    if not functions:
        errors.append("result.code_receipt.source: at least one task function required")
    banned_calls = {
        "open",
        "eval",
        "exec",
        "compile",
        "__import__",
        "input",
        "getattr",
        "setattr",
        "delattr",
        "globals",
        "locals",
        "vars",
    }
    banned_attributes = {
        "connect",
        "DataSource",
        "ExcelFile",
        "ExcelWriter",
        "HDFStore",
        "dump",
        "fromfile",
        "genfromtxt",
        "load",
        "loadtxt",
        "memmap",
        "post",
        "popen",
        "request",
        "save",
        "savetxt",
        "savez",
        "savez_compressed",
        "system",
        "to_clipboard",
        "to_csv",
        "to_excel",
        "to_feather",
        "to_file",
        "to_hdf",
        "to_json",
        "to_orc",
        "to_parquet",
        "to_pickle",
        "to_sql",
        "to_stata",
        "to_xml",
        "tofile",
        "write_bytes",
        "write_text",
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules = [alias.name.split(".", 1)[0] for alias in node.names]
            for module in modules:
                if module not in ALLOWED_CODE_IMPORTS:
                    errors.append(
                        f"result.code_receipt.source: import {module} outside task runtime allowlist"
                    )
        elif isinstance(node, ast.ImportFrom):
            module = (node.module or "").split(".", 1)[0]
            if node.level or module not in ALLOWED_CODE_IMPORTS:
                errors.append(
                    f"result.code_receipt.source: import {module or 'relative'} outside task runtime allowlist"
                )
            for alias in node.names:
                if (
                    alias.name in banned_attributes
                    or alias.name.startswith("read_")
                ):
                    errors.append(
                        f"result.code_receipt.source: imported I/O helper {alias.name} forbidden"
                    )
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                if (
                    node.func.id in banned_calls
                    or node.func.id in banned_attributes
                    or node.func.id.startswith("read_")
                ):
                    errors.append(
                        f"result.code_receipt.source: call {node.func.id} forbidden"
                    )
            if isinstance(node.func, ast.Attribute):
                if (
                    node.func.attr in banned_attributes
                    or node.func.attr.startswith("read_")
                ):
                    errors.append(
                        f"result.code_receipt.source: external I/O call {node.func.attr} forbidden"
                    )
        elif isinstance(node, ast.Name) and node.id.startswith("__"):
            errors.append(
                f"result.code_receipt.source: name {node.id} forbidden"
            )
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("__"):
                errors.append(
                    "result.code_receipt.source: dunder attribute access forbidden"
                )
            elif node.attr in banned_attributes or node.attr.startswith("read_"):
                errors.append(
                    f"result.code_receipt.source: external I/O reference {node.attr} forbidden"
                )


def validate_task_result(
    result: dict[str, Any], plan: dict[str, Any], request: dict[str, Any]
) -> dict[str, Any]:
    compiled = validate_plan(plan, request)
    errors: list[str] = []
    allowed_result_keys = {
        "schema_version",
        "result_id",
        "plan_id",
        "task_id",
        "state",
        "plan_hash",
        "task_plan_hash",
        "capability_digest",
        "code_receipt",
        "input_receipts",
        "output",
        "diagnostics",
        "validation_results",
        "validation_receipt",
        "cache_receipt",
        "lineage",
    }
    _unexpected_keys(result, allowed_result_keys, "result", errors)
    _required(result, allowed_result_keys, "result", errors)
    if result.get("schema_version") != RESULT_VERSION:
        errors.append(f"result.schema_version: expected {RESULT_VERSION}")
    if not str(result.get("result_id", "")).strip():
        errors.append("result.result_id: empty")
    if result.get("state") != "VALIDATING":
        errors.append("result.state: a passing receipt must enter as VALIDATING")
    if result.get("plan_id") != plan.get("plan_id"):
        errors.append("result.plan_id: mismatch")
    if result.get("plan_hash") != compiled["plan_hash"]:
        errors.append("result.plan_hash: mismatch")
    task_id = result.get("task_id")
    task_map = {task["id"]: task for task in plan.get("tasks", [])}
    task = task_map.get(task_id)
    if task is None:
        errors.append("result.task_id: unknown")
        task = {}
    if result.get("task_plan_hash") != compiled["task_hashes"].get(task_id):
        errors.append("result.task_plan_hash: mismatch")
    if result.get("capability_digest") != compiled["capability_digest"]:
        errors.append("result.capability_digest: mismatch")

    code = result.get("code_receipt")
    code_hash: Any = None
    if not isinstance(code, dict):
        errors.append("result.code_receipt: expected object")
    else:
        _unexpected_keys(code, {"language", "source", "sha256"}, "result.code_receipt", errors)
        _required(code, ["language", "source", "sha256"], "result.code_receipt", errors)
        if code.get("language") != "python":
            errors.append("result.code_receipt.language: must be python")
        source = code.get("source")
        if not isinstance(source, str) or len(source.strip()) < 12:
            errors.append("result.code_receipt.source: executable source required")
        else:
            code_hash = hashlib.sha256(source.encode("utf-8")).hexdigest()
            if code.get("sha256") != code_hash:
                errors.append("result.code_receipt.sha256: source hash mismatch")
            _validate_generated_source(source, errors)

    inputs = result.get("input_receipts")
    expected_input_ids = [
        item.get("id") for item in task.get("inputs", []) if isinstance(item, dict)
    ]
    input_map: dict[str, dict[str, Any]] = {}
    if not isinstance(inputs, list):
        errors.append("result.input_receipts: expected list")
    else:
        for index, receipt in enumerate(inputs):
            path = f"result.input_receipts[{index}]"
            if not isinstance(receipt, dict):
                errors.append(f"{path}: expected object")
                continue
            _unexpected_keys(receipt, {"id", "kind", "sha256", "source_ref"}, path, errors)
            _required(receipt, ["id", "kind", "sha256", "source_ref"], path, errors)
            input_id = str(receipt.get("id", ""))
            if input_id in input_map:
                errors.append(f"{path}.id: duplicate {input_id}")
            input_map[input_id] = receipt
            planned_input = next(
                (
                    item
                    for item in task.get("inputs", [])
                    if isinstance(item, dict) and item.get("id") == input_id
                ),
                None,
            )
            if planned_input and receipt.get("kind") != planned_input.get("kind"):
                errors.append(f"{path}.kind: does not match planned input kind")
            if not re.fullmatch(r"[0-9a-f]{64}", str(receipt.get("sha256", ""))):
                errors.append(f"{path}.sha256: invalid")
            if not str(receipt.get("source_ref", "")).strip():
                errors.append(f"{path}.source_ref: empty")
            if planned_input and planned_input.get("kind") != "task":
                expected_external_hash = sha256_value(
                    {
                        "id": planned_input.get("id"),
                        "version": planned_input.get("version"),
                        "fields": planned_input.get("fields"),
                    }
                )
                if receipt.get("sha256") != expected_external_hash:
                    errors.append(f"{path}.sha256: external capability receipt mismatch")
                expected_source_ref = (
                    f"capability:{planned_input.get('id')}@{planned_input.get('version')}"
                )
                if receipt.get("source_ref") != expected_source_ref:
                    errors.append(f"{path}.source_ref: external capability reference mismatch")
            elif planned_input and not str(receipt.get("source_ref", "")).startswith(
                "result:"
            ):
                errors.append(f"{path}.source_ref: upstream result reference required")
        if set(input_map) != set(expected_input_ids) or len(inputs) != len(expected_input_ids):
            errors.append("result.input_receipts: must cover every declared input exactly once")

    output = result.get("output")
    expected_output = task.get("output_dataframe", {})
    rows: list[dict[str, Any]] = []
    output_hash: Any = None
    if not isinstance(output, dict):
        errors.append("result.output: expected object")
    else:
        _unexpected_keys(
            output,
            {"dataframe_name", "row_count", "columns", "rows", "data_sha256"},
            "result.output",
            errors,
        )
        _required(
            output,
            ["dataframe_name", "row_count", "columns", "rows", "data_sha256"],
            "result.output",
            errors,
        )
        if output.get("dataframe_name") != expected_output.get("name"):
            errors.append("result.output.dataframe_name: mismatch")
        if output.get("columns") != expected_output.get("columns"):
            errors.append("result.output.columns: exact typed schema mismatch")
        if not isinstance(output.get("rows"), list):
            errors.append("result.output.rows: expected list")
        else:
            rows = output["rows"]
            if output.get("row_count") != len(rows):
                errors.append("result.output.row_count: must equal materialized rows")
            output_hash = sha256_value(rows)
            if output.get("data_sha256") != output_hash:
                errors.append("result.output.data_sha256: row artifact hash mismatch")
            expected_columns = {
                column["name"]: column for column in expected_output.get("columns", [])
            }
            primary_keys: set[tuple[Any, ...]] = set()
            for row_index, row in enumerate(rows):
                rpath = f"result.output.rows[{row_index}]"
                if not isinstance(row, dict):
                    errors.append(f"{rpath}: expected object")
                    continue
                if set(row) != set(expected_columns):
                    errors.append(f"{rpath}: exact column set mismatch")
                    continue
                for name, column in expected_columns.items():
                    value = row[name]
                    if value is None and column["nullable"] is False:
                        errors.append(f"{rpath}.{name}: null in non-nullable column")
                    elif not _value_matches_dtype(value, column["dtype"]):
                        errors.append(f"{rpath}.{name}: dtype mismatch")
                key = tuple(row.get(name) for name in expected_output.get("primary_key", []))
                if key in primary_keys:
                    errors.append(f"{rpath}: duplicate primary key")
                primary_keys.add(key)

    validations = result.get("validation_results")
    validation_map: dict[str, dict[str, Any]] = {}
    if not isinstance(validations, list):
        errors.append("result.validation_results: expected list")
        validations = []
    else:
        for index, item in enumerate(validations):
            path = f"result.validation_results[{index}]"
            if not isinstance(item, dict):
                errors.append(f"{path}: expected object")
                continue
            _unexpected_keys(item, {"type", "status", "evidence"}, path, errors)
            _required(item, ["type", "status", "evidence"], path, errors)
            validator_type = str(item.get("type", ""))
            if validator_type in validation_map:
                errors.append(f"{path}.type: duplicate {validator_type}")
            validation_map[validator_type] = item
            if item.get("status") != "PASS":
                errors.append(f"{path}.status: must be PASS")
            if len(str(item.get("evidence", "")).strip()) < 8:
                errors.append(f"{path}.evidence: non-empty deterministic evidence required")
        missing = REQUIRED_VALIDATORS - set(validation_map)
        if missing or len(validations) != len(REQUIRED_VALIDATORS):
            errors.append(
                f"result.validation_results: exact validator set required; missing {','.join(sorted(missing))}"
            )
        missingness_rule = next(
            (
                item
                for item in task.get("validators", [])
                if item.get("type") == "missingness"
            ),
            {},
        )
        maximum = missingness_rule.get("max_rate")
        if isinstance(maximum, (int, float)) and rows:
            for column in expected_output.get("columns", []):
                rate = sum(row.get(column["name"]) is None for row in rows) / len(rows)
                if rate > maximum:
                    errors.append(
                        f"result.output.{column['name']}: missingness {rate:.6f} exceeds {maximum}"
                    )

    validation_receipt = result.get("validation_receipt")
    expected_validation_payload = {
        "task_id": task_id,
        "output_data_sha256": output_hash,
        "validation_results_sha256": sha256_value(validations),
    }
    if not isinstance(validation_receipt, dict):
        errors.append("result.validation_receipt: expected object")
    else:
        _unexpected_keys(
            validation_receipt,
            {
                "engine",
                "task_id",
                "output_data_sha256",
                "validation_results_sha256",
                "receipt_sha256",
            },
            "result.validation_receipt",
            errors,
        )
        if validation_receipt.get("engine") != "ordinary_runtime":
            errors.append("result.validation_receipt.engine: must be ordinary_runtime")
        for key, value in expected_validation_payload.items():
            if validation_receipt.get(key) != value:
                errors.append(f"result.validation_receipt.{key}: mismatch")
        if validation_receipt.get("receipt_sha256") != sha256_value(
            expected_validation_payload
        ):
            errors.append("result.validation_receipt.receipt_sha256: mismatch")

    diagnostics = result.get("diagnostics")
    if not isinstance(diagnostics, list) or not diagnostics:
        errors.append("result.diagnostics: non-empty list required")
    else:
        for index, diagnostic in enumerate(diagnostics):
            path = f"result.diagnostics[{index}]"
            if not isinstance(diagnostic, dict):
                errors.append(f"{path}: expected object")
                continue
            _unexpected_keys(
                diagnostic, {"check", "status", "evidence"}, path, errors
            )
            _required(diagnostic, ["check", "status", "evidence"], path, errors)
            if diagnostic.get("status") != "PASS":
                errors.append(f"{path}.status: must be PASS")
            if not str(diagnostic.get("evidence", "")).strip():
                errors.append(f"{path}.evidence: required")

    cache = result.get("cache_receipt")
    if not isinstance(cache, dict):
        errors.append("result.cache_receipt: expected object")
    else:
        expected_cache = {
            "task_plan_hash": compiled["task_hashes"].get(task_id),
            "capability_digest": compiled["capability_digest"],
            "code_hash": code_hash,
            "request_as_of": request["as_of"],
            "data_versions": {
                item["id"]: item["version"]
                for item in task.get("inputs", [])
                if isinstance(item, dict) and item.get("kind") != "task"
            },
            "dependency_hashes": {
                dependency: input_map.get(dependency, {}).get("sha256")
                for dependency in task.get("depends_on", [])
            },
            "output_data_sha256": output_hash,
        }
        if cache != expected_cache:
            errors.append("result.cache_receipt: exact cache binding mismatch")

    lineage = result.get("lineage")
    if not isinstance(lineage, dict):
        errors.append("result.lineage: expected object")
    else:
        _unexpected_keys(
            lineage,
            {
                "inputs",
                "output_data_sha256",
                "code_sha256",
                "derived_artifact",
                "authoritative_write",
            },
            "result.lineage",
            errors,
        )
        if lineage.get("inputs") != expected_input_ids:
            errors.append("result.lineage.inputs: must exactly match declared input order")
        if lineage.get("output_data_sha256") != output_hash:
            errors.append("result.lineage.output_data_sha256: mismatch")
        if lineage.get("code_sha256") != code_hash:
            errors.append("result.lineage.code_sha256: mismatch")
        if lineage.get("derived_artifact") is not True:
            errors.append("result.lineage.derived_artifact: must be true")
        if lineage.get("authoritative_write") is not False:
            errors.append("result.lineage.authoritative_write: must be false")
    _reject_trading_semantics(result, "result", errors)
    _reject_sensitive_semantics(result, "result", errors)
    if errors:
        raise ContractError(errors)
    return {
        "valid": True,
        "schema_version": RESULT_VERSION,
        "state": "RESEARCH_READY",
        "task_id": task_id,
        "plan_hash": compiled["plan_hash"],
        "result_hash": sha256_value(result),
        "output_data_sha256": output_hash,
        "code_sha256": code_hash,
        "validation_receipt_sha256": validation_receipt["receipt_sha256"],
    }


def analyze_cache_impact(
    old_plan: dict[str, Any],
    new_plan: dict[str, Any],
    old_request: dict[str, Any],
    new_request: dict[str, Any],
) -> dict[str, Any]:
    old_compiled = validate_plan(old_plan, old_request)
    new_compiled = validate_plan(new_plan, new_request)
    old_tasks = {task["id"]: task for task in old_plan["tasks"]}
    new_tasks = {task["id"]: task for task in new_plan["tasks"]}
    invalidated: set[str] = set()
    reasons: dict[str, list[str]] = {}
    for task_id in sorted(new_tasks):
        task_reasons: list[str] = []
        if task_id not in old_tasks:
            task_reasons.append("new_task")
        elif old_compiled["task_hashes"].get(task_id) != new_compiled["task_hashes"].get(task_id):
            task_reasons.append("task_plan_or_dependency_changed")
        if old_compiled["capability_digest"] != new_compiled["capability_digest"]:
            task_reasons.append("capability_scope_changed")
        if task_reasons:
            invalidated.add(task_id)
            reasons[task_id] = task_reasons
    children = {task_id: [] for task_id in new_tasks}
    for task_id, task in new_tasks.items():
        for dependency in task.get("depends_on", []):
            children.setdefault(dependency, []).append(task_id)
    frontier = list(invalidated)
    while frontier:
        current = frontier.pop()
        for child in children.get(current, []):
            if child not in invalidated:
                invalidated.add(child)
                reasons.setdefault(child, []).append("upstream_invalidated")
                frontier.append(child)
    removed = sorted(set(old_tasks) - set(new_tasks))
    plan_compatible = sorted(set(new_tasks) - invalidated)
    return {
        "valid": True,
        "old_plan_hash": old_compiled["plan_hash"],
        "new_plan_hash": new_compiled["plan_hash"],
        "invalidated_task_ids": sorted(invalidated),
        "plan_compatible_task_ids": plan_compatible,
        "reusable_task_ids": [],
        "reuse_status": "RECEIPT_MATCH_REQUIRED",
        "required_runtime_receipts": [
            "task_plan_hash",
            "request_as_of",
            "data_versions",
            "code_hash",
            "capability_digest",
            "dependency_hashes",
            "cached_output_hash",
        ],
        "removed_task_ids": removed,
        "reasons": reasons,
    }


def validate_research_package(
    package: dict[str, Any], plan: dict[str, Any], request: dict[str, Any]
) -> dict[str, Any]:
    compiled = validate_plan(plan, request)
    errors: list[str] = []
    _required(
        package,
        [
            "schema_version",
            "package_id",
            "state",
            "research_only",
            "plan_hash",
            "capability_digest",
            "conclusions",
            "dataframes",
            "charts",
            "diagnostics",
            "sources",
            "lineage",
            "execution_trace",
            "task_receipts",
            "task_results",
            "risk_notice",
            "decision_boundary",
        ],
        "package",
        errors,
    )
    if package.get("schema_version") != PACKAGE_VERSION:
        errors.append(f"package.schema_version: expected {PACKAGE_VERSION}")
    if not str(package.get("package_id", "")).strip():
        errors.append("package.package_id: empty")
    if package.get("state") != "RESEARCH_READY":
        errors.append("package.state: must be RESEARCH_READY")
    if package.get("research_only") is not True:
        errors.append("package.research_only: must be true")
    if package.get("plan_hash") != compiled.get("plan_hash"):
        errors.append("package.plan_hash: mismatch")
    if package.get("capability_digest") != compiled.get("capability_digest"):
        errors.append("package.capability_digest: mismatch")
    _unexpected_keys(
        package,
        {
            "schema_version",
            "package_id",
            "state",
            "research_only",
            "plan_hash",
            "capability_digest",
            "conclusions",
            "dataframes",
            "charts",
            "diagnostics",
            "sources",
            "lineage",
            "execution_trace",
            "task_receipts",
            "task_results",
            "risk_notice",
            "decision_boundary",
        },
        "package",
        errors,
    )
    for path, _ in _walk_keys(package):
        key = path.rsplit(".", 1)[-1].split("[", 1)[0].lower()
        if key in TRADING_KEYS:
            errors.append(f"{path}: trading field forbidden")
        if key in SENSITIVE_KEYS:
            errors.append(f"{path}: secret field forbidden")
        if any(marker in key for marker in ("authorization", "credential", "bearer", "cookie")):
            errors.append(f"{path}: credential-like field forbidden")
    _reject_trading_semantics(package, "package", errors)
    _reject_sensitive_semantics(package, "package", errors)
    boundary = package.get("decision_boundary")
    if not isinstance(boundary, dict):
        errors.append("package.decision_boundary: expected object")
    else:
        boundary_keys = {
            "trade_instruction_absent",
            "portfolio_decision_absent",
            "broker_interface_absent",
        }
        _unexpected_keys(
            boundary,
            boundary_keys,
            "package.decision_boundary",
            errors,
        )
        _required(boundary, boundary_keys, "package.decision_boundary", errors)
        for key in (
            "trade_instruction_absent",
            "portfolio_decision_absent",
            "broker_interface_absent",
        ):
            if boundary.get(key) is not True:
                errors.append(f"package.decision_boundary.{key}: must be true")
    results = package.get("task_results")
    expected_tasks = set(compiled.get("task_hashes", {}))
    validated_results: dict[str, dict[str, Any]] = {}
    result_objects: dict[str, dict[str, Any]] = {}
    result_ids: set[str] = set()
    if not isinstance(results, list) or not results:
        errors.append("package.task_results: non-empty list required")
    else:
        for index, result in enumerate(results):
            if not isinstance(result, dict):
                errors.append(f"package.task_results[{index}]: expected object")
                continue
            task_id = str(result.get("task_id", ""))
            result_id = str(result.get("result_id", ""))
            if result_id in result_ids:
                errors.append(
                    f"package.task_results[{index}].result_id: duplicate {result_id}"
                )
            result_ids.add(result_id)
            if task_id in validated_results:
                errors.append(f"package.task_results[{index}].task_id: duplicate {task_id}")
                continue
            try:
                validated_results[task_id] = validate_task_result(result, plan, request)
                result_objects[task_id] = result
            except ContractError as exc:
                errors.extend(
                    f"package.task_results[{index}]: {error}" for error in exc.errors
                )
        if set(validated_results) != expected_tasks or len(results) != len(expected_tasks):
            errors.append("package.task_results: exactly one validated result per task required")
        task_map = {task["id"]: task for task in plan.get("tasks", [])}
        for task_id, result in result_objects.items():
            receipt_map = {
                receipt.get("id"): receipt
                for receipt in result.get("input_receipts", [])
                if isinstance(receipt, dict)
            }
            for planned_input in task_map.get(task_id, {}).get("inputs", []):
                if planned_input.get("kind") != "task":
                    continue
                upstream_id = planned_input.get("id")
                upstream = validated_results.get(upstream_id)
                receipt = receipt_map.get(upstream_id)
                if upstream and receipt and receipt.get("sha256") != upstream.get(
                    "output_data_sha256"
                ):
                    errors.append(
                        f"package.task_results.{task_id}.input_receipts.{upstream_id}: "
                        "upstream output hash mismatch"
                    )
                upstream_result = result_objects.get(upstream_id)
                expected_source_ref = (
                    f"result:{upstream_result.get('result_id')}"
                    if upstream_result
                    else None
                )
                if receipt and expected_source_ref and receipt.get(
                    "source_ref"
                ) != expected_source_ref:
                    errors.append(
                        f"package.task_results.{task_id}.input_receipts.{upstream_id}: "
                        "upstream result reference mismatch"
                    )
    receipts = package.get("task_receipts")
    if not isinstance(receipts, list):
        errors.append("package.task_receipts: expected list")
    else:
        receipt_map: dict[str, dict[str, Any]] = {}
        for index, item in enumerate(receipts):
            if not isinstance(item, dict):
                errors.append(f"package.task_receipts[{index}]: expected object")
                continue
            _unexpected_keys(
                item,
                {
                    "task_id",
                    "task_plan_hash",
                    "validation_status",
                    "result_hash",
                },
                f"package.task_receipts[{index}]",
                errors,
            )
            _required(
                item,
                {
                    "task_id",
                    "task_plan_hash",
                    "validation_status",
                    "result_hash",
                },
                f"package.task_receipts[{index}]",
                errors,
            )
            task_id = str(item.get("task_id", ""))
            if task_id in receipt_map:
                errors.append(f"package.task_receipts[{index}].task_id: duplicate {task_id}")
            receipt_map[task_id] = item
        if set(receipt_map) != expected_tasks or len(receipts) != len(expected_tasks):
            errors.append("package.task_receipts: exactly one receipt per task required")
        for task_id, receipt in receipt_map.items():
            if receipt.get("validation_status") != "PASS":
                errors.append(f"package.task_receipts.{task_id}: validation not PASS")
            if receipt.get("task_plan_hash") != compiled["task_hashes"].get(task_id):
                errors.append(f"package.task_receipts.{task_id}: task hash mismatch")
            validated = validated_results.get(task_id)
            if validated and receipt.get("result_hash") != validated["result_hash"]:
                errors.append(f"package.task_receipts.{task_id}: result hash mismatch")

    collections = {
        "dataframes": package.get("dataframes"),
        "charts": package.get("charts"),
        "diagnostics": package.get("diagnostics"),
        "sources": package.get("sources"),
        "lineage": package.get("lineage"),
        "execution_trace": package.get("execution_trace"),
    }
    for name, value in collections.items():
        if not isinstance(value, list) or not value:
            errors.append(f"package.{name}: non-empty list required")

    dataframe_ids: set[str] = set()
    expected_dataframe_ids = {
        task["output_dataframe"]["name"] for task in plan.get("tasks", [])
    }
    for index, dataframe in enumerate(package.get("dataframes", [])):
        if not isinstance(dataframe, dict):
            errors.append(f"package.dataframes[{index}]: expected object")
            continue
        _unexpected_keys(
            dataframe,
            {"id", "task_id", "data_sha256", "lineage_ref"},
            f"package.dataframes[{index}]",
            errors,
        )
        _required(
            dataframe,
            {"id", "task_id", "data_sha256", "lineage_ref"},
            f"package.dataframes[{index}]",
            errors,
        )
        dataframe_id = str(dataframe.get("id", ""))
        if dataframe_id in dataframe_ids:
            errors.append(f"package.dataframes[{index}].id: duplicate {dataframe_id}")
        dataframe_ids.add(dataframe_id)
        task_id = dataframe.get("task_id")
        validated = validated_results.get(task_id)
        if dataframe_id not in expected_dataframe_ids:
            errors.append(f"package.dataframes[{index}].id: unknown output dataframe")
        expected_dataframe = next(
            (
                task["output_dataframe"]["name"]
                for task in plan.get("tasks", [])
                if task.get("id") == task_id
            ),
            None,
        )
        if dataframe_id != expected_dataframe:
            errors.append(
                f"package.dataframes[{index}]: dataframe does not match declared task output"
            )
        if validated and dataframe.get("data_sha256") != validated["output_data_sha256"]:
            errors.append(f"package.dataframes[{index}].data_sha256: mismatch")
        if not dataframe.get("lineage_ref"):
            errors.append(f"package.dataframes[{index}].lineage_ref: required")
    if dataframe_ids != expected_dataframe_ids:
        errors.append("package.dataframes: must expose every validated task output")

    chart_ids: set[str] = set()
    for index, chart in enumerate(package.get("charts", [])):
        if not isinstance(chart, dict):
            errors.append(f"package.charts[{index}]: expected object")
            continue
        _unexpected_keys(
            chart, {"id", "dataframe_id"}, f"package.charts[{index}]", errors
        )
        _required(
            chart, {"id", "dataframe_id"}, f"package.charts[{index}]", errors
        )
        chart_id = str(chart.get("id", ""))
        if chart_id in chart_ids:
            errors.append(f"package.charts[{index}].id: duplicate {chart_id}")
        chart_ids.add(chart_id)
        if chart.get("dataframe_id") not in dataframe_ids:
            errors.append(f"package.charts[{index}].dataframe_id: unresolved")

    expected_sources = {
        (item["id"], item["version"])
        for task in plan.get("tasks", [])
        for item in task.get("inputs", [])
        if item.get("kind") != "task"
    }
    source_ids: set[str] = set()
    actual_sources: set[tuple[str, str]] = set()
    for index, source in enumerate(package.get("sources", [])):
        if not isinstance(source, dict):
            errors.append(f"package.sources[{index}]: expected object")
            continue
        _unexpected_keys(
            source, {"id", "version"}, f"package.sources[{index}]", errors
        )
        _required(
            source, {"id", "version"}, f"package.sources[{index}]", errors
        )
        source_id = str(source.get("id", ""))
        if source_id in source_ids:
            errors.append(f"package.sources[{index}].id: duplicate {source_id}")
        source_ids.add(source_id)
        actual_sources.add((source_id, str(source.get("version", ""))))
    if actual_sources != expected_sources:
        errors.append("package.sources: must exactly cover used external inputs and versions")

    diagnostic_ids: set[str] = set()
    for index, diagnostic in enumerate(package.get("diagnostics", [])):
        if not isinstance(diagnostic, dict):
            errors.append(f"package.diagnostics[{index}]: expected object")
            continue
        _unexpected_keys(
            diagnostic,
            {"id", "status", "evidence"},
            f"package.diagnostics[{index}]",
            errors,
        )
        _required(
            diagnostic,
            {"id", "status", "evidence"},
            f"package.diagnostics[{index}]",
            errors,
        )
        diagnostic_id = str(diagnostic.get("id", ""))
        if diagnostic_id in diagnostic_ids:
            errors.append(
                f"package.diagnostics[{index}].id: duplicate {diagnostic_id}"
            )
        diagnostic_ids.add(diagnostic_id)
        if diagnostic.get("status") != "PASS":
            errors.append(f"package.diagnostics[{index}].status: must be PASS")
        if not str(diagnostic.get("evidence", "")).strip():
            errors.append(f"package.diagnostics[{index}].evidence: required")
    lineage_ids: set[str] = set()
    for index, lineage_item in enumerate(package.get("lineage", [])):
        if not isinstance(lineage_item, dict):
            errors.append(f"package.lineage[{index}]: expected object")
            continue
        _unexpected_keys(
            lineage_item,
            {"id", "authoritative_write"},
            f"package.lineage[{index}]",
            errors,
        )
        _required(
            lineage_item,
            {"id", "authoritative_write"},
            f"package.lineage[{index}]",
            errors,
        )
        lineage_id = str(lineage_item.get("id", ""))
        if lineage_id in lineage_ids:
            errors.append(f"package.lineage[{index}].id: duplicate {lineage_id}")
        lineage_ids.add(lineage_id)
        if lineage_item.get("authoritative_write") is not False:
            errors.append(f"package.lineage[{index}].authoritative_write: must be false")
    if lineage_ids != expected_tasks:
        errors.append("package.lineage: exactly one lineage item per task required")
    for index, dataframe in enumerate(package.get("dataframes", [])):
        if not isinstance(dataframe, dict):
            continue
        if dataframe.get("lineage_ref") not in {
            f"lineage:{lineage_id}" for lineage_id in lineage_ids
        }:
            errors.append(f"package.dataframes[{index}].lineage_ref: unresolved")

    trace_ids: list[str] = []
    for index, trace in enumerate(package.get("execution_trace", [])):
        if not isinstance(trace, dict):
            errors.append(f"package.execution_trace[{index}]: expected object")
            continue
        _unexpected_keys(
            trace,
            {"task_id", "status"},
            f"package.execution_trace[{index}]",
            errors,
        )
        _required(
            trace,
            {"task_id", "status"},
            f"package.execution_trace[{index}]",
            errors,
        )
        trace_ids.append(str(trace.get("task_id", "")))
        if trace.get("status") != "PASS":
            errors.append(f"package.execution_trace[{index}].status: must be PASS")
    if set(trace_ids) != expected_tasks or len(trace_ids) != len(expected_tasks):
        errors.append("package.execution_trace: exactly one PASS entry per task required")

    if not isinstance(package.get("conclusions"), list) or not package.get("conclusions"):
        errors.append("package.conclusions: non-empty list required")
    else:
        resolvable = {
            *(f"df:{value}" for value in dataframe_ids),
            *(f"chart:{value}" for value in chart_ids),
            *(f"source:{value}" for value in source_ids),
            *(f"diagnostic:{value}" for value in diagnostic_ids),
            *(f"lineage:{value}" for value in lineage_ids),
        }
        for index, conclusion in enumerate(package["conclusions"]):
            if not isinstance(conclusion, dict):
                errors.append(f"package.conclusions[{index}]: expected object")
                continue
            _unexpected_keys(
                conclusion,
                {"text", "evidence_refs"},
                f"package.conclusions[{index}]",
                errors,
            )
            _required(
                conclusion,
                {"text", "evidence_refs"},
                f"package.conclusions[{index}]",
                errors,
            )
            if not str(conclusion.get("text", "")).strip():
                errors.append(f"package.conclusions[{index}].text: required")
            if not conclusion.get("evidence_refs"):
                errors.append(f"package.conclusions[{index}]: evidence_refs required")
            elif not set(conclusion["evidence_refs"]).issubset(resolvable):
                errors.append(f"package.conclusions[{index}]: unresolved evidence reference")
    if len(str(package.get("risk_notice", "")).strip()) < 40:
        errors.append("package.risk_notice: material AI-risk caveat required")
    if errors:
        raise ContractError(errors)
    return {
        "valid": True,
        "schema_version": PACKAGE_VERSION,
        "state": "RESEARCH_READY",
        "package_id": package["package_id"],
    }


def validate_teach_case(case: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    _required(
        case,
        [
            "schema_version",
            "teach_case_id",
            "state",
            "failure_class",
            "benchmark",
            "reproduction",
            "fix_target",
            "regressions",
            "pr_proposal",
        ],
        "teach_case",
        errors,
    )
    _unexpected_keys(
        case,
        {
            "schema_version",
            "teach_case_id",
            "state",
            "failure_class",
            "benchmark",
            "reproduction",
            "fix_target",
            "regressions",
            "pr_proposal",
        },
        "teach_case",
        errors,
    )
    if case.get("schema_version") != TEACH_VERSION:
        errors.append(f"teach_case.schema_version: expected {TEACH_VERSION}")
    if not str(case.get("teach_case_id", "")).strip():
        errors.append("teach_case.teach_case_id: empty")
    if case.get("state") != "PR_REVIEW_REQUIRED":
        errors.append("teach_case.state: must stop at PR_REVIEW_REQUIRED")
    if case.get("failure_class") not in {
        "business_context",
        "behavior",
        "plan",
        "execution_harness",
    }:
        errors.append("teach_case.failure_class: unsupported")
    benchmark = case.get("benchmark")
    if not isinstance(benchmark, dict):
        errors.append("teach_case.benchmark: minimal failing input required")
        benchmark = {}
    else:
        _unexpected_keys(
            benchmark,
            {"minimal_failing_input", "expected_failure"},
            "teach_case.benchmark",
            errors,
        )
        _required(
            benchmark,
            {"minimal_failing_input", "expected_failure"},
            "teach_case.benchmark",
            errors,
        )
        if len(str(benchmark.get("minimal_failing_input", "")).strip()) < 12:
            errors.append("teach_case.benchmark.minimal_failing_input: too short")
        if len(str(benchmark.get("expected_failure", "")).strip()) < 8:
            errors.append("teach_case.benchmark.expected_failure: required")
    reproduction = case.get("reproduction")
    if not isinstance(reproduction, dict):
        errors.append("teach_case.reproduction.state: must be FAILURE_REPRODUCED")
        reproduction = {}
    else:
        _unexpected_keys(
            reproduction,
            {"state", "input_sha256", "observed_failure", "receipt_sha256"},
            "teach_case.reproduction",
            errors,
        )
        _required(
            reproduction,
            {"state", "input_sha256", "observed_failure", "receipt_sha256"},
            "teach_case.reproduction",
            errors,
        )
        if reproduction.get("state") != "FAILURE_REPRODUCED":
            errors.append("teach_case.reproduction.state: must be FAILURE_REPRODUCED")
        for field in ("input_sha256", "observed_failure", "receipt_sha256"):
            if not str(reproduction.get(field, "")).strip():
                errors.append(f"teach_case.reproduction.{field}: required")
        for field in ("input_sha256", "receipt_sha256"):
            if not re.fullmatch(r"[0-9a-f]{64}", str(reproduction.get(field, ""))):
                errors.append(f"teach_case.reproduction.{field}: invalid sha256")
        expected_reproduction = {
            "benchmark": benchmark,
            "input_sha256": reproduction.get("input_sha256"),
            "observed_failure": reproduction.get("observed_failure"),
        }
        if reproduction.get("receipt_sha256") != sha256_value(expected_reproduction):
            errors.append("teach_case.reproduction.receipt_sha256: mismatch")
    fix_target = case.get("fix_target")
    if not isinstance(fix_target, dict):
        errors.append("teach_case.fix_target: expected object")
    else:
        _unexpected_keys(
            fix_target,
            {"component", "change"},
            "teach_case.fix_target",
            errors,
        )
        _required(
            fix_target,
            {"component", "change"},
            "teach_case.fix_target",
            errors,
        )
        if not str(fix_target.get("component", "")).strip():
            errors.append("teach_case.fix_target.component: required")
        if len(str(fix_target.get("change", "")).strip()) < 12:
            errors.append("teach_case.fix_target.change: too short")
    regressions = case.get("regressions")
    if not isinstance(regressions, dict):
        errors.append("teach_case.regressions: expected object")
    else:
        _unexpected_keys(
            regressions,
            {"focused", "full"},
            "teach_case.regressions",
            errors,
        )
        _required(
            regressions,
            {"focused", "full"},
            "teach_case.regressions",
            errors,
        )
        for scope in ("focused", "full"):
            receipt = regressions.get(scope)
            if not isinstance(receipt, dict):
                errors.append(f"teach_case.regressions.{scope}: receipt required")
                continue
            _unexpected_keys(
                receipt,
                {"scope", "status", "tests", "receipt_sha256"},
                f"teach_case.regressions.{scope}",
                errors,
            )
            _required(
                receipt,
                {"scope", "status", "tests", "receipt_sha256"},
                f"teach_case.regressions.{scope}",
                errors,
            )
            if receipt.get("scope") != scope:
                errors.append(
                    f"teach_case.regressions.{scope}.scope: must be {scope}"
                )
            if receipt.get("status") != "PASS":
                errors.append(f"teach_case.regressions.{scope}.status: must PASS")
            tests = receipt.get("tests")
            if not isinstance(tests, list) or not tests:
                errors.append(f"teach_case.regressions.{scope}.tests: non-empty list required")
            expected_receipt = {
                "scope": scope,
                "status": receipt.get("status"),
                "tests": tests,
            }
            if receipt.get("receipt_sha256") != sha256_value(expected_receipt):
                errors.append(f"teach_case.regressions.{scope}.receipt_sha256: mismatch")
    proposal = case.get("pr_proposal")
    if not isinstance(proposal, dict):
        errors.append("teach_case.pr_proposal: expected object")
    else:
        _unexpected_keys(
            proposal,
            {
                "state",
                "auto_merge",
                "merged",
                "human_review_required",
                "reference",
                "summary",
            },
            "teach_case.pr_proposal",
            errors,
        )
        _required(
            proposal,
            {
                "state",
                "auto_merge",
                "merged",
                "human_review_required",
                "reference",
                "summary",
            },
            "teach_case.pr_proposal",
            errors,
        )
        if proposal.get("state") != "PR_REVIEW_REQUIRED":
            errors.append("teach_case.pr_proposal.state: review required")
        if proposal.get("auto_merge") is not False:
            errors.append("teach_case.pr_proposal.auto_merge: must be false")
        if proposal.get("merged") is not False:
            errors.append("teach_case.pr_proposal.merged: must be false")
        if proposal.get("human_review_required") is not True:
            errors.append("teach_case.pr_proposal.human_review_required: must be true")
        if not str(proposal.get("reference", "")).strip():
            errors.append("teach_case.pr_proposal.reference: required")
        proposal_summary = str(proposal.get("summary", "")).strip()
        if len(proposal_summary) < 20:
            errors.append("teach_case.pr_proposal.summary: too short")
        if re.search(
            r"^\s*(?:automatically\s+merge|auto[- ]?merge)\b"
            r"|\b(?:will|should)\s+auto[- ]?merge\b"
            r"|^\s*(?:land|ship|merge)\b.{0,100}\bautomatically\b"
            r"|^\s*automatically\s+(?:land|ship)\b"
            r"|^\s*(?:land|ship|merge)\b.{0,120}"
            r"\b(?:after|when|once)\b.{0,80}\b(?:passes|succeeds)\b",
            proposal_summary,
            re.IGNORECASE,
        ):
            errors.append(
                "teach_case.pr_proposal.summary: automatic merge promise forbidden"
            )
    _reject_trading_semantics(case, "teach_case", errors)
    _reject_sensitive_semantics(case, "teach_case", errors)
    if errors:
        raise ContractError(errors)
    return {
        "valid": True,
        "schema_version": TEACH_VERSION,
        "state": "PR_REVIEW_REQUIRED",
        "teach_case_id": case["teach_case_id"],
    }


def cli_result(callable_obj: Any) -> int:
    try:
        value = callable_obj()
    except ContractError as exc:
        print(json.dumps({"valid": False, "errors": exc.errors}, ensure_ascii=False, indent=2))
        return 2
    print(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True))
    return 0
