---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "atlas-r634-j02-j03-qualification",
  "kind": "analysis",
  "version": 1,
  "title": "Atlas r6.34 J02 reDUP CI root cause and J03 ApiFit Protos parity verification",
  "status": "proposed",
  "owner": "semcod/apifit",
  "scope": "repository",
  "created": "2026-12-28",
  "updated": "2026-12-28",
  "review_after": "2027-03-28",
  "source_revision": "4d13e93ffc52068b8bd2b4208a78b5aa8e1a45d6",
  "affected_repositories": [
    "semcod/apifit"
  ],
  "evidence": [
    "repo://docs/analysis/atlas-r634-j02-j03-qualification.report.json",
    "repo://proto/apifit/field_compare.py",
    "repo://docs/analysis/atlas-r632-r04-unit-parity.md"
  ]
}
---

# Atlas r6.34 J02 reDUP CI root cause and J03 ApiFit Protos parity verification

<!-- docs:section question -->
## Question
What caused `semcod/redup` PR `#54` push `Locked tests` to fail on Python 3.10 and 3.13 (`J02`), and what is the current exact parity state across `semcod/apifit` (`#33`/`#34`) and `semcod/protos` (`#20`) including the open `R1` residual (`J03`)?

<!-- docs:section scope -->
## Scope
Read-only qualification anchored to `semcod/apifit @ 4d13e93ffc52068b8bd2b4208a78b5aa8e1a45d6`, `semcod/redup @ de17cb5a09035babb246a2bcf8836427ebe1d6f0`, and `semcod/protos @ bbefa537e6d2a4f6101b89fffa7980f22b7e4e0c`. Zero runtime code edits, zero lockfile edits, zero live API calls; production `HOLD`.

<!-- docs:section method -->
## Method
1. Inspected failed GitHub Actions logs for `semcod/redup` run `52319584889` (`Python 3.10` and `3.13`), checked PR `#54` merge actor/checks, and ran `pytest -p no:wellmanifest_governance -q --tb=short` locally.
2. Verified `semcod/apifit` full pytest suite and directly tested `U4`/`U6`/`U7` behavior on `4d13e93`.
3. Verified `semcod/protos` full pytest suite, `tests/test_diff_engine.py`, `diff_fields()` / `normalize_proto_ast()` source lines, and Validator preflight status.

<!-- docs:section evidence -->
## Evidence
Structured outputs, exact SHAs, run IDs, and line references are recorded in [atlas-r634-j02-j03-qualification.report.json](atlas-r634-j02-j03-qualification.report.json).

<!-- docs:section facts -->
## Facts
- **J02 (`semcod/redup #54`, `de17cb5`, `manual-owner-override`)**: PR checks passed `test (3.10)`, `test (3.13)`, `governance / enforce`, and `governance / remote lifecycle`, while `onedev/local-verify` failed. Both push `Locked tests` matrices (`run 52319584889`) failed **before test collection** in `wellmanifest_governance.py:173` (`pytest_sessionstart`) with `GOV-SYNC-001` (`base and changed lock are required` on `.governance/manifest.lock.json`, `.governance/package-manifest.json`), raising `GOV-PACKAGING-003` (exit `3`).
- **J02 independent app tests**: `pytest -p no:wellmanifest_governance` returned **`309 passed, 19 skipped in 20.91s`** — zero reporter/application failures in PR `#54`.
- **J03 (`semcod/apifit @ 4d13e93`)**: **`261 passed, 24 subtests passed in 3.63s`**, `GOV-PASS`. PR `#33` (`6b1fda6`, `ticket-032`) closed `U4` (`" ms "` vs `"ms"` -> `mapped`), `U6` (`"  "` vs missing -> `mapped`), and `U7` (array `items.unit` `ms` vs `s` -> `no_fit`, matching -> `mapped`). PR `#34` (`4d13e93`, `ticket-033`) added fail-closed P01 snapshot completeness checking.
- **J03 (`semcod/protos @ bbefa53`, PR `#20`, `manual-owner-override`)**: **`206 passed in 11.87s`** (`tests/test_diff_engine.py`: `9 passed`). `U1`, `U2`, `U4`, `U5`, `U6`, and `U7` are closed via `DiffKind.UNIT_MISMATCH`. Validator preflight remains `BLOCKED` (`LOCAL_EXECUTOR_EVIDENCE_REQUIRED`, required check `onedev/local-verify`).
- **J03 open residual `R1`**: `semcod/protos/scripts/legacy_bridge/diff_engine.py:17` declares `DiffKind.REQUIRED_MISMATCH`, but `diff_fields()` never compares `l_field.required != p_field.required`, so `required: true` vs `false` still returns `FIT` (`readiness=1.0`).

<!-- docs:section hypotheses -->
## Hypotheses
Separating governance lockfile preconditions from `pytest_sessionstart` (or completing the atomic lock adoption in `semcod/redup`) will turn push `Locked tests` green without touching PR `#54`'s reporter code. In `semcod/protos`, adding explicit `required` metadata handling to `normalize_proto_ast()` before enabling `REQUIRED_MISMATCH` avoids false positives on proto3 fields.

<!-- docs:section limitations -->
## Limitations
- `scripts/legacy_bridge/normalizer.py:105` hardcodes `required=True` in `normalize_proto_ast()`, so enabling `REQUIRED_MISMATCH` blindly breaks `tests/test_diff_engine.py::test_normalize_units_from_json_schema_and_proto_ast`.
- Live API calls, `semcod/redup` lockfile remediation, and `semcod/protos` semantic changes remain `NOT_RUN`.

<!-- docs:section recommendations -->
## Recommendations
1. **J02**: Do not revert or duplicate `reDUP #54`; open a scoped governance fix in `semcod/redup` resolving `GOV-SYNC-001` on push `Locked tests`.
2. **J03**: Keep `ApiFit #33/#34` and `Protos #20`; decide `normalize_proto_ast()` `required` semantics before implementing `DiffKind.REQUIRED_MISMATCH` in `semcod/protos`.
