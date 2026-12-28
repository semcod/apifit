# Ticket 032: Normalize field units and compare array items units in field_compare

- **ID**: ticket-032
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-28

## Goal and scope

Close the two `semcod/apifit` unit-comparison gaps identified in the Atlas r6.32 R04 parity matrix (`docs/analysis/atlas-r632-r04-unit-parity.md`):

- Trim whitespace and normalize blank strings (`""`, `"   "`) to `None` when comparing field units (`U4`, `U6`), keeping unit comparison case-sensitive and fail-closed for non-strings with strict type equality (`True != 1`).
- Read `items.unit` / `items.x-unit` for `array` fields (`U7`): use it as the effective `unit` when top-level unit is absent/blank, and compare `items.unit` when top-level `unit` matches on an array field.
- Keep `auto_apply_allowed: false` and preserve caller input dicts without mutation.
- Files in scope: `proto/apifit/field_compare.py`, `proto/tests/test_field_compare.py`.
- Out of scope: modifying `.subactor/recovery/r632-r04/results.json` or unrelated modules.

## Acceptance criteria

- [x] AC-01: Unit whitespace is trimmed and empty/whitespace-only/`None` units normalize to `None` while preserving case sensitivity and strict type equality (`True != 1`).
- [x] AC-02: `array` fields compare `items.unit` / `items.x-unit` (effective `unit` fallback and `items.unit` mismatch when top-level `unit` matches), supporting justified `review_required` with `auto_apply_allowed: false`.
- [x] AC-03: Full `pytest` suite passes without mutating inputs and `governance_check.py --base main --head HEAD` passes.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 56/100 |
| Complexity | L |
| Estimated effort | 61 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
