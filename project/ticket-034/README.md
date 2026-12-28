# Ticket 034: Atlas r6.34 J02 reDUP CI root cause and J03 ApiFit Protos parity verification

- **ID**: ticket-034
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-28

## Goal and scope

Publish the read-only Atlas r6.34 `J02` + `J03` qualification report (`docs/analysis/atlas-r634-j02-j03-qualification.md` and `docs/analysis/atlas-r634-j02-j03-qualification.report.json`) documenting the exact `reDUP #54` push `Locked tests` root cause (`GOV-SYNC-001` in `pytest_sessionstart` vs `309 passed, 19 skipped` app tests) and verified `ApiFit #33/#34` + `Protos #20` parity (`U4/U6/U7` closed, `R1` residual and `normalize_proto_ast` constraint).

## Acceptance criteria

- [x] AC-01: `J02` `reDUP #54` failed push-CI run `52319584889` root cause (`GOV-SYNC-001` / `GOV-PACKAGING-003`) is separated from verified application tests (`309 passed, 19 skipped`).
- [x] AC-02: `J03` `ApiFit @ 4d13e93` (`261 passed, 24 subtests`), `Protos @ bbefa53` (`206 passed`), closed `U1/U2/U4/U5/U6/U7`, open `R1` residual, and `normalize_proto_ast()` pitfall are recorded with exact SHAs.
- [x] AC-03: `docs/README.md` indexes the deliverable, `wellmanifest/docs check.py` reports zero findings on the new document, and `project/governance-check.sh` passes cleanly.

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
| Estimated effort | 50 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
