# Ticket 058: Measure ApiFit between two real versions of the intake contract

- **ID**: ticket-058
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-30

## Goal and scope

Check with real contract versions whether ApiFit keeps all data between compatible versions and older field names, and reports every difference. ApiFit code does not change.

## Acceptance criteria

- [x] AC-01: The repeatable check reports lossless, renamed and held documents. See `docs/analysis/contract-version-adaptation.md`.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 52/100 |
| Complexity | M |
| Estimated effort | 53 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
