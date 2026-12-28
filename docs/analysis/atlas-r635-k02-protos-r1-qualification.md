---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "atlas-r635-k02-protos-r1-qualification",
  "kind": "analysis",
  "version": 1,
  "title": "Atlas r6.35 K02 Protos R1 requiredness parity qualification",
  "status": "proposed",
  "owner": "semcod/apifit",
  "scope": "repository",
  "created": "2026-12-28",
  "updated": "2026-12-28",
  "review_after": "2027-03-28",
  "source_revision": "47a0e191040e1d310b3cce8f270de3e7f690082a",
  "affected_repositories": [
    "semcod/apifit"
  ],
  "evidence": [
    "repo://docs/analysis/atlas-r635-k02-protos-r1-qualification.report.json",
    "repo://proto/apifit/field_compare.py",
    "repo://docs/analysis/atlas-r634-j02-j03-qualification.md",
    "https://github.com/semcod/protos/pull/21"
  ]
}
---

# Atlas r6.35 K02 Protos R1 requiredness parity qualification

<!-- docs:section question -->
## Question
Does `semcod/protos @ 53958c7d` (PR `#21`, `ticket-006`) close the Atlas r6.35 `K02` `R1` residual (`required: true` vs `false`) with parity against `semcod/apifit @ 47a0e191`, without regressing `U1`–`U7`, `T1`, or `P1`?

<!-- docs:section scope -->
## Scope
Independent read-only cross-repository qualification anchored to `semcod/apifit @ 47a0e191040e1d310b3cce8f270de3e7f690082a` and `semcod/protos @ 53958c7d878f46992a43f3db23e1698c82e95eda`. Zero edits to `semcod/apifit` runtime code or `semcod/protos`; `execution_authority: false`, `auto_import: false`, production `HOLD`.

<!-- docs:section method -->
## Method
1. Read GitHub PR `#21` metadata for `semcod/protos` (`headRefOid`, `mergeCommit`, `mergedBy`, `reviews`, `statusCheckRollup`).
2. Ran the full `semcod/protos` test suite (`pytest -q`).
3. Executed a direct side-by-side synthetic matrix comparing `apifit.field_compare.compare_contracts()` and `semcod/protos` `scripts.legacy_bridge.diff_engine.diff_fields()` across `U1`–`U7`, `T1`, `P1`, `P1b`, `R1`/`R1b`, and `parse_proto()` proto3 presence handling.

<!-- docs:section evidence -->
## Evidence
All per-case outputs, exact revisions, PR `#21` metadata, and documented semantic differences are stored in [atlas-r635-k02-protos-r1-qualification.report.json](atlas-r635-k02-protos-r1-qualification.report.json).

<!-- docs:section facts -->
## Facts
- **`semcod/protos` PR `#21` (`53958c7d`, `manual-owner-override`)**: merged `2026-12-28T17:57:34Z` by `tom-sapletta-com` (`0` reviews; `onedev/local-verify: FAILURE` on head `fd1b1d78` prior to manual override). This is recorded distinctly as `manual-owner-override`, not `autonomous-validator-proof`.
- **`semcod/protos` tests**: `pytest -q` passed **`211 passed in 45.37s`** on `53958c7d` (up from `206` on `bbefa53`).
- **Direct cross-repo parity (`12/12` match)**: `U1_ms_vs_s`, `U2_explicit_vs_missing`, `U3_matching_unit`, `U4_blank_vs_none`, `U5_whitespace_unit_match`, `U6_missing_vs_explicit`, `U7_array_items_unit_mismatch`, `U7b_array_items_unit_match`, `T1_type_mismatch`, `P1_missing_required_field`, `R1_true_vs_false`, and `R1b_false_vs_true` produce identical compatibility verdicts across `semcod/apifit` (`mapped` / `no_fit`) and `semcod/protos` (`ERROR` count `0` vs `>0`).
- **Proto3 `optional` & implicit presence**: `parse_proto()` maps `optional string email = 1;` to `required=False` (producing `REQUIRED_MISMATCH` `ERROR` vs JSON Schema `required: ["email"]`) and bare `string id = 2;` to `required=None` (compatible by default; `REQUIRED_MISMATCH` `WARNING` with `check_proto3_presence=True`).
- **Related `K01` reference**: `semcod/redup` PR `#55` (`3a11c41f`) resolved `GOV-SYNC-001`; push CI run `52352713711` passed Python `3.10` and `3.13`.

<!-- docs:section hypotheses -->
## Hypotheses
Keeping `required=None` for bare proto3 implicit-presence fields preserves backwards compatibility with existing JSON Schema comparisons while catching explicit `optional` / `required: false` drift immediately.

<!-- docs:section limitations -->
## Limitations
- **Intentional `P1b` semantic difference (missing optional field)**: `apifit.compare_contracts()` marks a missing optional field as `source_only` with `material=False` (`decision="mapped"`), whereas `protos.diff_fields()` always emits `MISSING_IN_PROTO` `ERROR` (`readiness=0.5`).
- `semcod/protos` PR `#21` was merged via `manual-owner-override` while `onedev/local-verify` reported `FAILURE`; OneDev runner parity for `semcod/protos` remains separate from this code-level verification.
- No live consumer API calls were executed (`NOT_RUN`).

<!-- docs:section recommendations -->
## Recommendations
1. Keep `semcod/protos @ 53958c7d` and `semcod/apifit @ 47a0e191`; do not repeat `R1` or `ApiFit #33/#34/#35`.
2. Track `semcod/protos` OneDev executor failure (`onedev/local-verify`) separately from contract semantics.
3. Explicitly align consumers on `P1b` (missing optional fields) before enabling automated cross-repo gating.
