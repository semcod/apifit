# Ticket 024: Harden AP-01 impact comparison and AP-02 validation, collision, allowlist, and codecs

- **ID**: ticket-024
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-27

## Goal and scope

Fix all 5 reproducible findings from `Scope-Ecosystem-Atlas-r6.11-full` (`walidacja/r611/apifit/README.md`, `probes.json`):
1. `field_compare.py` (`AP-01`): detect `effect_impact`, `price_impact`, and `format` drift as material differences requiring justification (otherwise `no_fit`).
2. `declarative_adapter.py` (`AP-02`): replace classification denylist with strict synthetic allowlist (`synthetic_neutral`, `synthetic`, `synthetic_fixture`).
3. `declarative_adapter.py` (`AP-02`): reuse `mapping.schema()` + `mapping.translate()` so missing required fields, wrong types, undeclared fields, and target-key collisions fail closed (`status: "invalid_fixture"`, `parity: False`).
4. `declarative_adapter.py` (`AP-02`): round-trip mapped outputs through two distinct codecs (UTF-8 JSON bytes for HTTP vs typed percent-encoded query string for URI) and re-validate both decoded outputs against `target_schema`.

## Acceptance criteria

- [x] AC-01: `python3 -m unittest proto/tests/test_field_compare.py proto/tests/test_declarative_adapter.py -v` passes all 6 tests covering all 5 `r6.11` probes.
- [x] AC-02: `./project/governance-check.sh --base origin/main --no-cache` exits 0.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.
