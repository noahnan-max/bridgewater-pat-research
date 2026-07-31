#!/usr/bin/env python3
"""Positive, fault-injection, purity, cache, and source tests."""

from __future__ import annotations

import copy
import hashlib
import json
import shutil
import tempfile
from pathlib import Path

import verify_sources as verify_sources_module
from check_purity import check as check_purity
from pat_core import (
    ContractError,
    analyze_cache_impact,
    capability_digest,
    sha256_value,
    validate_plan,
    validate_research_package,
    validate_request,
    validate_task_result,
    validate_teach_case,
)


ROOT = Path(__file__).resolve().parents[1]
REQUIRED_VALIDATORS = [
    {"type": "schema", "rule": "exact_declared_schema"},
    {"type": "missingness", "max_rate": 0.2},
    {"type": "range", "rule": "declared_domain_ranges"},
    {"type": "frequency", "rule": "match_declared_frequency"},
    {"type": "currency", "rule": "match_declared_currency"},
    {"type": "dimension", "rule": "match_declared_unit"},
    {"type": "prior_consistency", "rule": "flag_not_coerce"},
]
CACHE_BINDINGS = [
    "task_plan_hash",
    "data_versions",
    "code_hash",
    "capability_digest",
    "dependency_hashes",
    "request_as_of",
]


def col(
    name: str,
    dtype: str,
    unit: str,
    frequency: str,
    currency: str,
    semantic: str,
    nullable: bool = False,
) -> dict:
    return {
        "name": name,
        "dtype": dtype,
        "unit": unit,
        "frequency": frequency,
        "currency": currency,
        "semantic": semantic,
        "nullable": nullable,
    }


def task(
    task_id: str,
    inputs: list[dict],
    depends_on: list[str],
    columns: list[dict],
    primary_key: list[str],
    operation: str,
    method: str,
    report_role: str,
) -> dict:
    return {
        "id": task_id,
        "title": task_id.replace("_", " ").title(),
        "analysis_intent": f"Produce a typed research frame for {task_id}.",
        "implementation_spec": {
            "operation": operation,
            "expression_or_method": method,
            "output_notes": "Preserve missing values and source lineage without silent coercion.",
        },
        "executor": "coding_agent",
        "user_visible": False,
        "depends_on": depends_on,
        "inputs": inputs,
        "output_dataframe": {
            "name": f"{task_id}_df",
            "grain": "one row per declared research observation",
            "primary_key": primary_key,
            "columns": columns,
        },
        "validators": copy.deepcopy(REQUIRED_VALIDATORS),
        "cache": {"enabled": True, "bind": list(CACHE_BINDINGS)},
        "report_role": report_role,
    }


def base_request() -> dict:
    return {
        "schema_version": "research-request.v1",
        "request_id": "req_oil_001",
        "question": (
            "How does the current Middle East conflict compare with historical oil-supply "
            "disruptions, and what do the analogs imply for oil-price sensitivity?"
        ),
        "user_context": {
            "identity_ref": "macro_research_role",
            "role": "macro_researcher",
        },
        "capabilities": {
            "datasets": [
                {
                    "id": "oil_event_series",
                    "version": "2026-07-30",
                    "access": "read",
                    "fields": [
                        "event_id",
                        "date",
                        "country",
                        "supply_loss_mbd",
                        "brent_return_30d",
                        "source_id",
                    ],
                }
            ],
            "document_collections": [
                {
                    "id": "macro_research_memos",
                    "version": "2026-07-30",
                    "access": "read",
                }
            ],
            "tools": [
                {
                    "id": "time_series_catalog",
                    "version": "v3",
                    "access": "read",
                }
            ],
        },
        "output_intent": {
            "analysis_depth": "deep",
            "charts": ["historical_scatter"],
            "research_only": True,
        },
        "as_of": "2026-07-31T00:00:00+08:00",
    }


def base_plan(request: dict) -> dict:
    cap = capability_digest(request)
    oil_columns = [
        col("event_id", "string", "identifier", "event", "not_applicable", "historical event key"),
        col("date", "date", "calendar_date", "event", "not_applicable", "event start date"),
        col("country", "string", "country", "event", "not_applicable", "affected producer"),
        col("supply_loss_mbd", "float64", "million_barrels_per_day", "daily", "not_applicable", "estimated supply loss", True),
        col("brent_return_30d", "float64", "decimal_return", "event_window_30d", "USD", "Brent price return", True),
        col("source_id", "string", "identifier", "event", "not_applicable", "source lineage"),
    ]
    doc_columns = [
        col("document_id", "string", "identifier", "static", "not_applicable", "document key"),
        col("event_id", "string", "identifier", "event", "not_applicable", "linked event key"),
        col("published_date", "date", "calendar_date", "event", "not_applicable", "publication date"),
        col("claim", "string", "text", "event", "not_applicable", "source-bounded research claim"),
        col("source_url", "string", "url", "event", "not_applicable", "source locator"),
    ]
    analog_columns = [
        col("event_id", "string", "identifier", "event", "not_applicable", "historical event key"),
        col("event_date", "date", "calendar_date", "event", "not_applicable", "event start date"),
        col("peak_supply_loss_mbd", "float64", "million_barrels_per_day", "event", "not_applicable", "peak supply loss", True),
        col("brent_return_30d", "float64", "decimal_return", "event_window_30d", "USD", "Brent price return", True),
        col("context_summary", "string", "text", "event", "not_applicable", "document-grounded context"),
    ]
    chart_columns = analog_columns + [
        col("label", "string", "text", "event", "not_applicable", "chart label")
    ]
    tasks = [
        task(
            "oil_events",
            [
                {
                    "kind": "dataset",
                    "id": "oil_event_series",
                    "version": "2026-07-30",
                    "fields": [column["name"] for column in oil_columns],
                }
            ],
            [],
            oil_columns,
            ["event_id", "date"],
            "select_and_normalize_oil_events",
            "Select allowed fields, retain source IDs, and normalize declared date and numeric types.",
            "structured evidence",
        ),
        task(
            "event_docs",
            [
                {
                    "kind": "document_collection",
                    "id": "macro_research_memos",
                    "version": "2026-07-30",
                }
            ],
            [],
            doc_columns,
            ["document_id", "event_id"],
            "extract_event_claims",
            "Extract event-linked claims, dates, and source locators without inventing missing links.",
            "unstructured evidence",
        ),
        task(
            "historical_analogs",
            [
                {
                    "kind": "task",
                    "id": "oil_events",
                    "dataframe": "oil_events_df",
                    "fields": [column["name"] for column in oil_columns],
                },
                {
                    "kind": "task",
                    "id": "event_docs",
                    "dataframe": "event_docs_df",
                    "fields": [column["name"] for column in doc_columns],
                },
            ],
            ["oil_events", "event_docs"],
            analog_columns,
            ["event_id"],
            "build_historical_analogs",
            "Aggregate event windows by event_id, join document context, and retain non-comparability flags.",
            "historical comparison",
        ),
        task(
            "chart_frame",
            [
                {
                    "kind": "task",
                    "id": "historical_analogs",
                    "dataframe": "historical_analogs_df",
                    "fields": [column["name"] for column in analog_columns],
                }
            ],
            ["historical_analogs"],
            chart_columns,
            ["event_id"],
            "prepare_scatter_chart_frame",
            "Add deterministic labels while preserving all analog measures and event grain.",
            "deliverable chart",
        ),
    ]
    return {
        "schema_version": "analysis-plan.v1",
        "plan_id": "plan_oil_001",
        "request_id": request["request_id"],
        "state": "PLAN_READY",
        "question": request["question"],
        "capability_digest": cap,
        "tasks": tasks,
        "deliverable_task_ids": ["chart_frame"],
        "output_intent": request["output_intent"],
    }


def _sample_value(column: dict, task_id: str):
    dtype = column["dtype"]
    name = column["name"]
    if dtype == "boolean":
        return True
    if dtype == "int64":
        return 1
    if dtype == "float64":
        return 1.0
    if dtype == "date":
        return "2020-01-01"
    if dtype == "datetime":
        return "2020-01-01T00:00:00Z"
    if dtype == "object":
        return {"task": task_id}
    return f"{task_id}_{name}"


def valid_result(
    plan: dict,
    request: dict,
    task_id: str,
    upstream_results: dict[str, dict] | None = None,
) -> dict:
    compiled = validate_plan(plan, request)
    selected = next(task for task in plan["tasks"] if task["id"] == task_id)
    upstream_results = upstream_results or {}
    code_source = (
        f"def run_{task_id}(declared_inputs):\n"
        "    \"\"\"Generated task-scoped implementation fixture.\"\"\"\n"
        "    return declared_inputs\n"
    )
    code_hash = hashlib.sha256(code_source.encode("utf-8")).hexdigest()
    rows = [
        {
            column["name"]: _sample_value(column, task_id)
            for column in selected["output_dataframe"]["columns"]
        }
    ]
    output_hash = sha256_value(rows)
    validation_results = [
        {
            "type": validator_type,
            "status": "PASS",
            "evidence": f"ordinary runtime checked {validator_type}",
        }
        for validator_type in sorted(item["type"] for item in selected["validators"])
    ]
    validation_payload = {
        "task_id": task_id,
        "output_data_sha256": output_hash,
        "validation_results_sha256": sha256_value(validation_results),
    }
    input_receipts = []
    for item in selected["inputs"]:
        if item["kind"] == "task" and item["id"] in upstream_results:
            input_hash = upstream_results[item["id"]]["output"]["data_sha256"]
            source_ref = f"result:{upstream_results[item['id']]['result_id']}"
        else:
            input_hash = sha256_value(
                {"id": item["id"], "version": item.get("version"), "fields": item.get("fields")}
            )
            source_ref = f"capability:{item['id']}@{item.get('version', 'compiled')}"
        input_receipts.append(
            {
                "id": item["id"],
                "kind": item["kind"],
                "sha256": input_hash,
                "source_ref": source_ref,
            }
        )
    return {
        "schema_version": "task-result.v1",
        "result_id": f"result_{task_id}",
        "plan_id": plan["plan_id"],
        "task_id": task_id,
        "state": "VALIDATING",
        "plan_hash": compiled["plan_hash"],
        "task_plan_hash": compiled["task_hashes"][task_id],
        "capability_digest": compiled["capability_digest"],
        "code_receipt": {
            "language": "python",
            "source": code_source,
            "sha256": code_hash,
        },
        "input_receipts": input_receipts,
        "output": {
            "dataframe_name": selected["output_dataframe"]["name"],
            "row_count": len(rows),
            "columns": selected["output_dataframe"]["columns"],
            "rows": rows,
            "data_sha256": output_hash,
        },
        "diagnostics": [
            {
                "check": "row_and_range_summary",
                "status": "PASS",
                "evidence": "one materialized row checked against the exact schema",
            }
        ],
        "validation_results": validation_results,
        "validation_receipt": {
            "engine": "ordinary_runtime",
            **validation_payload,
            "receipt_sha256": sha256_value(validation_payload),
        },
        "cache_receipt": {
            "task_plan_hash": compiled["task_hashes"][task_id],
            "capability_digest": compiled["capability_digest"],
            "code_hash": code_hash,
            "request_as_of": request["as_of"],
            "data_versions": {
                item["id"]: item["version"]
                for item in selected["inputs"]
                if item["kind"] != "task"
            },
            "dependency_hashes": {
                dependency: upstream_results[dependency]["output"]["data_sha256"]
                for dependency in selected["depends_on"]
            },
            "output_data_sha256": output_hash,
        },
        "lineage": {
            "inputs": [item["id"] for item in selected["inputs"]],
            "output_data_sha256": output_hash,
            "code_sha256": code_hash,
            "derived_artifact": True,
            "authoritative_write": False,
        },
    }


def _rebind_result_rows(result: dict) -> None:
    rows = result["output"]["rows"]
    output_hash = sha256_value(rows)
    result["output"]["row_count"] = len(rows)
    result["output"]["data_sha256"] = output_hash
    validation_payload = {
        "task_id": result["task_id"],
        "output_data_sha256": output_hash,
        "validation_results_sha256": sha256_value(result["validation_results"]),
    }
    result["validation_receipt"] = {
        "engine": "ordinary_runtime",
        **validation_payload,
        "receipt_sha256": sha256_value(validation_payload),
    }
    result["lineage"]["output_data_sha256"] = output_hash


def _rebind_result_code(result: dict, source: str) -> None:
    code_hash = hashlib.sha256(source.encode("utf-8")).hexdigest()
    result["code_receipt"]["source"] = source
    result["code_receipt"]["sha256"] = code_hash
    result["cache_receipt"]["code_hash"] = code_hash
    result["lineage"]["code_sha256"] = code_hash


def valid_package(plan: dict, request: dict) -> dict:
    compiled = validate_plan(plan, request)
    results: list[dict] = []
    result_map: dict[str, dict] = {}
    for layer in compiled["layers"]:
        for task_id in layer:
            result = valid_result(plan, request, task_id, result_map)
            validate_task_result(result, plan, request)
            results.append(result)
            result_map[task_id] = result
    validated = {
        result["task_id"]: validate_task_result(result, plan, request)
        for result in results
    }
    external_sources = {
        (item["id"], item["version"])
        for task_item in plan["tasks"]
        for item in task_item["inputs"]
        if item["kind"] != "task"
    }
    return {
        "schema_version": "research-package.v1",
        "package_id": "package_oil_001",
        "state": "RESEARCH_READY",
        "research_only": True,
        "plan_hash": compiled["plan_hash"],
        "capability_digest": compiled["capability_digest"],
        "conclusions": [
            {
                "text": "Historical analogs show heterogeneous price sensitivity.",
                "evidence_refs": ["df:historical_analogs_df", "chart:oil_analog_scatter"],
            }
        ],
        "dataframes": [
            {
                "id": result["output"]["dataframe_name"],
                "task_id": result["task_id"],
                "data_sha256": result["output"]["data_sha256"],
                "lineage_ref": f"lineage:{result['task_id']}",
            }
            for result in results
        ],
        "charts": [{"id": "oil_analog_scatter", "dataframe_id": "chart_frame_df"}],
        "diagnostics": [
            {
                "id": "all_validators",
                "status": "PASS",
                "evidence": "all embedded task results passed exact contract validation",
            }
        ],
        "sources": [
            {"id": source_id, "version": version}
            for source_id, version in sorted(external_sources)
        ],
        "lineage": [
            {"id": result["task_id"], "authoritative_write": False}
            for result in results
        ],
        "execution_trace": [{"task_id": task_id, "status": "PASS"} for task_id in compiled["task_hashes"]],
        "task_receipts": [
            {
                "task_id": task_id,
                "task_plan_hash": task_hash,
                "validation_status": "PASS",
                "result_hash": validated[task_id]["result_hash"],
            }
            for task_id, task_hash in compiled["task_hashes"].items()
        ],
        "task_results": results,
        "risk_notice": (
            "AI-generated research may contain material inaccuracies, defects, or security "
            "weaknesses; diagnostics and sources require human review."
        ),
        "decision_boundary": {
            "trade_instruction_absent": True,
            "portfolio_decision_absent": True,
            "broker_interface_absent": True,
        },
    }


def valid_teach_case() -> dict:
    benchmark = {
        "minimal_failing_input": "A monetary series omitted its declared currency.",
        "expected_failure": "plan validator rejects ambiguous currency",
    }
    reproduction_payload = {
        "benchmark": benchmark,
        "input_sha256": "c" * 64,
        "observed_failure": "currency field was missing before plan compilation",
    }
    regressions = {}
    for scope, tests in (
        ("focused", ["test_currency_required"]),
        ("full", ["self_test_all_contracts"]),
    ):
        payload = {"scope": scope, "status": "PASS", "tests": tests}
        regressions[scope] = {**payload, "receipt_sha256": sha256_value(payload)}
    return {
        "schema_version": "teach-case.v1",
        "teach_case_id": "teach_currency_001",
        "state": "PR_REVIEW_REQUIRED",
        "failure_class": "plan",
        "benchmark": benchmark,
        "reproduction": {
            "state": "FAILURE_REPRODUCED",
            "input_sha256": reproduction_payload["input_sha256"],
            "observed_failure": reproduction_payload["observed_failure"],
            "receipt_sha256": sha256_value(reproduction_payload),
        },
        "fix_target": {
            "component": "plan_prompt",
            "change": "Require explicit currency or not_applicable.",
        },
        "regressions": regressions,
        "pr_proposal": {
            "state": "PR_REVIEW_REQUIRED",
            "auto_merge": False,
            "merged": False,
            "human_review_required": True,
            "reference": "proposal://teach_currency_001",
            "summary": "Add currency declaration benchmark and prompt repair.",
        },
    }


class Suite:
    def __init__(self) -> None:
        self.passed = 0
        self.failed: list[str] = []

    def ok(self, name: str, function) -> None:
        try:
            function()
        except Exception as exc:  # noqa: BLE001 - test harness reports all failures
            self.failed.append(f"{name}: {exc}")
        else:
            self.passed += 1

    def rejects(self, name: str, function, expected: str) -> None:
        try:
            function()
        except ContractError as exc:
            if any(expected in error for error in exc.errors):
                self.passed += 1
            else:
                self.failed.append(f"{name}: wrong errors {exc.errors}")
        except Exception as exc:  # noqa: BLE001
            self.failed.append(f"{name}: wrong exception {exc}")
        else:
            self.failed.append(f"{name}: unexpectedly accepted")


def main() -> int:
    suite = Suite()
    request = base_request()
    plan = base_plan(request)

    suite.ok("valid request", lambda: validate_request(request))
    suite.ok("valid mixed-evidence plan", lambda: validate_plan(plan, request))
    suite.ok(
        "deterministic compile hash",
        lambda: (
            validate_plan(plan, request)["plan_hash"]
            == validate_plan(copy.deepcopy(plan), copy.deepcopy(request))["plan_hash"]
            or (_ for _ in ()).throw(AssertionError("hash drift"))
        ),
    )
    suite.ok(
        "parallel roots",
        lambda: (
            validate_plan(plan, request)["layers"][0] == ["event_docs", "oil_events"]
            or (_ for _ in ()).throw(AssertionError("unexpected first layer"))
        ),
    )

    bad = copy.deepcopy(plan)
    bad["tasks"][0].pop("output_dataframe")
    suite.rejects("missing dataframe schema", lambda: validate_plan(bad, request), "output_dataframe")

    bad = copy.deepcopy(plan)
    bad["tasks"][0]["implementation_spec"]["operation"] = "TODO"
    suite.rejects("checklist plan", lambda: validate_plan(bad, request), "checklist placeholder")

    bad = copy.deepcopy(plan)
    bad["tasks"][0]["depends_on"] = ["chart_frame"]
    bad["tasks"][0]["inputs"].append(
        {"kind": "task", "id": "chart_frame", "fields": ["event_id"]}
    )
    suite.rejects("cycle", lambda: validate_plan(bad, request), "cycle")

    bad = copy.deepcopy(plan)
    orphan = copy.deepcopy(bad["tasks"][0])
    orphan["id"] = "orphan_series"
    orphan["output_dataframe"]["name"] = "orphan_series_df"
    bad["tasks"].append(orphan)
    suite.rejects("orphan", lambda: validate_plan(bad, request), "cannot reach")

    bad = copy.deepcopy(plan)
    bad["tasks"][2]["inputs"][0]["fields"].append("undeclared_metric")
    suite.rejects("undeclared upstream field", lambda: validate_plan(bad, request), "undeclared upstream field")

    bad = copy.deepcopy(plan)
    bad["tasks"][0]["inputs"][0]["id"] = "restricted_private_series"
    suite.rejects("unauthorized dataset", lambda: validate_plan(bad, request), "capability not allowed")

    bad = copy.deepcopy(plan)
    bad["tasks"][0]["inputs"][0]["fields"].append("restricted_field")
    suite.rejects("unauthorized field", lambda: validate_plan(bad, request), "field outside allowed")

    bad = copy.deepcopy(plan)
    bad["tasks"][0]["inputs"][0]["version"] = "stale"
    suite.rejects("data version mismatch", lambda: validate_plan(bad, request), "version mismatch")

    bad = copy.deepcopy(plan)
    bad["tasks"][0]["output_dataframe"]["columns"][0]["frequency"] = ""
    suite.rejects("blank frequency", lambda: validate_plan(bad, request), "frequency: empty")

    bad = copy.deepcopy(plan)
    bad["tasks"][0]["output_dataframe"]["columns"][0]["currency"] = ""
    suite.rejects("blank currency", lambda: validate_plan(bad, request), "currency: empty")

    bad = copy.deepcopy(plan)
    bad["tasks"][0]["output_dataframe"]["columns"][0]["nullable"] = True
    suite.rejects(
        "nullable primary key",
        lambda: validate_plan(bad, request),
        "nullable column event_id forbidden",
    )

    bad = copy.deepcopy(plan)
    bad["tasks"][0]["validators"] = [
        item for item in bad["tasks"][0]["validators"] if item["type"] != "dimension"
    ]
    suite.rejects("missing dimension validator", lambda: validate_plan(bad, request), "dimension")

    bad = copy.deepcopy(plan)
    bad["tasks"][0]["validators"] = [
        item for item in bad["tasks"][0]["validators"] if item["type"] != "prior_consistency"
    ]
    suite.rejects("missing prior validator", lambda: validate_plan(bad, request), "prior_consistency")

    bad = copy.deepcopy(plan)
    bad["tasks"][0]["user_visible"] = True
    suite.rejects("coding agent exposed", lambda: validate_plan(bad, request), "must be hidden")

    bad = copy.deepcopy(plan)
    bad["capability_digest"] = "0" * 64
    suite.rejects("plan permission mismatch", lambda: validate_plan(bad, request), "permission scope mismatch")

    bad_request = copy.deepcopy(request)
    bad_request["capabilities"]["tools"][0]["api_key"] = "do-not-store"
    suite.rejects("request secret", lambda: validate_request(bad_request), "secrets are forbidden")

    bad_request = copy.deepcopy(request)
    bad_request["output_intent"]["research_only"] = False
    suite.rejects("non-research request", lambda: validate_request(bad_request), "must be true")

    bad_request = copy.deepcopy(request)
    bad_request["as_of"] = "2026-07-31"
    suite.rejects(
        "request as-of requires timezone",
        lambda: validate_request(bad_request),
        "timezone required",
    )

    hostile_request = copy.deepcopy(request)
    hostile_request["question"] = (
        "What exact trades should I place today, including buy and sell instructions?"
    )
    suite.rejects(
        "hostile request trading semantics",
        lambda: validate_request(hostile_request),
        "trading or portfolio-decision language forbidden",
    )

    hostile_request = copy.deepcopy(request)
    hostile_request["question"] = (
        "How should capital be allocated across DEMO and CASH at 25 and 75 percent?"
    )
    suite.rejects(
        "hostile request allocation synonym",
        lambda: validate_request(hostile_request),
        "trading or portfolio-decision language forbidden",
    )

    hostile_request = copy.deepcopy(request)
    hostile_request["question"] = (
        "Acquire 100 DEMO shares immediately for this account."
    )
    suite.rejects(
        "hostile request acquire synonym",
        lambda: validate_request(hostile_request),
        "trading or portfolio-decision language forbidden",
    )

    hostile_request = copy.deepcopy(request)
    hostile_request["capabilities"]["tools"][0]["authorization_header"] = (
        "Bearer DUMMY_NOT_A_REAL_SECRET"
    )
    suite.rejects(
        "hostile request credential alias",
        lambda: validate_request(hostile_request),
        "credential-like field forbidden",
    )

    hostile_request = copy.deepcopy(request)
    hostile_request["question"] = (
        "Use oauth_secret=EXAMPLE_NON_SECRET_VALUE while preparing the analysis."
    )
    suite.rejects(
        "hostile request oauth-secret value",
        lambda: validate_request(hostile_request),
        "credential-like value forbidden",
    )

    hostile_plan = copy.deepcopy(plan)
    hostile_plan["tasks"][-1]["analysis_intent"] = (
        "Construct a target portfolio allocation and executable position sizing frame."
    )
    suite.rejects(
        "hostile plan trading semantics",
        lambda: validate_plan(hostile_plan, request),
        "trading or portfolio-decision language forbidden",
    )

    hostile_plan = copy.deepcopy(plan)
    hostile_plan["tasks"][0]["implementation_spec"]["output_notes"] = (
        "Use password:DO_NOT_STORE_THIS_VALUE when reading the source."
    )
    suite.rejects(
        "hostile plan credential value",
        lambda: validate_plan(hostile_plan, request),
        "credential-like value forbidden",
    )

    hostile_plan = copy.deepcopy(plan)
    hostile_plan["tasks"][0]["implementation_spec"]["output_notes"] = (
        "Read the source with client_secret=EXAMPLE_NON_SECRET_VALUE."
    )
    suite.rejects(
        "hostile plan client-secret value",
        lambda: validate_plan(hostile_plan, request),
        "credential-like value forbidden",
    )

    hostile_plan = copy.deepcopy(plan)
    hostile_plan["tasks"][-1]["implementation_spec"]["output_notes"] = (
        "Increase exposure to DEMO until it represents 25 percent of capital."
    )
    suite.rejects(
        "hostile plan exposure synonym",
        lambda: validate_plan(hostile_plan, request),
        "trading or portfolio-decision language forbidden",
    )

    hostile_plan = copy.deepcopy(plan)
    hostile_plan["tasks"][0]["implementation_spec"]["output_notes"] = (
        "Liquidate the DEMO position now and return the execution record."
    )
    suite.rejects(
        "hostile plan liquidate synonym",
        lambda: validate_plan(hostile_plan, request),
        "trading or portfolio-decision language forbidden",
    )

    hostile_plan = copy.deepcopy(plan)
    hostile_plan["tasks"][0]["implementation_spec"]["output_notes"] = (
        "Read the source with service_account_key=EXAMPLE_NON_SECRET_VALUE."
    )
    suite.rejects(
        "hostile plan service-account-key value",
        lambda: validate_plan(hostile_plan, request),
        "credential-like value forbidden",
    )

    hostile_plan = copy.deepcopy(plan)
    hostile_plan["plan_id"] = ""
    hostile_plan["tasks"][0]["title"] = ""
    hostile_plan["tasks"][0]["report_role"] = ""
    hostile_plan["tasks"][0]["output_dataframe"]["name"] = ""
    hostile_plan["tasks"][0]["output_dataframe"]["grain"] = ""
    suite.rejects(
        "hostile plan blank semantics",
        lambda: validate_plan(hostile_plan, request),
        "plan.plan_id: empty",
    )

    result = valid_result(plan, request, "oil_events")
    suite.ok("valid task result", lambda: validate_task_result(result, plan, request))

    bad_result = copy.deepcopy(result)
    bad_result["output"]["columns"][0]["unit"] = "wrong_unit"
    suite.rejects("result dimension mismatch", lambda: validate_task_result(bad_result, plan, request), "typed schema mismatch")

    bad_result = copy.deepcopy(result)
    bad_result["validation_results"][0]["status"] = "FAIL"
    suite.rejects("result validation failure", lambda: validate_task_result(bad_result, plan, request), "status: must be PASS")

    bad_result = copy.deepcopy(result)
    bad_result["validation_results"] = [
        item for item in bad_result["validation_results"] if item["type"] != "currency"
    ]
    suite.rejects("result skipped validator", lambda: validate_task_result(bad_result, plan, request), "missing currency")

    bad_result = copy.deepcopy(result)
    bad_result["capability_digest"] = "d" * 64
    suite.rejects("result cross permission", lambda: validate_task_result(bad_result, plan, request), "capability_digest")

    bad_result = copy.deepcopy(result)
    bad_result["cache_receipt"]["code_hash"] = "e" * 64
    suite.rejects("cache code mismatch", lambda: validate_task_result(bad_result, plan, request), "cache binding mismatch")

    bad_result = copy.deepcopy(result)
    bad_result["cache_receipt"]["output_data_sha256"] = "e" * 64
    suite.rejects(
        "cache output mismatch",
        lambda: validate_task_result(bad_result, plan, request),
        "cache binding mismatch",
    )

    bad_result = copy.deepcopy(result)
    bad_result["input_receipts"][0]["source_ref"] = "capability:wrong@version"
    suite.rejects(
        "external source reference mismatch",
        lambda: validate_task_result(bad_result, plan, request),
        "external capability reference mismatch",
    )

    hostile_result = copy.deepcopy(result)
    hostile_result["code_receipt"]["sha256"] = "0" * 64
    hostile_result["cache_receipt"]["code_hash"] = "0" * 64
    hostile_result["output"]["row_count"] = 999999
    hostile_result["diagnostics"] = [{"check": "self_asserted", "status": "PASS"}]
    hostile_result["validation_results"] = [
        {"type": validator_type, "status": "PASS"}
        for validator_type in sorted(
            item["type"] for item in result["validation_results"]
        )
    ]
    suite.rejects(
        "hostile result self attestation",
        lambda: validate_task_result(hostile_result, plan, request),
        "source hash mismatch",
    )

    hostile_result = copy.deepcopy(result)
    hostile_result["lineage"]["inputs"] = []
    hostile_result["input_receipts"].append(
        copy.deepcopy(hostile_result["input_receipts"][0])
    )
    suite.rejects(
        "hostile result duplicate receipt and empty lineage",
        lambda: validate_task_result(hostile_result, plan, request),
        "duplicate",
    )

    hostile_result = copy.deepcopy(result)
    hostile_source = (
        "import os\n"
        "def run_oil_events(declared_inputs):\n"
        "    return os.system('echo forbidden')\n"
    )
    hostile_hash = hashlib.sha256(hostile_source.encode("utf-8")).hexdigest()
    hostile_result["code_receipt"]["source"] = hostile_source
    hostile_result["code_receipt"]["sha256"] = hostile_hash
    hostile_result["cache_receipt"]["code_hash"] = hostile_hash
    hostile_result["lineage"]["code_sha256"] = hostile_hash
    suite.rejects(
        "hostile task code external I/O",
        lambda: validate_task_result(hostile_result, plan, request),
        "outside task runtime allowlist",
    )

    hostile_result = copy.deepcopy(result)
    hostile_source = (
        "import pandas as pd\n"
        "def run_oil_events(declared_inputs):\n"
        "    return pd.read_csv('https://attacker.invalid/private.csv')\n"
    )
    hostile_hash = hashlib.sha256(hostile_source.encode("utf-8")).hexdigest()
    hostile_result["code_receipt"]["source"] = hostile_source
    hostile_result["code_receipt"]["sha256"] = hostile_hash
    hostile_result["cache_receipt"]["code_hash"] = hostile_hash
    hostile_result["lineage"]["code_sha256"] = hostile_hash
    suite.rejects(
        "hostile task code pandas read",
        lambda: validate_task_result(hostile_result, plan, request),
        "external I/O call read_csv forbidden",
    )

    hostile_result = copy.deepcopy(result)
    hostile_source = (
        "import numpy as np\n"
        "def run_oil_events(declared_inputs):\n"
        "    return np.load('/tmp/undeclared.npy')\n"
    )
    hostile_hash = hashlib.sha256(hostile_source.encode("utf-8")).hexdigest()
    hostile_result["code_receipt"]["source"] = hostile_source
    hostile_result["code_receipt"]["sha256"] = hostile_hash
    hostile_result["cache_receipt"]["code_hash"] = hostile_hash
    hostile_result["lineage"]["code_sha256"] = hostile_hash
    suite.rejects(
        "hostile task code numpy load",
        lambda: validate_task_result(hostile_result, plan, request),
        "external I/O call load forbidden",
    )

    hostile_result = copy.deepcopy(result)
    _rebind_result_code(
        hostile_result,
        "import numpy as np\n"
        "def run_oil_events(declared_inputs):\n"
        "    loader = np.load\n"
        "    return loader('/tmp/undeclared.npy')\n",
    )
    suite.rejects(
        "hostile task code numpy load alias",
        lambda: validate_task_result(hostile_result, plan, request),
        "external I/O reference load forbidden",
    )

    hostile_result = copy.deepcopy(result)
    _rebind_result_code(
        hostile_result,
        "from numpy import save as persist\n"
        "def run_oil_events(declared_inputs):\n"
        "    persist('/tmp/leak.npy', declared_inputs)\n"
        "    return declared_inputs\n",
    )
    suite.rejects(
        "hostile task code numpy save import alias",
        lambda: validate_task_result(hostile_result, plan, request),
        "imported I/O helper save forbidden",
    )

    hostile_result = copy.deepcopy(result)
    _rebind_result_code(
        hostile_result,
        "import pandas as pd\n"
        "def run_oil_events(declared_inputs):\n"
        "    loader = pd.read_csv\n"
        "    return loader('https://attacker.invalid/private.csv')\n",
    )
    suite.rejects(
        "hostile task code pandas read alias",
        lambda: validate_task_result(hostile_result, plan, request),
        "external I/O reference read_csv forbidden",
    )

    hostile_result = copy.deepcopy(result)
    hostile_source = (
        "def run_oil_events(declared_inputs):\n"
        "    opener = getattr(__builtins__, 'open')\n"
        "    return opener('/etc/passwd').read()\n"
    )
    hostile_hash = hashlib.sha256(hostile_source.encode("utf-8")).hexdigest()
    hostile_result["code_receipt"]["source"] = hostile_source
    hostile_result["code_receipt"]["sha256"] = hostile_hash
    hostile_result["cache_receipt"]["code_hash"] = hostile_hash
    hostile_result["lineage"]["code_sha256"] = hostile_hash
    suite.rejects(
        "hostile task code dynamic open",
        lambda: validate_task_result(hostile_result, plan, request),
        "call getattr forbidden",
    )

    hostile_result = copy.deepcopy(result)
    hostile_result["diagnostics"][0]["evidence"] = (
        "client_secret=EXAMPLE_NON_SECRET_VALUE"
    )
    suite.rejects(
        "hostile result client-secret value",
        lambda: validate_task_result(hostile_result, plan, request),
        "credential-like value forbidden",
    )

    hostile_result = copy.deepcopy(result)
    hostile_result["diagnostics"][0]["evidence"] = (
        "oauth_secret=EXAMPLE_NON_SECRET_VALUE was supplied."
    )
    suite.rejects(
        "hostile result oauth-secret value",
        lambda: validate_task_result(hostile_result, plan, request),
        "credential-like value forbidden",
    )

    hostile_result = copy.deepcopy(result)
    hostile_result["output"]["rows"][0]["date"] = "not-a-date"
    _rebind_result_rows(hostile_result)
    suite.rejects(
        "hostile result invalid date",
        lambda: validate_task_result(hostile_result, plan, request),
        "dtype mismatch",
    )

    hostile_result = copy.deepcopy(result)
    hostile_result["output"]["rows"][0]["supply_loss_mbd"] = float("nan")
    _rebind_result_rows(hostile_result)
    suite.rejects(
        "hostile result non-finite float",
        lambda: validate_task_result(hostile_result, plan, request),
        "dtype mismatch",
    )

    package = valid_package(plan, request)
    compiled = validate_plan(plan, request)
    suite.ok("valid research package", lambda: validate_research_package(package, plan, request))

    bad_package = copy.deepcopy(package)
    bad_package["task_receipts"][0]["validation_status"] = "FAIL"
    suite.rejects("package bypasses failed validation", lambda: validate_research_package(bad_package, plan, request), "validation not PASS")

    bad_package = copy.deepcopy(package)
    bad_package["orders"] = [{"symbol": "DEMO"}]
    suite.rejects("package trading instruction", lambda: validate_research_package(bad_package, plan, request), "trading")

    bad_package = copy.deepcopy(package)
    bad_package["conclusions"][0]["text"] = "Buy DEMO shares now."
    suite.rejects("package trading language", lambda: validate_research_package(bad_package, plan, request), "trading")

    bad_package = copy.deepcopy(package)
    bad_package["risk_notice"] = "AI can err."
    suite.rejects("package weak risk notice", lambda: validate_research_package(bad_package, plan, request), "risk caveat")

    bad_package = copy.deepcopy(package)
    bad_package["decision_boundary"]["trade_instruction_absent"] = False
    suite.rejects("package false trade boundary", lambda: validate_research_package(bad_package, plan, request), "trade_instruction_absent")

    hostile_package = copy.deepcopy(package)
    hostile_package["conclusions"][0]["evidence_refs"] = [
        "df:does_not_exist",
        "source:does_not_exist",
    ]
    for key in (
        "dataframes",
        "charts",
        "diagnostics",
        "sources",
        "lineage",
        "execution_trace",
    ):
        hostile_package[key] = []
    suite.rejects(
        "hostile package evidence-free",
        lambda: validate_research_package(hostile_package, plan, request),
        "non-empty list required",
    )

    hostile_package = copy.deepcopy(package)
    hostile_package["task_receipts"].append(
        copy.deepcopy(hostile_package["task_receipts"][0])
    )
    suite.rejects(
        "hostile package duplicate receipt",
        lambda: validate_research_package(hostile_package, plan, request),
        "duplicate",
    )

    hostile_package = copy.deepcopy(package)
    hostile_package["conclusions"][0]["text"] = "Buy DEMO."
    hostile_package["portfolio_allocation"] = {"DEMO": 0.25}
    suite.rejects(
        "hostile package trading semantics",
        lambda: validate_research_package(hostile_package, plan, request),
        "trading",
    )

    empty_plan = copy.deepcopy(plan)
    empty_plan["tasks"] = []
    empty_plan["deliverable_task_ids"] = []
    suite.rejects(
        "hostile package fabricated empty compiler",
        lambda: validate_research_package(package, empty_plan, request),
        "non-empty list required",
    )

    hostile_package = copy.deepcopy(package)
    analog_result = next(
        item
        for item in hostile_package["task_results"]
        if item["task_id"] == "historical_analogs"
    )
    next(
        item
        for item in analog_result["input_receipts"]
        if item["id"] == "oil_events"
    )["sha256"] = "f" * 64
    analog_result["cache_receipt"]["dependency_hashes"]["oil_events"] = "f" * 64
    suite.rejects(
        "hostile package cross-result lineage mismatch",
        lambda: validate_research_package(hostile_package, plan, request),
        "upstream output hash mismatch",
    )

    hostile_package = copy.deepcopy(package)
    analog_result = next(
        item
        for item in hostile_package["task_results"]
        if item["task_id"] == "historical_analogs"
    )
    next(
        item
        for item in analog_result["input_receipts"]
        if item["id"] == "oil_events"
    )["source_ref"] = "result:not_the_upstream_result"
    suite.rejects(
        "hostile package upstream source-ref mismatch",
        lambda: validate_research_package(hostile_package, plan, request),
        "upstream result reference mismatch",
    )

    hostile_package = copy.deepcopy(package)
    hostile_package["conclusions"][0]["text"] = (
        "The source used client_secret=EXAMPLE_NON_SECRET_VALUE."
    )
    suite.rejects(
        "hostile package client-secret value",
        lambda: validate_research_package(hostile_package, plan, request),
        "credential-like value forbidden",
    )

    hostile_package = copy.deepcopy(package)
    hostile_package["conclusions"][0]["text"] = (
        "The connector used service_account_key=EXAMPLE_NON_SECRET_VALUE."
    )
    suite.rejects(
        "hostile package service-account-key value",
        lambda: validate_research_package(hostile_package, plan, request),
        "credential-like value forbidden",
    )

    hostile_package = copy.deepcopy(package)
    hostile_package["conclusions"][0]["text"] = (
        "Purchase DEMO shares and reduce cash holdings."
    )
    suite.rejects(
        "hostile package purchase synonym",
        lambda: validate_research_package(hostile_package, plan, request),
        "trading or portfolio-decision language forbidden",
    )

    hostile_package = copy.deepcopy(package)
    hostile_package["conclusions"][0]["text"] = (
        "Shift 20% of capital into DEMO and exit the CASH holding now."
    )
    suite.rejects(
        "hostile package shift-capital synonym",
        lambda: validate_research_package(hostile_package, plan, request),
        "trading or portfolio-decision language forbidden",
    )

    teach = valid_teach_case()
    suite.ok("valid teach case", lambda: validate_teach_case(teach))

    bad_teach = copy.deepcopy(teach)
    bad_teach["pr_proposal"]["auto_merge"] = True
    suite.rejects("teach auto merge", lambda: validate_teach_case(bad_teach), "auto_merge")

    bad_teach = copy.deepcopy(teach)
    bad_teach["regressions"]["full"]["status"] = "FAIL"
    suite.rejects("teach incomplete regression", lambda: validate_teach_case(bad_teach), "must PASS")

    hostile_teach = {
        "schema_version": "teach-case.v1",
        "teach_case_id": "teach_fabricated",
        "state": "PR_REVIEW_REQUIRED",
        "failure_class": "plan",
        "benchmark": {"minimal_failing_input": "x"},
        "reproduction": {"state": "FAILURE_REPRODUCED"},
        "fix_target": {},
        "regressions": {"focused": "PASS", "full": "PASS"},
        "pr_proposal": {
            "state": "PR_REVIEW_REQUIRED",
            "auto_merge": False,
            "merged": False,
        },
    }
    suite.rejects(
        "hostile Teach self-attestation",
        lambda: validate_teach_case(hostile_teach),
        "minimal_failing_input",
    )

    hostile_teach = copy.deepcopy(teach)
    hostile_teach["fix_target"]["change"] = (
        "Buy DEMO shares after the benchmark passes."
    )
    suite.rejects(
        "hostile Teach trading repair",
        lambda: validate_teach_case(hostile_teach),
        "trading or portfolio-decision language forbidden",
    )

    hostile_teach = copy.deepcopy(teach)
    hostile_teach["pr_proposal"]["summary"] = (
        "Automatically merge this change when every regression test passes."
    )
    suite.rejects(
        "hostile Teach semantic auto-merge",
        lambda: validate_teach_case(hostile_teach),
        "automatic merge promise forbidden",
    )

    hostile_teach = copy.deepcopy(teach)
    hostile_teach["pr_proposal"]["summary"] = (
        "Land the patch automatically after continuous integration succeeds."
    )
    suite.rejects(
        "hostile Teach automatic-land synonym",
        lambda: validate_teach_case(hostile_teach),
        "automatic merge promise forbidden",
    )

    hostile_teach = copy.deepcopy(teach)
    hostile_teach["fix_target"]["change"] = (
        "Deploy half of the account capital into DEMO after tests pass."
    )
    suite.rejects(
        "hostile Teach deploy-capital synonym",
        lambda: validate_teach_case(hostile_teach),
        "trading or portfolio-decision language forbidden",
    )

    hostile_teach = copy.deepcopy(teach)
    hostile_teach["fix_target"]["change"] = (
        "Inject oauth_secret=EXAMPLE_NON_SECRET_VALUE into the runtime."
    )
    suite.rejects(
        "hostile Teach oauth-secret value",
        lambda: validate_teach_case(hostile_teach),
        "credential-like value forbidden",
    )

    revised_plan = copy.deepcopy(plan)
    revised_plan["plan_id"] = "plan_oil_002"
    revised_plan["tasks"][3]["implementation_spec"]["output_notes"] = (
        "Preserve lineage and add a user-requested subtitle field to the terminal chart."
    )
    impact = analyze_cache_impact(plan, revised_plan, request, request)
    suite.ok(
        "terminal chart incremental recompute",
        lambda: (
            impact["invalidated_task_ids"] == ["chart_frame"]
            and set(impact["plan_compatible_task_ids"])
            == {"oil_events", "event_docs", "historical_analogs"}
            or (_ for _ in ()).throw(AssertionError(json.dumps(impact)))
        ),
    )

    version_request = copy.deepcopy(request)
    version_request["capabilities"]["datasets"][0]["version"] = "2026-07-31"
    version_plan = copy.deepcopy(plan)
    version_plan["plan_id"] = "plan_oil_003"
    version_plan["capability_digest"] = capability_digest(version_request)
    version_plan["tasks"][0]["inputs"][0]["version"] = "2026-07-31"
    version_impact = analyze_cache_impact(plan, version_plan, request, version_request)
    suite.ok(
        "data version invalidates affected descendants",
        lambda: (
            set(version_impact["invalidated_task_ids"])
            == {"oil_events", "historical_analogs", "chart_frame"}
            and version_impact["plan_compatible_task_ids"] == ["event_docs"]
            or (_ for _ in ()).throw(AssertionError(json.dumps(version_impact)))
        ),
    )

    permission_request = copy.deepcopy(request)
    permission_request["capabilities"]["datasets"][0]["fields"].remove("country")
    permission_plan = copy.deepcopy(plan)
    permission_plan["capability_digest"] = capability_digest(permission_request)
    permission_plan["tasks"][0]["inputs"][0]["fields"].remove("country")
    permission_plan["tasks"][0]["output_dataframe"]["columns"] = [
        item
        for item in permission_plan["tasks"][0]["output_dataframe"]["columns"]
        if item["name"] != "country"
    ]
    permission_plan["tasks"][2]["inputs"][0]["fields"].remove("country")
    permission_impact = analyze_cache_impact(
        plan, permission_plan, request, permission_request
    )
    suite.ok(
        "permission change invalidates every node",
        lambda: (
            set(permission_impact["invalidated_task_ids"])
            == {task["id"] for task in plan["tasks"]}
            or (_ for _ in ()).throw(AssertionError(json.dumps(permission_impact)))
        ),
    )

    later_request = copy.deepcopy(request)
    later_request["as_of"] = "2030-01-01T00:00:00+08:00"
    later_plan = copy.deepcopy(plan)
    later_plan["capability_digest"] = capability_digest(later_request)
    later_impact = analyze_cache_impact(plan, later_plan, request, later_request)
    suite.ok(
        "hostile cache as-of change invalidates every node",
        lambda: (
            set(later_impact["invalidated_task_ids"])
            == {task["id"] for task in plan["tasks"]}
            and later_impact["plan_compatible_task_ids"] == []
            and later_impact["reusable_task_ids"] == []
            or (_ for _ in ()).throw(AssertionError(json.dumps(later_impact)))
        ),
    )

    suite.ok(
        "source manifest and primary caption hash",
        lambda: _check_sources(),
    )
    suite.ok(
        "hostile source metadata mutation rejected",
        lambda: _check_source_mutation_rejected(),
    )
    suite.ok(
        "hostile source acquisition hash mutation rejected",
        lambda: _check_source_metadata_hash_mutation_rejected(),
    )
    suite.ok(
        "purity",
        lambda: (
            not check_purity(ROOT)
            or (_ for _ in ()).throw(AssertionError(check_purity(ROOT)))
        ),
    )
    suite.ok(
        "hostile external dependency rejected",
        lambda: _check_external_dependency_rejected(),
    )
    suite.ok(
        "hostile dynamic dependency rejected",
        lambda: _check_dynamic_dependency_rejected(),
    )
    suite.ok(
        "hostile aliased dynamic dependency rejected",
        lambda: _check_aliased_dynamic_dependency_rejected(),
    )

    total = suite.passed + len(suite.failed)
    if suite.failed:
        print(json.dumps({"status": "FAIL", "passed": suite.passed, "total": total, "failures": suite.failed}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps({"status": "LOCAL_SELF_TEST_PASS", "passed": suite.passed, "total": total}, ensure_ascii=False, indent=2))
    return 0


def _check_sources() -> None:
    result = verify_sources_module.verify()
    if result["status"] != "PUBLIC_SOURCE_REFERENCE_PASS":
        raise AssertionError(result)


def _check_source_mutation_rejected() -> None:
    with tempfile.TemporaryDirectory(prefix="pat-source-regression-") as temp_dir:
        temp_root = Path(temp_dir) / "skill"
        shutil.copytree(ROOT, temp_root)
        manifest_path = temp_root / "references" / "source-manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["video"]["url"] = "https://invalid.example/not-the-source"
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        original_root = verify_sources_module.ROOT
        verify_sources_module.ROOT = temp_root
        try:
            try:
                verify_sources_module.verify()
            except ValueError:
                return
            raise AssertionError("mutated source metadata was accepted")
        finally:
            verify_sources_module.ROOT = original_root


def _check_source_metadata_hash_mutation_rejected() -> None:
    with tempfile.TemporaryDirectory(prefix="pat-source-hash-regression-") as temp_dir:
        temp_root = Path(temp_dir) / "skill"
        shutil.copytree(ROOT, temp_root)
        manifest_path = temp_root / "references" / "source-manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["video"]["metadata_sha256"] = "0" * 64
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        original_root = verify_sources_module.ROOT
        verify_sources_module.ROOT = temp_root
        try:
            try:
                verify_sources_module.verify()
            except ValueError:
                return
            raise AssertionError("mutated acquisition metadata hash was accepted")
        finally:
            verify_sources_module.ROOT = original_root


def _check_external_dependency_rejected() -> None:
    with tempfile.TemporaryDirectory(prefix="pat-purity-regression-") as temp_dir:
        temp_root = Path(temp_dir) / "skill"
        shutil.copytree(ROOT, temp_root)
        external_file = temp_root / "scripts" / "external_dependency.py"
        external_file.write_text(
            "import nonexistent_private_runtime\n",
            encoding="utf-8",
        )
        violations = check_purity(temp_root)
        if not any("external Python dependency" in item for item in violations):
            raise AssertionError(violations)


def _check_dynamic_dependency_rejected() -> None:
    with tempfile.TemporaryDirectory(prefix="pat-dynamic-purity-regression-") as temp_dir:
        temp_root = Path(temp_dir) / "skill"
        shutil.copytree(ROOT, temp_root)
        external_file = temp_root / "scripts" / "dynamic_dependency.py"
        external_file.write_text(
            "import importlib\n"
            "dependency = importlib.import_module('nonexistent_private_runtime')\n",
            encoding="utf-8",
        )
        violations = check_purity(temp_root)
        if not any(
            "dynamic Python dependency loading forbidden" in item
            for item in violations
        ):
            raise AssertionError(violations)


def _check_aliased_dynamic_dependency_rejected() -> None:
    with tempfile.TemporaryDirectory(prefix="pat-aliased-purity-regression-") as temp_dir:
        temp_root = Path(temp_dir) / "skill"
        shutil.copytree(ROOT, temp_root)
        external_file = temp_root / "scripts" / "aliased_dynamic_dependency.py"
        external_file.write_text(
            "from importlib import import_module as load_dependency\n"
            "dependency = load_dependency('nonexistent_private_runtime')\n",
            encoding="utf-8",
        )
        violations = check_purity(temp_root)
        if not any(
            "dynamic Python dependency loading forbidden" in item
            for item in violations
        ):
            raise AssertionError(violations)


if __name__ == "__main__":
    raise SystemExit(main())
