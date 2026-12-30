# Ticket 060: support-fail-closed-oneof-in-field-compare-and-compat-gate

- **ID**: ticket-060
- **Owner**: antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-30

## Goal and scope

Add conservative, fail-closed JSON Schema `oneOf` shape comparison to `proto/apifit/field_compare.py` (used by `evaluate_compat_gate`), closing the `goal`/`scope` `oneOf` gap noted in `semcod/apifit#59` without altering `consent` materiality, authorization boundaries, `docs/**`, or existing `_normalize_type` behavior.

## Acceptance criteria

- [x] AC-01: Identical `oneOf` fields (reordered branches, differing annotations) evaluate to `mapped` / `pass`; divergent branches and `type`-vs-`oneOf` mismatches block as `no_fit` / `block`; empty, untyped, `$ref`, duplicate, mixed `type`+`oneOf`, non-finite, and overly nested `oneOf` declarations hold as `field_unknown_type` / `hold_unknown`.
- [x] AC-02: Full `proto/tests` suite passes with zero regressions.
- [x] AC-03: `ruff`, `governance-check.sh`, `wellman check`, and live Autonomy `goal`/`scope` → `wellmanifest/report` cross-repo verification (`PASS`/`BLOCK`/`HOLD`) pass.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.
