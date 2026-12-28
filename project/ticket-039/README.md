# Ticket 039: Implement unified local RPC contract with correlation (API-010)

- **ID**: ticket-039
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-28

## Goal and scope

Implement the versioned local RPC contract with correlation (`API-010`, Refs `#21`)
in `proto/apifit/local_rpc.py` with comprehensive deterministic contract tests in
`proto/tests/test_local_rpc.py`.

Zero network, USB, or BLE I/O is performed; all allowlisted transport adapters
(`rest`, `web_serial`, `ble_gatt`) are pure framing/encoding codecs and every
boundary fails closed via `apifit.mapping.Incompatible`.

## Deliverables

- `proto/apifit/local_rpc.py`
- `proto/tests/test_local_rpc.py`

## Acceptance criteria

- [x] AC-01: Versioned `Request`/`Response` schemas fail closed on invalid fields, allowlists, permissions, raw credential markers in `grant`, and wire length bounds.
- [x] AC-02: Explicit transport allowlist covers `rest`, `web_serial`, and `ble_gatt` with correlation header checks, split-frame reassembly, and corruption rejection.
- [x] AC-03: `LocalRpcSession` handles delayed/out-of-order replies, duplicate reply dedupe/conflict, idempotency replay/conflict, wrong receiver rejection, timeout expiration, cancellation, and reconnect recovery.
- [x] AC-04: `ruff`, full `pytest` suite, `./project/governance-check.sh`, and `wellman check` pass with 0 errors.

## Verification

- `ruff check proto/apifit/local_rpc.py proto/tests/test_local_rpc.py`
- `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -q`
- `./project/governance-check.sh`
- `wellman check`

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 48/100 |
| Complexity | M |
| Estimated effort | 44 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
