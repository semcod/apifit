# Ticket 010: Adapt verified UriBus discovery contracts without executing operations

- **ID**: ticket-010
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Created**: 2026-12-16

## Goal and scope

PLF-030 requests an additive UriBus adapter in ApiFit. The locked CoTutorial decision entry points are a separate integration slice.

## Acceptance criteria

- [x] AC-01: Fit an exact UriBus read binding from the URTLog discovery snapshot and preserve expiry, digest and version in the preview.
- [x] AC-02: Reject expired, tampered, replayed and disallowed catalog entries through the established API and CLI.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 68/100 |
| Complexity | L |
| Estimated effort | 98 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
