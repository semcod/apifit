---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "atlas-r630-p01-p02-pilot",
  "kind": "analysis",
  "version": 1,
  "title": "Atlas r6.30 P01 and P02: Projan/Diagit historical snapshots and ApiFit/Protos contract parity",
  "status": "proposed",
  "owner": "semcod/apifit",
  "scope": "repository",
  "created": "2026-12-28",
  "updated": "2026-12-28",
  "review_after": "2027-03-28",
  "source_revision": "f614f09e61031b012fab5a6dc5cb253944fdf2eb",
  "affected_repositories": [
    "semcod/apifit"
  ],
  "evidence": [
    "repo://docs/analysis/atlas-r630-p01-p02-pilot.report.json",
    "repo://proto/apifit/field_compare.py",
    "repo://proto/apifit/engine.py"
  ]
}
---

# Atlas r6.30 P01 and P02: Projan/Diagit snapshots and ApiFit/Protos parity

<!-- docs:section question -->
## Question
Can existing local Projan/Code2LLM/Diagit artifacts and `semcod/apifit` + `semcod/protos` contracts support a read-only URIReflect pilot without writing a new analyzer or weakening `FIT / NO-FIT / UNKNOWN` boundaries?

<!-- docs:section scope -->
## Scope
Read-only local pilot covering Atlas r6.30 `P01` (`semcod/projan`, `semcod/code2llm`, `semcod/diagit` on two historical snapshots of `urirun-connectors/urirun-connector-twin`) and `P02` (`semcod/apifit 0.4.1 @ f614f09` + `semcod/protos 0.1.26 @ 3cad708` on a 6-case synthetic contract suite). Zero source mutations, zero Planfile imports, production `HOLD`.

<!-- docs:section method -->
## Method
1. Verified local Projan output filenames directly in `semcod/projan/project_analysis.py`.
2. Diffed two historical commits (`9016e498` -> `6b0ae382`) of `urirun-connector-twin/project/*.toon.yaml` (digests, modules, functions, moved-function hypotheses, duplication completeness, license) and inspected local Diagit audit completeness.
3. Ran `semcod/apifit` existing pytest suite (`250 passed, 19 subtests passed`) and executed 6 synthetic contract parity cases across `apifit.field_compare.compare_contracts()` and `semcod/protos` `diff_fields()`.

<!-- docs:section evidence -->
## Evidence
Full structured digests, snapshot metrics, and 6-case outputs are recorded in [atlas-r630-p01-p02-pilot.report.json](atlas-r630-p01-p02-pilot.report.json).

<!-- docs:section facts -->
## Facts
- **P01 exact Projan filenames**: local `project_analysis.py` emits `map.toon.yaml`, `analysis.toon.yaml`, `duplication.toon.yaml`, `project.toon.yaml`, `evolution.toon.yaml`, and `calls.toon.yaml` (resolving README `analysis.toon` ambiguity without adding aliases).
- **P01 snapshot diff (`9016e498` -> `6b0ae382`)**: modules `18 -> 22` (`+5`, `-1`), functions `253 -> 292` (`+48`, `-9`), with 2 moved-function hypotheses (`_extract_chrome_info`, `select_best_session` from `session.py` to `browser.py`, not automatic extraction).
- **P01 completeness traps**: (1) `map.toon.yaml` (`22f/5197L/292 func`) includes tests while `project.toon.yaml` (`9f/3618L/104 func`) excludes them; (2) `duplication.toon.yaml` reports `dup_groups: 0` with `files_scanned: 0` in both commits (`UNKNOWN/INCOMPLETE`, not clean); (3) local `diagit-audit.json` is `incomplete: true` (`107/1025`, `status: cancelled`).
- **P02 contract parity (`6` synthetic cases)**:
  - Equivalent aliased fields (`C1`) and missing required field (`C2`): both `apifit` and `protos` agree (`FIT` / `NO-FIT`).
  - Unit mismatch `ms` vs `s` (`C3`): `apifit` returns `no_fit`; **`protos` `diff_fields()` returns `readiness=1.0` (blind to units)**.
  - Error-set and write-effect mismatch (`C4`): `apifit` returns `no_fit` (`unjustified_material_count=2`).
  - Scope/privacy/version/transport conflict (`C5`) and omitted provenance (`C6`): **`apifit.compare_contracts()` ignores top-level envelope fields and returns `mapped`**, requiring a fail-closed gate to emit `NO-FIT` (`C5`) and `UNKNOWN` (`C6`).

<!-- docs:section hypotheses -->
## Hypotheses
Adding a thin fail-closed completeness and envelope checker (`files_scanned > 0`, `diagit.incomplete == false`, required `version/transport/scope/privacy/source`) around `apifit.compare_contracts()` closes every observed P01/P02 gap without rewriting existing libraries.

<!-- docs:section limitations -->
## Limitations
- Paired org-level Diagit snapshot for `urirun-connectors` is `NOT_RUN`; `urirun-connector-twin` lacks a `LICENSE` file.
- Three r6.30 portfolio repos (`subactor/priority`, `subactor/autonomy`, `uritime/urireflect`) are absent locally (`34/37` present).

<!-- docs:section recommendations -->
## Recommendations
1. **No-change variant**: keep `apifit 0.4.1`, `protos 0.1.26`, and `projan` unchanged for field/unit/error checks while gating completeness and scope/privacy manually.
2. **Reuse alternative**: scope a small follow-up ticket in `semcod/apifit` adding fail-closed `version/transport/scope/privacy/source` checks (`NO-FIT`/`UNKNOWN`) to `compare_contracts()` and require `files_scanned > 0` before trusting Projan duplication snapshots.
