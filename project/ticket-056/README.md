# Ticket 056: register-evaluate-compat-gate-in-dockuri-manifest-with-closed-outputschema

- **ID**: ticket-056
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-29

## Goal and scope

Register `proc://semcod-apifit/evaluate-compat-gate/v1` in `operations/dockuri.json` as the 6th pure read-only operation with a strictly closed Draft 2020-12 `outputSchema`, enabling automatic discovery in `cotutorial repo-registry`.

## Acceptance criteria

- [x] AC-01: `operations/dockuri.json` declares 6 pure read-only operations and `evaluate_compat_gate` validates live `pass`, `block`, and `hold_unknown` outputs while rejecting forged authority flags and extra fields.
- [x] AC-02: Full `proto/tests` suite passes.
- [x] AC-03: `wellman check` and `./project/governance-check.sh` report 0 errors.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose and raw command logs are not required delivery output.
