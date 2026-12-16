# Ticket 003: Match complete Koru contracts and recognize shared HTTP requests offline

- **ID**: ticket-003
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Created**: 2026-12-16

## Goal and scope

Use the full Koru schema and the actual HTTP request format for offline adaptation.

SESSION_EXECUTION_AUTHORIZATION: continue apifit integration, validation and review.

## Acceptance criteria

- [x] AC-01: Recognize complete Koru snapshots and round trip the shared HTTP route, process URI and MCP requests.
- [x] AC-02: Reject inconsistent schema projections, effects or routes and validate the installed package against real Koru contracts.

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
| Estimated effort | 94 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->

## Verification

All 55 tests passed locally and in the isolated worker image. Ruff and
Regix passed. Both distributions passed strict metadata checks. The wheel
matched all source modules. Python 3.13 exercised the isolated CLI and MCP
server. A Python 3.12 Koru host with the wheel installed served the real
schema on loopback. All 38 evidence messages completed the URI to HTTP to
MCP to URI round trip with equal results and no analyzer invocation.
