# Ticket 051: fail-closed-empty-contract-comparison

- **ID**: ticket-051
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-29

## Goal and scope

Fix the fail-open edge case where `compare_contracts({}, {})` returned `decision="mapped"` with zero differences when both contracts had empty `fields`.

- `proto/apifit/field_compare.py`: add `contract_fields_empty` to `_UNKNOWN_KINDS` and emit a material `contract:fields` difference when `all_keys` is empty.
- `proto/tests/test_field_compare.py`: preserve the PR #41 (`ticket-040`) digest verification against its exact git blob (`9c6d516a482c5b95d3ed2b1ac0ee97f1fc195ad5`) and add `test_empty_contracts_fail_closed_to_unknown` validating outputs against `operations/dockuri.json`.

## Acceptance criteria

- [x] AC-01: Empty contracts fail closed to `decision="unknown"` (`contract_fields_empty`, `unjustified_material_count=1`, `auto_apply_allowed=false`); justified marker returns `review_required`; envelope conflict takes precedence as `no_fit`.
- [x] AC-02: PR #33 and PR #41 historical evidence blobs remain strictly verified and the full `proto/tests` suite passes.
- [x] AC-03: `wellman check` and `./project/governance-check.sh` report 0 errors.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose and raw command logs are not required delivery output.
