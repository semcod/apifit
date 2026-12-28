---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "atlas-r636-l07-cotutorial-standards-reuse",
  "kind": "analysis",
  "version": 1,
  "title": "Atlas r6.36 L07 CoTutorial standards reuse synthetic qualification",
  "status": "proposed",
  "owner": "semcod/apifit",
  "scope": "repository",
  "created": "2026-12-28",
  "updated": "2026-12-28",
  "review_after": "2027-03-28",
  "source_revision": "45df55e316dbd8d4ce3e918f625c42b24bf551df",
  "affected_repositories": [
    "semcod/apifit"
  ],
  "evidence": [
    "repo://docs/analysis/atlas-r636-l07-cotutorial-standards-reuse.report.json",
    "repo://docs/analysis/atlas-r635-k02-protos-r1-qualification.md",
    "https://github.com/cotutorial/cotutorial/pull/341"
  ]
}
---

# Atlas r6.36 L07 CoTutorial standards reuse synthetic qualification

<!-- docs:section question -->
## Question
Can CoTutorial reuse the six existing local declaration and contract standards (`wellmanifest/registry`, `dockuri/procache`, `wellmanifest/loop`, `markpact/markpact`, `pactown-com/pactown`, `semcod/redeploy`) on synthetic data without building a second registry or execution engine (`L07`)?

<!-- docs:section scope -->
## Scope
Strictly synthetic, offline, read-only qualification anchored to `semcod/apifit @ 45df55e316dbd8d4ce3e918f625c42b24bf551df` and the six pinned local repositories. Zero services started, zero deployments, zero SSH/DNS/network calls, zero secrets accessed; `execution_authority: false`, `auto_import: false`, production `HOLD`.

<!-- docs:section method -->
## Method
1. Pinned exact HEAD SHAs and `VERSION` values for all six repositories.
2. Exercised each repository's declaration/validation/cache/parser API inside isolated `tempfile.TemporaryDirectory()` workspaces with deterministic synthetic fixtures and fake clocks (zero `run`/`apply`/`deploy` invocation).
3. Cross-referenced `cotutorial/cotutorial` PR `#341` (`2a54b68`, `L01`, `32/32` tutorial generation templates valid).

<!-- docs:section evidence -->
## Evidence
Exact SHAs, API names, negative-validation outputs, and per-standard verdicts are stored in [atlas-r636-l07-cotutorial-standards-reuse.report.json](atlas-r636-l07-cotutorial-standards-reuse.report.json).

<!-- docs:section facts -->
## Facts
- **`6/6` standards passed synthetic non-executing qualification**:
  - **`wellmanifest/registry` `0.3.0` (`7a37547b`)**: `3/3` JSON schemas valid; `wellmanifest_registry.cli build` deterministically split `menu.json` (`2` entries, e.g. `proc://fabless/supplier/compare/v1`) from `gated.json` (`2` entries, e.g. `proc://fabless/supplier/order-proposal/v1`) with `rc=0`.
  - **`dockuri/procache` `0.2.1` (`71d45ba6`)**: `SQLiteResponseCache` confirmed `PRAGMA journal_mode="wal"`, exact payload hit inside TTL (`1030s < 1060s`) preserving `source_observed_at`, and `None` after TTL (`1061s`).
  - **`wellmanifest/loop` (`808b04c6`)**: `standard/conformance.py` passed (`bindings=9`, `scenarios=7`, `profile=cotutorial-ecosystem-unbounded-loop`, `rc=0`) and rejected an incomplete manifest with `15` errors including `LOOP-INV-001`.
  - **`markpact/markpact` `0.1.42` (`daa6d241`)**: `parse_blocks()` extracted `["deps", "file", "run"]` (`path="app.py"`) without executing `markpact:run`.
  - **`pactown-com/pactown` `0.1.173` (`c77612a8`)**: `load_config()` parsed `synth-ecosystem` (`services=["api"]`) without starting services or sandboxes.
  - **`semcod/redeploy` `0.2.81` (`8b6b6c95`)**: `parse_docker_ps()` parsed synthetic container output (`1` row) without SSH or apply actions; `load_migration_spec()` accepts `.yaml`, `.yml`, and `.md` (`markpact:config`/`markpact:steps`).
- **Related `L01`**: `cotutorial/cotutorial` PR `#341` (`2a54b68`, `autonomous-validator-proof`) aligned `build_tutorial_json_schema()` so all `32/32` templates pass validation.

<!-- docs:section hypotheses -->
## Hypotheses
Composing these six existing standards directly as CoTutorial's declaration, caching, loop-conformance, and deployment-spec layers removes any need for duplicate registries or ad-hoc executors while keeping execution authority outside the catalog.

<!-- docs:section limitations -->
## Limitations
- Synthetic unit-level contract checks do not prove live runtime behavior, Docker execution, SSH/Plesk deployment, or multi-node cache invalidation (`NOT_RUN`).
- `semcod/redeploy`'s `load_migration_spec()` only parses Markdown subsets containing `markpact:config` and `markpact:steps`.

<!-- docs:section recommendations -->
## Recommendations
1. Reuse `wellmanifest/registry`, `dockuri/procache`, `wellmanifest/loop`, `markpact`, `pactown`, and `redeploy` directly via their declared schemas and parsers rather than creating parallel wrappers.
2. Keep execution, live deployment, and production activation behind separate owner-approved grants (`HOLD`).
