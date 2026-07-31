---
name: bridgewater-pat-research
description: Compile an investment investigation into a permission-bound, typed DataFrame DAG; separate user-facing analysis from task-scoped Python/Pandas generation; validate execution deterministically; diagnose and repair failures; reuse unaffected work; deliver a research-only package; and convert feedback into review-only regression cases. Use for macro, market, company, event, historical-analogy, time-series, or mixed structured/unstructured investment investigations that need an auditable plan and result. Do not use for portfolio construction, orders, trading, or claims about Bridgewater's full investment process.
---

# Bridgewater PAT Investment Research

## Scope and provenance

Implement the investigation architecture described in LangChain's public Bridgewater PAT talk. Read [source-boundary.md](references/source-boundary.md) before making architectural claims and use [pat-architecture-trace.md](references/pat-architecture-trace.md) when changing the workflow.

This is an independent, unofficial implementation. “Bridgewater” and “PAT” identify the public source that inspired the workflow; they do not imply endorsement, authorization, or fidelity to private systems. The talk describes PAT as an investigation agent inside a broader research loop, not the complete investment process. This Skill must never construct portfolios, generate orders, access brokers, or convert research into trading instructions.

## Operating contract

Keep the two agent roles separate:

- **Chat Agent**: clarify the user's question, comparison frame, analysis depth, and desired presentation. Discuss research intent and results only. Do not expose generated Python, internal execution logs, or Coding Agent details.
- **Coding Agent**: receive exactly one compiled task and implement its declared transformation in Python/Pandas. It must not reinterpret the investment question, widen permissions, alter the plan, or talk to the user.

Ordinary deterministic code executes generated code. Models do not choose whether validation runs. A failed required check always produces `REPAIR_REQUIRED`; it can never be presented as research-ready.

Use only these local states:

`CLARIFYING → PLAN_READY → COMPILED → RUNNING → VALIDATING → REPAIR_REQUIRED / RESEARCH_READY`

Teach uses:

`FAILURE_REPRODUCED → REGRESSION_PASS → PR_REVIEW_REQUIRED`

These names are local implementation controls, not reported Bridgewater terminology.

## Workflow

### 1. Bind capabilities before planning

Create `research-request.v1` from [contracts.md](references/contracts.md). Bind the current user's allowed datasets, document collections, tools, field scopes, versions, and output intent. Store capability references, not credentials.

Fail closed:

- Do not place an unlisted dataset, collection, tool, or field in a plan.
- Do not expose denied resources through diagnostics, generated code, lineage, or cache metadata.
- Recompute the capability digest whenever identity or permission scope changes.

Run:

```bash
python3 scripts/validate_research_request.py request.json
```

### 2. Clarify until analysis can be typed

Ask only questions that change the analysis: target variable, historical comparison, time range, frequency, currency, unit, transformation, population, event window, evidence scope, or output form. Remain `CLARIFYING` while any material semantic choice is unknown.

### 3. Write the plan as a natural-language Python project

Create `analysis-plan.v1`. A plan is not a checklist. Each task is a deterministic function specification with:

- declared external and upstream inputs;
- a single output DataFrame;
- grain, primary key, columns, data types, units, frequencies, currencies, and semantics;
- dependencies and report role;
- transformation method;
- schema, missingness, range, frequency, currency, dimensional, and prior-consistency checks;
- node-scoped cache bindings.

The plan must make the analytical reasoning inspectable before code exists. Read [investment-research-patterns.md](references/investment-research-patterns.md) for investment-specific planning patterns.

### 4. Compile permissions and the DAG deterministically

Run:

```bash
python3 scripts/validate_analysis_plan.py plan.json request.json
python3 scripts/compile_dag.py plan.json request.json > compiled-plan.json
```

The compiler rejects:

- checklist-only tasks or missing DataFrame schemas;
- undeclared fields or dependencies;
- cycles, unknown nodes, and tasks that cannot reach a declared deliverable;
- permission or version mismatches;
- ambiguous units, frequencies, currencies, or semantics;
- missing validation classes;
- user-facing Coding Agents.

Compilation emits deterministic topological layers, a global plan hash, capability digest, and node-scoped task-plan hashes. Tasks in the same layer may be generated in parallel. A node-scoped hash binds the task's plan slice and upstream hashes, enabling safe incremental reuse when an unrelated downstream presentation task changes.

### 5. Generate and execute one task at a time

Give a Coding Agent only:

- the compiled task;
- schemas for declared inputs and output;
- the allowed task-scoped capability slice;
- approved library/runtime constraints;
- required validators.

Execute its code through the ordinary runtime. Capture code, input, dependency, data-version, capability, and task-plan hashes. Never let generated code suppress or redefine validators.

Generated task code is transformation-only: it may operate on injected declared inputs and approved analytical libraries, but it may not open files, call networks or brokers, spawn processes, write data, or fetch additional resources. External data and tools are resolved by the permission harness before execution and passed in through declared receipts.

### 6. Validate, diagnose, and repair

Create `task-result.v1`, then run:

```bash
python3 scripts/validate_task_result.py task-result.json plan.json request.json
```

Validate exact schema plus frequency, currency, dimension, missingness, reasonable range, and declared priors. When a check fails:

1. mark the task `REPAIR_REQUIRED`;
2. preserve diagnostics and the failing receipt;
3. determine whether the defect is data, implementation, plan, or validation-harness related;
4. repair the smallest responsible layer;
5. re-execute the node and affected downstream nodes;
6. repeat all required checks.

Do not silently coerce unknown values to zero, change units, resample frequencies, or replace missing sources.

### 7. Recompute only affected nodes

Compare old and new plans:

```bash
python3 scripts/analyze_cache_impact.py old-plan.json new-plan.json old-request.json new-request.json
```

Any capability, source-version, or request `as_of` change invalidates affected nodes and their descendants. Static analysis reports only plan-compatible nodes. Runtime reuse remains blocked until task-plan, `as_of`, data-version, code, permission, dependency-output, and cached-output receipts all match. Derived series remain lineage-bearing candidate artifacts and must not be written into an authoritative data system.

### 8. Deliver a research-only package

Create `research-package.v1`, then run:

```bash
python3 scripts/validate_research_package.py research-package.json plan.json request.json
```

Deliver conclusions, materialized task results, DataFrames, charts, diagnostics, sources, lineage, and an execution trace. The package validator recompiles the original plan/request and revalidates every embedded task result. Every material statement must resolve to an output, chart, diagnostic, lineage item, or source. Preserve caveats from Bridgewater's AI risk disclosure: AI output can be inaccurate, flawed, or vulnerable, potentially materially so.

The package must declare `research_only: true`, contain no trading fields, and reach `RESEARCH_READY` only after every required task validation passes.

### 9. Turn feedback into a Teach case

Classify feedback as `business_context`, `behavior`, `plan`, or `execution_harness`. Create the smallest failing `teach-case.v1`, reproduce it, make the narrowest repair, run focused tests and the full regression suite, then stop at a human-reviewable PR proposal.

Run:

```bash
python3 scripts/validate_teach_case.py teach-case.json
```

Never auto-merge, self-approve, or silently modify a production system.

## Required outputs

For a design-only request, return the validated request, compiled plan, and explicit execution gaps. Do not fabricate task results.

For an executed investigation, return:

1. `research-request.v1`
2. `analysis-plan.v1` plus compiler receipt
3. one `task-result.v1` per task
4. `research-package.v1`
5. `teach-case.v1` only when feedback or a reproducible failure exists

Use the templates under `assets/examples/` and versioned schemas under `assets/schemas/`.

## Validation

Before changing or distributing this Skill, run:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 scripts/self_test.py
PYTHONDONTWRITEBYTECODE=1 python3 scripts/verify_sources.py
PYTHONDONTWRITEBYTECODE=1 python3 scripts/check_purity.py .
uv run --with jsonschema python3 scripts/validate_public_release.py
```

`PAT_SKILL_VALIDATED` means only that the public source references, contracts, deterministic validators, fault injections, and Skill-level tests passed. It does not prove real data access, model correctness, persistent orchestration, real cache replay, PR integration, production readiness, or Bridgewater equivalence.
