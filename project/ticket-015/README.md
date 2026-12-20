# Ticket 015: Provide shared context bound CLI previews

- **ID**: ticket-015
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-20

## Goal and scope

SESSION_EXECUTION_AUTHORIZATION under the user request to execute the sequential ApiFit and WellManifest NL programme, GitEv PLF-014, ApiFit PLF-001. Provide an additive Python adapter for context-bound, typed read and proposal CLI previews. Reuse the existing ApiFit matcher, preserve effect rules and keep context values outside the prompt.

## Acceptance criteria

- [x] AC-01: Bind explicit context options only from the selected operation, preserving argument boundaries.
- [x] AC-02: Reject missing, unknown, conflicting or ill-typed context, and all non-read operations.
- [x] AC-03: Verify compatibility with existing ApiFit and scoped preview tests.

## Verification and consumer contract

71 focused tests and all 237 ApiFit tests passed. A real GitEv profile selected the active tasks operation and bound a separately supplied project path. Consumers may add `x-apifit-context` declarations to a trusted endpoint registry and call `apifit.context.ask_context(prompt, registry, context)`; each declaration supplies name, flag, scalar type and required boolean. The result remains an inert `apifit/ask/v1` preview.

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
