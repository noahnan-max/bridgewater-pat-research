# Investment research planning patterns

These are local implementation patterns for applying the public PAT architecture to investment investigation. They are not attributed to Bridgewater's private research methods.

## Historical event analogy

1. Define the current event and measurable transmission mechanism.
2. Retrieve comparable historical events with explicit inclusion criteria.
3. Normalize event windows, frequency, currency, and units.
4. Compare first-order quantity effects, price responses, policy responses, and recovery paths.
5. Record non-comparability rather than forcing a match.
6. Separate observed facts from interpretation and scenario implications.

## Structured plus unstructured evidence

Keep time series and documents in separate source tasks. Extract claims, dates, entities, definitions, and source references from documents into a typed DataFrame before joining to quantitative series. Never let narrative text silently overwrite a numeric observation.

## Time-series inspection

Every series plan must answer:

- What does one row represent?
- Is the frequency observed, reported, or resampled?
- Is the value a level, flow, rate, index, share, or change?
- What is the unit and currency basis?
- Are values nominal, real, spot, average, seasonally adjusted, or annualized?
- What missingness and revision behavior is expected?
- What prior range or sign behavior is reasonable, and what would falsify it?

## Research package

Use charts to expose relationships, not to decorate. Every chart declares source DataFrames, fields, transformation, frequency, unit, currency, and caveats. Conclusions cite chart/table/source IDs and distinguish evidence from interpretation.

## Repair discipline

Repair the smallest responsible layer:

- incorrect permission/context → request or capability binding;
- wrong analytical decomposition → plan;
- incorrect transformation → generated code;
- bad data or schema → source/data task;
- validator bug → execution harness;
- missing user preference → Chat Agent clarification.
