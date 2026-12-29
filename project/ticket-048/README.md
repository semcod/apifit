# Ticket 048: Pin AP-01 and AP-02 evidence to source merges

- **ID**: ticket-048
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Created**: 2026-12-29

## Goal and scope

Correct the fixture digests for AP-01 and AP-02 against the original merges of #33 and #25. Keep the separate working-file checks for later revisions.

SESSION_EXECUTION_AUTHORIZATION — the owner requested repair of the reviewed Atlas r6.57 findings. Preserve evidence identity, verifier, status and production hold.

## Acceptance criteria

- [x] AC-01 Verify the exact fixture set and SHA-256 values using the source merge.
- [x] AC-02 Reject changed historical digests and preserve the criterion identity and authority boundary.
- [x] AC-03 Run the relevant tests and the local governance gate.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 64/100 |
| Complexity | L |
| Estimated effort | 71 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
