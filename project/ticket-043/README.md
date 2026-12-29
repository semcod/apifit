# Ticket 043: Implement capability adapters and transport feature discovery (API-011)

- **ID**: ticket-043
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-29

## Goal and scope

Implement `API-011` (`Refs #22`): pure zero-I/O capability adapter descriptors,
strict UUID/characteristic/property (`read`/`write`/`notify`), HOGP, UAC/USB,
and REST route validation with explicit rejection of vendor-name heuristics,
deterministic transport feature discovery, uniform error/status translation, and
cross-transport equivalent typed result routing.

Depends on `proto/apifit/local_rpc.py` (`API-010`, PR `#40`).

## Acceptance criteria

- [x] AC-01: `ruff check` passes cleanly on the new module and test file.
- [x] AC-02: Targeted `proto/tests/test_capability_adapters.py` contract tests pass.
- [x] AC-03: Full `pytest -q` suite passes with zero regressions.
- [x] AC-04: `project/governance-check.sh` and `wellman check` pass.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 48/100 |
| Complexity | M |
| Estimated effort | 44 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
