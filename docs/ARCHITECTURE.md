# Architecture

## 1. Design thesis

This project treats investment investigation as a compiler problem. The model is useful for clarification and code generation, but correctness, permission enforcement, dependency ordering, and delivery gates belong to deterministic contracts and ordinary code.

The system has two planes:

- **Control plane** — request, capabilities, typed plan, compiler receipts, state transitions, validation policy, cache impact, and Teach regression.
- **Execution plane** — task-scoped code generation, injected declared inputs, ordinary Python/Pandas execution, materialized output, and runtime receipts.

The public repository implements the contracts, compiler, static generated-code controls, validators, examples, and regression suite. It does not ship a persistent orchestrator, production sandbox, market-data connector, or broker integration.

## 2. State machines

Research:

```text
CLARIFYING
  -> PLAN_READY
  -> COMPILED
  -> RUNNING
  -> VALIDATING
  -> REPAIR_REQUIRED | RESEARCH_READY
```

Teach:

```text
FAILURE_REPRODUCED
  -> REGRESSION_PASS
  -> PR_REVIEW_REQUIRED
```

These are local implementation controls, not claimed Bridgewater internal names.

## 3. Capability binding

`research-request.v1` is the root of authority. It identifies read-only datasets, document collections, tools, versions, and field scopes. The canonical capability digest is included in the plan, compiled tasks, results, cache receipts, and final package.

The compiler fails closed when a task:

- names an undeclared resource;
- requests a field outside an allowed dataset scope;
- changes a resource version;
- leaks denied metadata through diagnostics;
- attempts to bind credentials instead of capability references.

Changing identity, role, scope, or resource versions requires a new request and invalidates affected cached work.

## 4. Plan-as-analysis

`analysis-plan.v1` is a natural-language Python project. Each task represents one deterministic transformation and one output DataFrame.

A task declares:

- analysis intent and report role;
- operation, method, and output notes;
- external and upstream inputs;
- dependencies;
- output grain and primary key;
- typed columns with units, frequency, currency, semantics, and nullability;
- seven required validator classes;
- cache bindings.

This moves semantic choices—such as level versus flow, reported versus resampled frequency, nominal versus real, and spot versus average—into an inspectable contract before code exists.

## 5. Compilation

Compilation performs:

1. request and capability validation;
2. task and output-schema validation;
3. dependency and field-resolution checks;
4. cycle and unknown-node detection;
5. deliverable reachability checks;
6. deterministic topological layering;
7. global plan hashing;
8. node-scoped task-plan hashing.

Tasks in the same topological layer may be generated in parallel. Execution still follows dependencies.

The node hash binds the task specification, capability digest, request `as_of`, and upstream task-plan hashes. It supports static impact analysis but does not by itself prove that a cached output is reusable.

## 6. Task-scoped code generation

The Coding Agent receives only:

- one compiled task;
- declared input and output schemas;
- the task's allowed capability slice;
- approved runtime constraints;
- mandatory validators.

It cannot change the research question or plan. Generated transformation code is statically rejected if it attempts file, network, process, dynamic dependency, or write access. External sources must be resolved by a permission harness and injected through declared receipts.

Static checks are defense in depth, not a substitute for a production sandbox.

## 7. Result validation

`task-result.v1` binds an execution to the compiled plan. The validator recomputes and compares:

- Python source and code hash;
- plan, task-plan, and capability hashes;
- external and upstream input receipts;
- materialized rows and output data hash;
- exact schema, dtypes, nullability, and primary-key uniqueness;
- diagnostics and all required validation results;
- ordinary-runtime validation receipt;
- cache receipt and lineage.

Validation failure produces `REPAIR_REQUIRED`. The smallest responsible layer is repaired: request, plan, source/data task, generated transformation, runtime validator, or missing user context.

## 8. Incremental recomputation

Static impact analysis marks tasks as plan-compatible or invalidated. Runtime reuse still requires exact matches for:

- task-plan hash;
- request `as_of`;
- data versions;
- code hash;
- capability digest;
- actual dependency-output hashes;
- cached-output hash.

Any mismatch invalidates that node and its descendants. A terminal chart change can preserve unaffected upstream work; a permission or data-version change cannot.

Derived series remain lineage-bearing candidate artifacts with `authoritative_write: false`.

## 9. Research delivery

`research-package.v1` recompiles the request and plan and revalidates every embedded result. It requires exactly one valid result and receipt for every compiled task. Cross-task input hashes must match validated upstream outputs.

Every conclusion must resolve to a declared DataFrame, chart, diagnostic, lineage object, or source. The package must be `research_only: true`, include an AI-risk notice, and contain no trading or credential fields.

## 10. Teach loop

`teach-case.v1` classifies a failure as:

- `business_context`;
- `behavior`;
- `plan`;
- `execution_harness`.

It requires a minimal benchmark, reproduction proof, a narrow fix target, focused tests, full regression, and an unmerged PR proposal. The loop ends at human review and cannot auto-merge or self-approve.

## 11. Trust boundary

The project enforces contract integrity and many classes of structural failure. It cannot establish the truth of external data, the investment validity of a model, or the safety of a production runtime. Users remain responsible for source rights, data permissions, analytical review, and any downstream decision.
