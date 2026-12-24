# Ticket 023: Add declarative dual-transport adapter parity check (AP-02)

- **ID**: ticket-023
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-24

## Goal and scope

Scope-Ecosystem `r5.2` task `semcod/apifit/ap-02` (P1): add declarative dual-transport
(`http` vs `uri`) adapter parity validation reusing `apifit.field_compare.compare_contracts`,
blocking production data from SLM and never triggering refactoring on uncertainty.

`SESSION_EXECUTION_AUTHORIZATION`: user requested continuing Scope-Ecosystem `r5.2`
execution on 2026-12-24.

## Acceptance criteria

- [x] AC-01: Compatible contracts return `parity_verified` with identical `http` and `uri` mapped outputs, `sent_to_slm: false`, and `refactoring_triggered: false`.
- [x] AC-02: Material mismatch returns `no_fit` without triggering refactoring; `production_pii` is rejected with `PermissionError`.
