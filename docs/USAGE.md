# Usage

## Install

Clone into an agent Skill directory:

```bash
git clone https://github.com/noahnan-max/bridgewater-pat-research.git \
  ~/.codex/skills/bridgewater-pat-research
```

Restart or refresh the agent's Skill discovery. The required entrypoint is `SKILL.md`.

## Invoke

Example:

```text
Use bridgewater-pat-research to compile this question into a
permission-bound typed analysis plan. Return the validated request and
compiled DAG first. Do not create trading instructions.

Question: How does the current disruption compare with historical
oil-supply shocks, and which transmission channels are measurable?
```

## Design-only mode

Use this mode when real capabilities or data are unavailable.

Required output:

1. valid `research-request.v1`;
2. valid `analysis-plan.v1`;
3. compiler receipt;
4. explicit execution and evidence gaps.

Do not fabricate `task-result.v1` or claim `RESEARCH_READY`.

## Executed mode

An external permission harness and ordinary runtime must supply declared inputs and execute generated transformation code.

Required output:

1. request;
2. compiled plan;
3. one validated task result per compiled task;
4. final research package;
5. Teach case only after a reproducible failure or user correction.

## CLI reference

Use the validated fictional fixtures:

```bash
EX=examples/validated-oil-investigation

python3 scripts/validate_research_request.py "$EX/request.json"
python3 scripts/validate_analysis_plan.py "$EX/plan.json" "$EX/request.json"
python3 scripts/compile_dag.py "$EX/plan.json" "$EX/request.json"
python3 scripts/validate_task_result.py \
  "$EX/result.json" "$EX/plan.json" "$EX/request.json"
python3 scripts/validate_research_package.py \
  "$EX/package.json" "$EX/plan.json" "$EX/request.json"
python3 scripts/validate_teach_case.py "$EX/teach_case.json"
python3 scripts/analyze_cache_impact.py \
  "$EX/plan.json" "$EX/later_plan.json" \
  "$EX/request.json" "$EX/later_request.json"
```

All commands return JSON and use exit code `0` for acceptance and `2` for contract rejection.

## How to read a failure

Common failure locations:

- `request.*` — identity, capability, sensitive-field, or research-only boundary;
- `plan.tasks.*` — dependency, capability, schema, semantics, or validator contract;
- `result.*` — code, input receipt, materialized output, validation, cache, or lineage mismatch;
- `package.*` — missing task result, broken reference, upstream/downstream hash mismatch, or decision-boundary violation;
- `teach_case.*` — missing reproduction/regression evidence or autonomous merge semantics.

Fix the smallest responsible layer and rerun all affected descendants.

## Public source verification

```bash
python3 scripts/verify_sources.py
```

This verifies source-reference metadata, timestamp trace coverage, and the absence of excluded third-party artifacts. It does not download or redistribute the original source materials.

## Development validation

```bash
PYTHONDONTWRITEBYTECODE=1 python3 scripts/self_test.py
PYTHONDONTWRITEBYTECODE=1 python3 scripts/check_purity.py .
uv run --with jsonschema python3 scripts/validate_schemas.py
uv run --with jsonschema python3 scripts/validate_public_release.py
```

## Operational limits

This repository does not provide a production sandbox, data connector, persistent scheduler, cache store, pull-request bot, or trading system. Integrators must implement those components while preserving the contracts and fail-closed behavior.
