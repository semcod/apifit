# Ticket 049: Tighten DockURI outputSchema for compare_contracts and snapshot completeness checks

- **ID**: ticket-049
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-29

## Goal and scope

Tighten the generic `outputSchema: {"type": "object"}` declarations in `operations/dockuri.json` for `compare_contracts`, `check_duplication_snapshot`, and `check_snapshot_completeness` to closed JSON Schemas (`additionalProperties: false`) matching the live pure return shapes, pinning `auto_apply_allowed: false` and `grants_execution_authority: false` constants.

All 5 URIs, `inputSchema`s, `runtimeRef`s, and `effects: ["pure"]` remain unchanged. Add `jsonschema.Draft202012Validator` conformance and negative authority-escalation tests in `proto/tests/test_dockuri_manifest.py`.

## Acceptance criteria

- [x] AC-01: Closed `outputSchema` declared for `compare_contracts`, `check_duplication_snapshot`, and `check_snapshot_completeness` in `operations/dockuri.json`.
- [x] AC-02: Live decision outputs across all statuses validate with zero schema errors and reject forged `auto_apply_allowed: true`, `grants_execution_authority: true`, invalid decision enums, and extra keys.
- [x] AC-03: Full test suite, `./project/governance-check.sh`, and `wellman check` executed cleanly.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 56/100 |
| Complexity | M |
| Estimated effort | 58 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
