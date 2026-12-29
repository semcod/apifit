# Ticket 053: fail-closed-diagit-counts-and-one-sided-field-types

- **ID**: ticket-053
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-29

## Goal and scope

Close two additional fail-open gaps in `semcod/apifit` pre-merge verification:

1. `proto/apifit/completeness.py`: validate explicit Diagit `completed`/`processed`/`scanned` and `total` counts strictly (non-negative non-bool `int`), returning `unknown` (`P01-DIAGIT-COUNT-INVALID`) for malformed/negative/bool values and `incomplete` (`P01-DIAGIT-ZERO-TOTAL`) for `total == 0`.
2. `proto/apifit/field_compare.py`: for one-sided fields (`source_only`/`target_only`), validate `required`/`price_impact`/`effect_impact` strictly via `_flag_value` and verify `_normalize_type(meta.get("type"))`, emitting `field_unknown_type` so invalid/missing types fail closed to `unknown` while valid optional fields still map.

## Acceptance criteria

- [x] AC-01: `test_diagit_malformed_negative_and_zero_counts_fail_closed` and `test_one_sided_field_unknown_type_and_non_bool_flags_fail_closed` pass and validate against `operations/dockuri.json`.
- [x] AC-02: Full `proto/tests` suite passes.
- [x] AC-03: `ruff`, `wellman check`, and `./project/governance-check.sh` report 0 errors on modified implementation files.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose and raw command logs are not required delivery output.
