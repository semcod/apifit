# Ticket 012: Route scoped discovery across REST MCP URI and CLI

- **ID**: ticket-012
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-17

## Goal and scope

SESSION_EXECUTION_AUTHORIZATION: the repository operator requested execution
of the scoped transport refactoring, tickets where needed, and a summary.
Harness: Codex. Operational verification harness: Cotutorial.
GitHub issue: [semcod/apifit#12](https://github.com/semcod/apifit/issues/12).

Implement scoped discovery and read request preparation over native service
contracts in [the scoped routing documentation](../../docs/information/scoped-routing.md).

## Acceptance criteria

- [x] AC-01: Resolve the exact scoped address and validate typed inputs.
- [x] AC-02: Verify supported and absent transport bindings for the three-service pilot.

The local suite passed 204 tests. Cotutorial recorded a completed run with
three read probes. Cross-repository reporting follows
[subactor/docs#257](https://github.com/subactor/docs/issues/257).

Continuation authorized in the same session. The pilot merged in #13.
The remaining change binds the CLI subprocess to the source root and records
local grant and lease checks from the current main base.
