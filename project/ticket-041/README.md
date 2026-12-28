# Ticket 041: Atlas r6.39 O01 cross-repo ApiFit, CoTutorial closure_cli and URIBus parity qualification

- **ID**: ticket-041
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-28

## Goal and scope

Read-only Atlas r6.39 **`O01`** cross-repo contract and CLI parity qualification
anchored in `semcod/apifit @ bab20dbb4bd8b8bb9873f71860882f0d1430857c` (`ap-01`,
`ap-02`) verifying:
- `semcod/apifit @ bab20db` (after `PR #40`, `PR #41`)
- `cotutorial/cotutorial @ bafc5b70571e6d7090b6b4870f01b3d83843a314` (after `PR #351`, `PR #352`, `PR #353`, `cotutorial.closure_cli`)
- `uritime/uribus @ f2ecb5d7288c9a3cc3f78ae9179edca2945c774c` (after `PR #59`, `parse_float=Decimal`)

Scope is strictly restricted to:
- `docs/analysis/atlas-r639-o01-apifit-cotutorial-uribus-parity.md`
- `docs/analysis/atlas-r639-o01-apifit-cotutorial-uribus-parity.report.json`
- `project/ticket-041/`

Zero product code, tests, or foreign repositories are modified.

## Acceptance criteria

- [x] AC-01: `semcod/apifit @ bab20db` `proto/tests/` passes `277 passed, 37 subtests passed in 8.15s` (`GOV-PASS`).
- [x] AC-02: `cotutorial/cotutorial @ bafc5b7` `cotutorial.closure_cli run-b5` returns `12/12 matched` (`deterministicMatchRate: 1.0`, `executionAuthority: false`, `acceptanceGranted: false`, `productionGate: HOLD`) and `test_closure_cli.py` + `B2–B5` pass `Ran 24 tests in 2.203s OK`.
- [x] AC-03: `uritime/uribus @ f2ecb5d` `pytest` passes `190 passed, 8 skipped, 39 subtests passed in 24.81s` (`GOV-PASS`), and raw 28-digit `parse_float=Decimal` precision is confirmed (`0.1 + 0.2 == Decimal("0.3")`, `1234567890.123456789012345678` exact).
- [x] AC-04: Cross-repo differential parity probe (`apifit` vs `cotutorial`) achieves `7/7 agreed (all_agreed: true)` plus `duplicate_key` rejection.
- [x] AC-05: `cotutorial#348` (`tom-sapletta-com`) is recorded distinctly as `manual-owner-override`, separate from `autonomous-validator-proof`. Zero machine-local absolute paths; `wellman check` and `./project/governance-check.sh` pass with 0 errors.

## Authorization & gates

- `SESSION_EXECUTION_AUTHORIZATION`: owner-authorized continuation of Atlas r6.39 `O01` read-only qualification in `semcod/apifit`.
- `canonical_atlas_ids_created`: `0`
- `execution_authority`: `false`
- `acceptance_granted`: `false`
- `auto_import`: `false`
- `production_gate`: `HOLD`

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.
