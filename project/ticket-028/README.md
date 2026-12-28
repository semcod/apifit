# Ticket 028: Atlas r6.30 P01 and P02 Projan Diagit and ApiFit Protos pilot report

- **ID**: ticket-028
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-28

## Goal and scope

Publish the read-only Atlas r6.30 P01 + P02 pilot report (`docs/analysis/atlas-r630-p01-p02-pilot.md` and `docs/analysis/atlas-r630-p01-p02-pilot.report.json`) documenting two historical Projan/Code2LLM snapshots, Diagit completeness boundaries, and a 6-case ApiFit + Protos contract parity matrix (`FIT / NO-FIT / UNKNOWN`), without modifying runtime code.

## Acceptance criteria

- [x] AC-01: P01 snapshot diff, completeness checks, and P02 6-case `ApiFit` + `Protos` parity matrix are recorded with exact SHAs and `NOT_RUN` disclosures.
- [x] AC-02: `docs/README.md` indexes the analysis deliverable, `wellmanifest/docs` reports zero findings on the new document, and `project/governance-check.sh` passes.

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
