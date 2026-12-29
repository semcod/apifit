# Ticket 047: Publish versioned criterion evidence PR-25.json for AP-02

- **ID**: ticket-047
- **Owner**: tom-sapletta-com
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-29

## Goal and scope

Publish versioned read-only criterion evidence `docs/evidence/PR-25.json` (`wellmanifest.urg/criterion-evidence-record/v1alpha1`) binding both `semcod/apifit/ap-02` `P01` criteria (`#primary:66c31ca9ba5a191c` and `#r611-residual:9679bc5b199a161f`) to merged PR #25 (`8b6cf723e29714f8ed310ac05a83f071bb0c2c6b`, `app/ifuri-validator-agent` review `PRR_kwDOWWCkic8AAAABhIBqLQ`), pinning `proto/apifit/declarative_adapter.py` SHA-256 without granting execution authority or formal acceptance (`production_gate: HOLD`).

## Acceptance criteria

- [x] AC-01: `docs/evidence/PR-25.json` passes strict duplicate-key JSON, SHA-256 pin, distinct verifier, and `HOLD` flag checks in `proto/tests/test_declarative_adapter.py`.
- [x] AC-02: Full `proto/tests` suite passes with zero failures.
- [x] AC-03: `./project/governance-check.sh` and `wellman check` pass with 0 errors.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.
