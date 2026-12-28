---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "atlas-r637-m01-l02-cotutorial-kernel-and-redup-qualification",
  "kind": "analysis",
  "version": 1,
  "title": "Atlas r6.37 M01 CoTutorial kernel and L02 reDUP consumer qualification",
  "status": "proposed",
  "owner": "semcod/apifit",
  "scope": "repository",
  "created": "2026-12-28",
  "updated": "2026-12-28",
  "review_after": "2027-03-28",
  "source_revision": "93313120d7f455570bf1a49d124da20d1b8cd216",
  "affected_repositories": [
    "semcod/apifit",
    "cotutorial/cotutorial",
    "semcod/redup",
    "semcod/gitev"
  ],
  "evidence": [
    "repo://docs/analysis/atlas-r637-m01-l02-cotutorial-kernel-and-redup-qualification.report.json",
    "repo://docs/analysis/atlas-r636-l07-cotutorial-standards-reuse.md",
    "https://github.com/cotutorial/cotutorial/pull/341",
    "https://github.com/cotutorial/cotutorial/pull/342",
    "https://github.com/cotutorial/cotutorial/pull/343"
  ]
}
---

# Atlas r6.37 M01 CoTutorial kernel and L02 reDUP consumer qualification

<!-- docs:section question -->
## Question
Do the rebuilt native Rust kernel and CLI in `cotutorial/cotutorial @ b9618fd` (`M01`) together with `reDUP 0.4.49` synthetic and `semcod/gitev` consumer scans (`L02` / `semcod/gitev/gv-01`) pass read-only qualification with zero false-clean regressions?

<!-- docs:section scope -->
## Scope
Strictly read-only qualification anchored to `semcod/apifit @ 93313120d7f455570bf1a49d124da20d1b8cd216` (`ap-01` in Atlas r6.37 `M01`), `cotutorial/cotutorial @ b9618fd`, `semcod/redup @ 2642c13` (`0.4.49`), and `semcod/gitev @ 8eb7803`.

**0 new canonical Atlas IDs created.** Zero services started, zero network mutations, zero foreign branches modified (`refs/heads/ticket/224-subactor-chat-evidence` preserved untouched), `execution_authority: false`, `auto_import: false`, production `HOLD`.

<!-- docs:section method -->
## Method
1. Verified `CoTutorial-review/SHA256SUMS` (`556` entries), Stage 3 acceptance tests (`43` tests), `Registry-v0.9.1-reference` (`22` tests), and live Python -> Node.js `v20.19.5` pipe exchange (zero archive writes).
2. Verified `cotutorial/cotutorial @ b9618fd` CLI (`--version`, `--help`) and `cotutorial.decision.detect_negation()` against the rebuilt `libcotutorial_kernel.so` (`rust=49240031db71`).
3. Recorded `GOV-WORK-START-001` blocker dependency for `cotutorial/cotutorial` ticket allocation (`refs/heads/ticket/224-subactor-chat-evidence`) without modifying foreign state or bypassing `wellmanifest_governance`.
4. Executed read-only `redup scan --format json` (`0.4.49`) on an isolated `tempfile.TemporaryDirectory()` synthetic fixture and on `semcod/gitev/semcod/gitev`.
5. Cross-checked `prototypowanie/fabless` `app/intake` + `tests/intake` diff between baked image `f13a9438` and `fbd38b0b`, plus latest `main` push CI runs.

<!-- docs:section evidence -->
## Evidence
Exact SHAs, digests, counts, and per-check verdicts are stored in [atlas-r637-m01-l02-cotutorial-kernel-and-redup-qualification.report.json](atlas-r637-m01-l02-cotutorial-kernel-and-redup-qualification.report.json).

<!-- docs:section facts -->
## Facts
- **`M01` CoTutorial (`cotutorial/cotutorial @ b9618fd`, PR `#341`/`#342`/`#343`):**
  - `CoTutorial-review/SHA256SUMS` (`556` entries): `0` checksum failures.
  - `test_registry_metadata test_registry_evidence test_evidence_acceptance`: **`Ran 43 tests in 0.165s OK (skipped=1)`** (`32/32` templates aligned by PR `#341`).
  - `Registry-v0.9.1-reference`: **`Ran 22 tests in 0.047s OK`**.
  - Live Python -> Node.js `v20.19.5` pipe exchange (zero archive writes): `1`/`1.0`/`1e0` -> `jsIntegerConstOne: true`, `schemaBefore: true`; `true` -> `jsIntegerConstOne: false`, `schemaBefore: false`.
  - CLI `--version`: `cotutorial 0.12.0 (source=0.12.0@b9618fd, sorust:source-dev abi=v1 rust=49240031db71)`; `--help` exposes **`32` subcommands**.
  - Rebuilt `libcotutorial_kernel.so` SHA-256: `49240031db71cb1a23ad2e839abbe1128bd83c483ac5f551a87359d06e2be37d` (Dec 28 20:50).
  - `cotutorial.decision.detect_negation()`: **`8/8` pass** (`nie sprawdzaj`, `don't read logs`, `do not list files`, `nie czytaj pliku`, `nie wyświetlaj haseł`, `never inspect secrets` -> `True`; `sprawdź logi`, `read the file` -> `False`).
  - Blocker recorded (`.subactor/recovery/atlas-r637-m01-docs-allocation-dependency.json`): `GOV-WORK-START-001` (`refs/heads/ticket/224-subactor-chat-evidence` unassigned local branch delta; already squash-merged as `22b33a3` `#285`, preserved untouched).
- **`L02` / `semcod/gitev/gv-01` (`reDUP 0.4.49`, `semcod/redup @ 2642c13` + `semcod/gitev @ 8eb7803`):**
  - Isolated synthetic fixture (`dup_a.py`, `dup_b.py`, `distinct.py`): `rc=0`, `files_scanned=3`, `scan_status="COMPLETE"`, `total_groups=1`, `type="exact"`, `similarity_score=1.0`, `total_saved_lines=6`, `scan_time_ms=11.9`.
  - Read-only `semcod/gitev/semcod/gitev` scan: `rc=0`, **`files_scanned=165`**, `scan_status="COMPLETE"`, `total_lines=13494`, `total_blocks=685`, `scan_time_ms=1557.6`, `total_groups=11` (`actionable_groups=10`, `review_groups=1`, `total_fragments=23`, `total_saved_lines=357`) — zero `files_scanned=0` false-clean regression.
- **Cross-check parity and green `main` push CI:**
  - `prototypowanie/fabless`: `git diff --stat f13a9438..fbd38b0b -- app/intake tests/intake` is **empty** (byte-identical intake code between baked `r612` image and `main`).
  - Green `main` push CI confirmed: `semcod/apifit` (`93313120`, `45df55e3`), `uritime/urireactor` (`bb46b374`), `prototypowanie/fabless` (`fbd38b0b`), `anonflow-com/anonflow-handoff` (`7dce7b80`).

<!-- docs:section hypotheses -->
## Hypotheses
The `reDUP 0.4.49` consumer scan confirms non-zero coverage (`165` files) and structured duplicate recommendations on `semcod/gitev` without needing changes to `reDUP`'s governance or detection gates; the rebuilt CoTutorial Rust kernel (`49240031db71`) preserves PL/EN negation detection directly inside Python CLI imports.

<!-- docs:section limitations -->
## Limitations
- Full `pytest` inside a governed `cotutorial/cotutorial` worktree remains blocked by `GOV-WORK-START-001` (`refs/heads/ticket/224-subactor-chat-evidence`) and primary-checkout `pytest` intentionally fails `GOV-PACKAGING-003` (no bypass used).
- Docker runtime execution, live MCP connections, remote services/DNS, and real LLM benchmarks remain `NOT_RUN`.
- `reDUP` findings on `semcod/gitev` are read-only observations; no automated refactoring was applied.

<!-- docs:section recommendations -->
## Recommendations
1. Reconcile the already-merged `refs/heads/ticket/224-subactor-chat-evidence` branch inside `cotutorial/cotutorial` through its owner/lifecycle workflow before running a governed full-checkout `pytest` ticket.
2. Keep `M01` live integrations, Docker execution, and production activation behind explicit owner gates (`HOLD`).
3. Treat `reDUP`'s `10` actionable groups in `semcod/gitev/semcod/gitev` strictly as advisory candidates requiring separate owner-scoped tickets.
