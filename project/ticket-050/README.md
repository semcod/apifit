# Ticket 050: tighten frontend manifest and fixture outputSchema in operations/dockuri.json

- **ID**: ticket-050
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Created**: 2026-12-29
- **Authorization**: SESSION_EXECUTION_AUTHORIZATION

## Goal and scope

Tighten the remaining two bare `{"type": "object"}` `outputSchema` blocks (`validate_frontend_manifest` and `verify_frontend_fixture`) in `operations/dockuri.json` to reach 5/5 strict fail-closed Draft 2020-12 `outputSchema` coverage, and verify both live results and authority-escalation negative cases in `proto/tests/test_dockuri_manifest.py`.

Leaves `compare_contracts`, `check_duplication_snapshot`, `check_snapshot_completeness`, all `proto/apifit/*.py` runtime modules, and `docs/evidence/PR-*.json` untouched.

## Acceptance criteria

- [x] AC-01: All 5/5 operations in `operations/dockuri.json` declare closed (`additionalProperties: false`) Draft 2020-12 `outputSchema` contracts preserving non-authority constants (`execution_authority: false`, `acceptance_granted: false`, `production_gate: "HOLD"`).
- [x] AC-02: `proto/tests/test_dockuri_manifest.py` validates live `validate_frontend_manifest` and `verify_frontend_fixture` (`verified` and `rejected`) outputs and rejects authority-escalation mutations; full `proto/tests` pytest suite passes.
- [x] AC-03: `wellman check` reports 0 errors and `./project/governance-check.sh` reports `GOV-PASS`.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.
