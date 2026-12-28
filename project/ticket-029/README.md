# Ticket 029: Add fail-closed envelope checks to compare_contracts for P02 parity

- **ID**: ticket-029
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-28

## Goal and scope

Close the Atlas r6.30 P02 gap in `proto/apifit/field_compare.py` by adding fail-closed comparison of contract envelope metadata (`version`, `transport`, `scope`, `privacy`, `source`) to `compare_contracts()` with optional `require_envelope=True` strict mode (`mapped` / `review_required` / `unknown` / `no_fit`), preserving 100% backward compatibility for existing callers.

## Acceptance criteria

- [x] AC-01: Conflicting `version`, `transport`, `scope`, `privacy`, or `source` returns `decision="no_fit"` (`kind="envelope_mismatch"`).
- [x] AC-02: Missing or blank envelope metadata (on either side, or when `require_envelope=True`) returns `decision="unknown"` (`kind="envelope_unknown"`), while explicit conflicts take precedence (`no_fit`).
- [x] AC-03: Full `semcod/apifit` pytest suite, ruff lint, and `project/governance-check.sh` pass cleanly.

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
