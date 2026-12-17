# Ticket 013: Verify share read offers against the scoped operation registry

- **ID**: ticket-013
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-17

## Goal and scope

SESSION_EXECUTION_AUTHORIZATION covers the requested continuation, tests, fixes
and independent publication. Implementation harness is Codex. The prototype
verification harness is Cotutorial.

Bind explicit read offers from [URLNI issue 3](https://github.com/wellmanifest/urlni/issues/3)
against the host registry and supplied scope. Leave authentication and grant
evaluation with the authority and executor.

GitHub issue [semcod/apifit#15](https://github.com/semcod/apifit/issues/15).

## Acceptance criteria

- [x] AC-01: Resolve each offered read to one exact address and fail closed as
  a batch when an operation is missing, duplicated, mismatched or writable.

210 local tests passed. Cotutorial run `run_share-read-registry-qualification_08e68571`
validated the synthetic URLNI share and matched the GPU inventory read to the host registry.
