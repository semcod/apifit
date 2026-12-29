# Ticket 045: Add read-only DockURI catalog manifest for ApiFit contract verifiers

- **ID**: ticket-045
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-29

## Goal and scope

Add `operations/dockuri.json` (`wellmanifest.dockuri/manifest/v1`,
`catalog_only_no_execution_grant`, `grants_execution_authority: false`)
declaring 5 pure ApiFit contract-verifier operations (`validate_frontend_manifest`,
`verify_frontend_fixture`, `compare_contracts`, `check_duplication_snapshot`,
`check_snapshot_completeness`) plus zero-skip tests in
`proto/tests/test_dockuri_manifest.py`.

## Acceptance criteria

- [x] AC-01: `operations/dockuri.json` declares 5 unique closed pure operations with `grants_execution_authority: false`.
- [x] AC-02: `proto/tests/test_dockuri_manifest.py` verifies strict JSON, secret-freedom, parameter-name parity, callable resolution, and smoke invocation.
- [x] AC-03: `ruff check`, targeted `pytest`, and `./project/governance-check.sh` pass cleanly.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.
