# Ticket 057: support-fail-closed-oneof-traversal-in-apifit-mapping

- **ID**: ticket-057
- **Owner**: agent:antigravity
- **Status**: IN_PROGRESS
- **Workflow state**: VALIDATION
- **Created**: 2026-12-29

## Goal and scope

Support fail-closed JSON Schema `oneOf` traversal in `proto/apifit/mapping.py` so advisory `x-apifit-key` alias translation handles `oneOf`-typed fields (`scope`, `goal`, `successCriteria`) as surfaced in `wellmanifest/autonomy#56`, without weakening validation or mapping permissions, effects, evidence freshness, or acceptance.

## Acceptance criteria

- [x] AC-01: `proto/apifit/mapping.py` traverses `oneOf` on source, target, or both sides fail-closed (rejects ambiguous source/target branches with `ambiguous_oneof`, type-incompatible targets with `incompatible_oneof`, sibling `properties`/`items` with `unsupported_shape`, and preserves crisp `unmapped_field`/`ambiguous_field`/`missing_field`/`incompatible_semantics` codes).
- [x] AC-02: `proto/tests/test_oneof_mapping.py` passes with 0 skips covering autonomy-intake-style `oneOf` (`scope`, `goal`, `successCriteria`), `x-apifit-key` renames, round-trip losslessness, conflicting IDs, `forbidenPaths` typo rejection, ambiguity, and semantic mismatch.
- [x] AC-03: Full `proto/tests` suite, `ruff check`, `wellman check`, `./project/governance-check.sh`, and `cotutorial repo-registry` pass cleanly.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose and raw command logs are not required delivery output.
