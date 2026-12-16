# Ticket 006: Choose bounded data preparation operations with local D1 by default

- **ID**: ticket-006
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Created**: 2026-12-16

## Goal and scope

Parse limited UTF-8 records locally. Ask the loopback System One endpoint to select one compatible operation or reject. Verify its answer before transforming records. Keep ask, fit and MCP offline.

SESSION_EXECUTION_AUTHORIZATION: user requested bounded D1 decisions and WellManifest docs, logs and report.

## Acceptance criteria

- [x] AC-01: Expose the bounded catalog, require local d1:2b by default for preparation and allow one explicit offline operation.
- [x] AC-02: Test privacy boundaries, conversions and refusals, verify the documentation, log events and assessment manifest.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 72/100 |
| Complexity | L |
| Estimated effort | 123 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->

## Verification

The source revision passed 157 tests locally and in the isolated worker.
Nine live D1 decisions matched the manual results for synthetic records.
The Docs checker accepted the index and guide. Logs validated both event
chains. Report conformance passed with local artifacts verified. The
manifest describes local checks only. The evidence hashes identify
retained logs and do not claim independent publication.
