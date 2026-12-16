# Ticket 008: Document and verify ApiFit previews in Planfile and Diagit

- **ID**: ticket-008
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Created**: 2026-12-16

## Goal and scope

Document private wheel use and compare installed read previews against expected arguments for Planfile and Diagit.

SESSION_EXECUTION_AUTHORIZATION: user requested further Semcod pilots, testing and documentation under WellManifest.

## Acceptance criteria

- [x] AC-01: Check Polish and English command previews, refusal behavior and compatibility of the installed private wheel.
- [x] AC-02: Deliver indexed analysis with evidence digests and validate the documentation and report contracts.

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

## Verification

The source suite passed all 167 tests. Installed Python entry points returned 20 expected previews and rejected eight invalid or cross-tool inputs. See the [indexed analysis](../../docs/analysis/ask-pilots.md) and its machine-readable report. Both WellManifest Docs completion and local Report conformance passed.
