# Ticket 054: harden-errors-effects-and-completeness-status-allowlist

- **ID**: ticket-054
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-29

## Goal and scope

Close 8 fail-open/crash edge cases in `semcod/apifit` pre-merge verification:

1. `proto/apifit/field_compare.py`: enforce strict `_error_list` (list of non-empty strings; rejects bare strings, mixed types, blanks) and `_effects_dict` (dict only) with strict `_same_const` equality (catches `True` vs `1` in `effects`).
2. `proto/apifit/completeness.py`: enforce positive `COMPLETE_STATUSES` allowlist on explicit non-null `status` in both `check_duplication_snapshot` and `check_diagit_audit` (returning `unknown` for unrecognized or non-string statuses) and reject `done > total` (`P01-DIAGIT-COUNT-INVALID`).

## Acceptance criteria

- [x] AC-01: `test_errors_and_effects_strict_validation_and_bool_int_parity` and `test_unrecognized_or_non_str_status_and_done_gt_total_fail_closed` pass and validate against `operations/dockuri.json`.
- [x] AC-02: Full `proto/tests` suite passes.
- [x] AC-03: `ruff`, `wellman check`, and `./project/governance-check.sh` report 0 errors on modified implementation files.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose and raw command logs are not required delivery output.
