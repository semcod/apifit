# Ticket 007: Reduce ask startup cost and reject conflicting model and CLI declarations

- **ID**: ticket-007
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Created**: 2026-12-16

## Goal and scope

Keep the Python ask entry point lightweight for embedded Semcod routers. Validate effects and explicit model errors before accepting an operation.

SESSION_EXECUTION_AUTHORIZATION: user requested ApiFit as a dependency in Semcod ask pilots, testing and quality improvements.

## Acceptance criteria

- [x] AC-01: Load schema validation only on paths that use it, preserve registry behavior and verify startup costs.
- [x] AC-02: Reject a provider error even with a scored choice, and reject contradictory CLI effects. Document the pilot profile.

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
| Estimated effort | 114 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->

## Verification

- 167 tests passed in both the project environment and isolated OneDev worker.
- Three cold interpreter samples on this host gave median import plus preview times of 254.34 ms before and 31.13 ms after the change. These measurements do not establish an SLA.
- The pilot wheel passed the host tests for both consumers. The [embedded profile](../../docs/information/apifit.md) documents the contract and independence from the shell.
