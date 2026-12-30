# Ticket 059: allow-identical-propertyless-object-passthrough-in-mapping

- **ID**: ticket-059
- **Owner**: antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-30

## Goal and scope

Implement the conservative recommendation from `semcod/apifit#59` (`docs/analysis/contract-version-adaptation.md`, Atlas `r6.78`): allow `proto/apifit/mapping.py:_object` to pass through property-less open object values (deep-copied after `_json_norm` validation) strictly when both source and target schemas declare identical non-annotation JSON Schema constraints.

No edits to `compat_gate.py`, consent materiality, authorization rules, `docs/**`, or `test_fit.py`.

## Acceptance criteria

- [x] AC-01: Identical property-less open objects round-trip losslessly and return independent deep copies; structural/constraint drift, `properties` objects, `additionalProperties: false`, unmapped `consent` fields, and non-finite floats fail closed.
- [x] AC-02: Full `proto/tests` suite passes with zero regressions.
- [x] AC-03: `ruff`, `governance-check.sh`, `wellman check`, and live `contract_version_adaptation.py` re-check (`24/24` shared-valid, `11/11` `consent`/`missingInputs` still held, `gate_old_to_new: hold_unknown`) pass.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.
