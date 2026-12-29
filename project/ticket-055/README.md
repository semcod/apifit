# Ticket 055: add-pre-merge-producer-consumer-compatibility-gate-and-regression-matrix

- **ID**: ticket-055
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-29

## Goal and scope

Provide an offline, fail-closed pre-merge producer–consumer compatibility gate (`apifit compat-gate`) reusing `apifit.field_compare.compare_contracts` across pinned contract bundles.

## Acceptance criteria

- [x] AC-01: Matching pinned contracts pass (exit `0`), divergent status enums/const drift/missing contracts block pre-merge (`no_fit`, exit `1`), and missing/invalid revision or empty fields hold fail-closed (`hold_unknown`, exit `1`).
- [x] AC-02: Full `proto/tests` suite passes.
- [x] AC-03: `wellman check` and `./project/governance-check.sh` report 0 errors.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose and raw command logs are not required delivery output.
