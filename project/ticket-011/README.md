# Ticket 011: Expose a bounded D1 read-operation selector

- **ID**: ticket-011
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Created**: 2026-12-16

## Goal and scope

PLF-014, shared ApiFit decision dependency for CoTutorial, Planfile and Diagit.
SESSION_EXECUTION_AUTHORIZATION: the operator requested continued adoption of
ApiFit and the local d1:2b decision model for bounded operations. Centralize
the selection contract while retaining caller-owned authority, privacy checks
and operation arguments. The helper uses the existing local D1 transport and
returns a validated identifier. Future callers own their integration changes.

## Acceptance criteria

- [x] AC-01: Accept one admitted ID through the existing D1 verifier or refuse the choice.
- [x] AC-02: Bound the input vocabulary and request, expose no operation execution,
      and retain the established conversion and planning behavior.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 56/100 |
| Complexity | L |
| Estimated effort | 61 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
