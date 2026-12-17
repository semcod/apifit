# Ticket 014: Reject credential values in scoped URLNI addresses

- **ID**: ticket-014
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-17

## Goal and scope

SESSION_EXECUTION_AUTHORIZATION covers the requested tests, fixes and protected
publication. Implementation harness is Codex. Qualification harness is
Cotutorial. Independent publication uses the local Validator and OneDev.

Enforce the address boundary described by [WellManifest Secrets](https://github.com/wellmanifest/secrets)
for scoped routing and share read bindings. The check covers credential markers
in address components, including percent-encoded URN content.

GitHub issue [semcod/apifit#17](https://github.com/semcod/apifit/issues/17).

## Acceptance criteria

- [x] AC-01. Reject recognized credential markers in scoped addresses and report
  only the diagnostic code. Continue to accept ordinary encoded resource names.

222 local tests passed. Cotutorial run
`run_apifit-urlni-credential-boundaries_7b2d499c` verified all 12 new regression
cases without dispatching a service request.
