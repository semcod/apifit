# Ticket 052: detect-const-drift-and-invalid-snapshot-flags

- **ID**: ticket-052
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-29

## Goal and scope

Close two fail-open gaps in `semcod/apifit` pre-merge verification:

1. `proto/apifit/field_compare.py`: compare JSON Schema `const` values strictly via `Draft202012Validator` (`_same_const`), catching authority/gate escalation (`const: false -> true`, `"HOLD" -> "GO"`), strict bool-vs-int drift, and added/removed `const` as `no_fit` (or `review_required` when explicitly justified).
2. `proto/apifit/completeness.py`: fail closed to `unknown` when `incomplete` is present with a non-bool value (`P01-SNAPSHOT-INCOMPLETE-FLAG-INVALID`) or `requested_files` is present and not a non-negative strict integer (`P01-REQUESTED-FILES-INVALID`).

## Acceptance criteria

- [x] AC-01: `test_const_drift_and_authority_escalation_are_no_fit` and `test_malformed_incomplete_and_requested_files_fail_closed_to_unknown` pass and validate against `operations/dockuri.json`.
- [x] AC-02: Full `proto/tests` suite passes.
- [x] AC-03: `ruff`, `wellman check`, and `./project/governance-check.sh` report 0 errors on modified implementation files.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose and raw command logs are not required delivery output.
