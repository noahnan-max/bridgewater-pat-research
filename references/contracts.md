# Versioned contracts

The JSON Schema files under `assets/schemas/` document interchange shapes. The Python validators under `scripts/` are the deterministic acceptance authority.

## `research-request.v1`

Captures the investment question, anonymous/stable user-role reference, read-only capability manifest, `as_of`, and research-only output intent.

Capability groups:

- `datasets`: ID, version, allowed fields, read access;
- `document_collections`: ID, version, read access;
- `tools`: ID, version, read access.

Do not place credentials, tokens, private keys, raw personal identifiers, or denied-resource metadata in the contract.

## `analysis-plan.v1`

Represents a natural-language Python project. Every task is a deterministic function specification:

- `analysis_intent`;
- `implementation_spec.operation`, `expression_or_method`, and `output_notes`;
- declared `depends_on` and typed `inputs`;
- one `output_dataframe` with grain, primary key, and typed columns;
- all seven validator classes;
- cache bindings;
- `report_role`.

Columns always declare:

- `name`
- `dtype`
- `unit`
- `frequency`
- `currency`
- `semantic`
- `nullable`

Use explicit strings such as `not_applicable`, `event`, or `static` when a dimension is genuinely inapplicable. Never leave it blank.

Compilation returns:

- global `plan_hash`;
- `capability_digest`;
- deterministic topological `layers`;
- one node-scoped `task_hash` per task.

The node-scoped hash is the cache's plan binding: it hashes the task specification, capability digest, request `as_of`, and upstream task-plan hashes. Static comparison may identify plan-compatible nodes, but it never declares a cached output reusable. A task-result cache receipt separately binds the actual upstream output hashes and the current output hash. Reuse requires matching runtime receipts for the task plan, request `as_of`, data versions, code, permission scope, dependency outputs, and cached output.

## `task-result.v1`

Binds an executed node to:

- global plan and node-scoped task-plan hashes;
- capability digest;
- materialized Python source and matching code hash;
- input receipts;
- exact typed output schema, materialized rows, row count, and data hash;
- diagnostics, all required validation results, and an ordinary-runtime receipt hash;
- cache receipt and lineage.

The contract validator recomputes source, row-artifact, validation-receipt, cache, and lineage hashes; statically rejects generated-code file, network, process, or write access; checks materialized row keys, data types, nullability, primary-key uniqueness, and declared missingness; and rejects duplicate, missing, wrong-kind, or mismatched external input receipts. Domain-specific range and prior checks still depend on the ordinary runtime's evidence-bearing validator receipt and are not independently re-executed by the contract validator.

## `research-package.v1`

Contains research conclusions, embedded materialized task results, DataFrame references, charts, diagnostics, sources, lineage, execution trace, task receipts, and an AI-risk notice. The validator recompiles the original plan/request and revalidates every task result. Every conclusion reference must resolve to a declared package object. It is valid only when:

- `research_only` is true;
- state is `RESEARCH_READY`;
- all compiled tasks have exactly one passing receipt and one revalidated materialized result;
- every downstream task input receipt matches the validated upstream output hash;
- DataFrame, chart, diagnostic, source, lineage, and conclusion references all resolve exactly;
- plan and capability hashes match;
- no trading or credential fields exist.

## `teach-case.v1`

Captures:

- one failure class: `business_context`, `behavior`, `plan`, or `execution_harness`;
- a minimal failing benchmark;
- proof of `FAILURE_REPRODUCED`;
- a narrow fix target;
- focused and full regression passes;
- an unmerged, non-auto-merge PR proposal in `PR_REVIEW_REQUIRED`.

Teach improves a reviewed workflow; it does not authorize autonomous production modification.
