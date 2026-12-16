# Ticket 001: Match API contracts and translate messages between transports

- **ID**: ticket-001
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Created**: 2026-12-16

## Goal and scope

Match API contracts and translate messages between transports. See [the standard](../../docs/information/apifit.md).

## Acceptance criteria

- [x] AC-01: Normalize OpenAPI, MCP and WellManifest bindings, match operations and translate requests and responses with validated values.
- [x] AC-02: Block ambiguity, incompatible inputs and unknown effects. Exercise CLI and MCP locally and build an installable Python package.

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
| Estimated effort | 84 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->

SESSION_EXECUTION_AUTHORIZATION: explicit new-repository seed request; no product implementation before the real baseline.

## Verification

31 tests passed, including a real MCP client and server over stdio.
Ruff and Regix passed. Both distributions passed strict metadata checks.
Installed the wheel in isolation, compared the modules to source and ran
38 Koru operations with three bindings each against local handlers.
The GitHub repository is private. No PyPI release is part of this ticket.
