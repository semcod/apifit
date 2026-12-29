---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "atlas-r642-r1-r3-reactor-contracts-evidence-benchmark",
  "kind": "analysis",
  "version": 1,
  "title": "Atlas r6.42 R1-R3: cross-repo contracts, evidence qualification, and benchmark report",
  "status": "proposed",
  "owner": "semcod/apifit",
  "scope": "repository",
  "created": "2026-12-29",
  "updated": "2026-12-29",
  "review_after": "2027-03-29",
  "source_revision": "e8540034f5aaf1505c78ee7dd2940c2e8de74d9a",
  "affected_repositories": [
    "semcod/apifit",
    "tellmesh/uri2flow",
    "wellmanifest/uriprocess",
    "cotutorial/cotutorial",
    "wellmanifest/validation-attestation",
    "uritime/uribus",
    "wellmanifest/uribench",
    "uritime/urireactor"
  ],
  "evidence": [
    "repo://docs/analysis/atlas-r642-r1-r3-reactor-contracts-evidence-benchmark.report.json",
    "repo://docs/analysis/atlas-r639-o01-apifit-cotutorial-uribus-parity.md",
    "https://github.com/uritime/urireactor/pull/56",
    "https://github.com/uritime/uribus/pull/61",
    "https://github.com/cotutorial/cotutorial/pull/356"
  ]
}
---

# Atlas r6.42 R1–R3 — międzyrepozytoryjna kwalifikacja kontraktów, dowodów i metryk

<!-- docs:section question -->
## Question
Czy bieżące gałęzie `main` repozytoriów powiązanych z planem **Reactor R0–R4** z Atlasu r6.42 (`tellmesh/uri2flow`, `wellmanifest/uriprocess`, `semcod/apifit`, `cotutorial/cotutorial`, `wellmanifest/validation-attestation`, `uritime/uribus`, `wellmanifest/uribench`) zachowują deterministyczną spójność kontraktów bez uprawnień wykonawczych (`R1`), odrzucają nieaktualny/niepełny dowód (`R2`) i dostarczają powtarzalne czasy/wyniki na stałych fixture (`R3`) bez jawnego zawyżania statusu `564 UNKNOWN`?

<!-- docs:section scope -->
## Scope
Wyłącznie odczytowa kwalifikacja offline zakotwiczona w `semcod/apifit @ e8540034f5aaf1505c78ee7dd2940c2e8de74d9a` (`ticket-042`), bez modyfikacji obcych repozytoriów i bez kolizji z aktywnym obserwatorem `uritime/urireactor`.

**0 nowych kanonicznych ID Atlasu.** `execution_authority: false`, `acceptance_granted: false`, `auto_import: false`, `production_gate: HOLD`.

<!-- docs:section method -->
## Method
1. **R0 (ciągłość):** odczyt bieżącego `HEAD` `uritime/urireactor`, statusu `urireactor-atlas-r6182.service` oraz wolnego miejsca na `/`.
2. **R1 (kontrakty i graf):** wyłącznie odczytowe uruchomienie testów (`-B`, `-p no:cacheprovider`) w `uri2flow`, `uriprocess`, `apifit` i `cotutorial` oraz syntetyczna sonda `2` zestawów fixture (1 pozytywny metadanych + 5 negatywnych przypadków) na `apifit.mapping.{verify_round_trip,translate,strict_json_equal}`.
3. **R2 (kwalifikacja dowodu):** uruchomienie testów `validation-attestation` i `uribus` (`fd789c11ea`, po nocnych PR `#60/#61`) oraz syntetyczna sonda odrzucania nieaktualnego `source_revision`, brakującego digestu kryterium i `execution_authority=true`.
4. **R3 (metryki na stałych fixture):** pomiar `wall_s`, `retries=0` i wyników `wellmanifest/uribench @ 288694b94a` oraz zachowanie `null`/`NOT_RUN` dla niezmierzonych metryk.
5. **R4 (bramki biznesowe):** odczyt bieżących `HEAD` dla `prototypowanie/fabless` (`7120ad493f`) i `anonflow-com/anonflow-handoff` (`7ee5dbff3c`) bez ponawiania scalonych poprawek.

<!-- docs:section evidence -->
## Evidence
- Załącznik maszynowy: [atlas-r642-r1-r3-reactor-contracts-evidence-benchmark.report.json](atlas-r642-r1-r3-reactor-contracts-evidence-benchmark.report.json).
- Bazowy raport r6.39: [atlas-r639-o01-apifit-cotutorial-uribus-parity.md](atlas-r639-o01-apifit-cotutorial-uribus-parity.md).

| Bramka | Repozytorium | HEAD (skrót) | Wynik | Czas (`wall_s`) | Powtórzenia |
| --- | --- | --- | --- | ---: | ---: |
| R1 | `tellmesh/uri2flow` (`test_io_contract.py`) | `cb246f22a2` | `2 passed in 0.02s` | `1.261` | `0` |
| R1 | `tellmesh/uri2flow` (pozostałe 5 plików unit) | `cb246f22a2` | `rc=2` (`5 errors`, brak `uri3`) | `1.314` | `0` |
| R1 | `wellmanifest/uriprocess` | `48190d2d31` | `Ran 37 tests in 0.836s OK` | `0.848` | `0` |
| R1 | `semcod/apifit` (`proto/tests`) | `e8540034f5` | `277 passed, 37 subtests passed in 5.29s` | `6.117` | `0` |
| R1 | `cotutorial/cotutorial` (closure + evidence) | `4eb6fdb6bf` | `55 passed, 85 subtests passed in 3.24s` | `3.624` | `0` |
| R2 | `wellmanifest/validation-attestation` | `3839e97cfe` | `Ran 31 tests in 0.132s OK` | `0.161` | `0` |
| R2 | `uritime/uribus` | `fd789c11ea` | `206 passed, 8 skipped, 39 subtests passed in 9.54s` | `10.088` | `0` |
| R3 | `wellmanifest/uribench` | `288694b94a` | `15 passed in 0.19s` | `1.191` | `0` |

<!-- docs:section facts -->
## Facts
- **R0 (obserwator):** `uritime/urireactor` na `0bcdb1a63b` (`PR #56`); ostatni slot `urireactor-atlas-r6182.service`: `2026-12-29 09:00:01–09:00:12 CET`, `Result=success`, `ExecMainStatus=0`. Dysk `/`: **`24G` wolne (`99%` z `1.9T`)** — bez ingerencji bez decyzji właściciela. `production_soak_24h: NOT_RUN`.
- **R1 (sonda 2 fixture, `apifit.mapping`, `6/6` zgodnie):**

| Przypadek | Oczekiwane | Wynik | Szczegół |
| --- | --- | --- | --- |
| `fixture1_valid_metadata_only_roundtrip` | `ACCEPT` | `ACCEPT` | `lossless: true`, `executionAllowed: false` |
| `fixture2_version_conflict` | `REJECT` | `REJECT` | `request_source contractVersion/const` |
| `fixture2_execution_authority_denied` | `REJECT` | `REJECT` | `request_source executionAllowed/const` |
| `fixture2_missing_required_artifactRef` | `REJECT` | `REJECT` | `request_source required` |
| `fixture2_missing_vs_null_distinct` | `REJECT` | `REJECT` | `strict_json_equal({}, {note: None})=False` |
| `fixture2_unknown_type` | `REJECT` | `REJECT` | `UnknownType: Unknown type 'nonexistent_type'` |

- **R2 (sonda kwalifikacji dowodu, `4/4` zgodnie):** poprawny wpis (`source_revision`, `version`, `criterion_id`, `evidence_digest`, `execution_authority=false`) → `QUALIFIED_READBACK_MATCH` (`acceptance_granted=false`, `production_gate=HOLD`); przestarzała rewizja → `STALE_EVIDENCE_REJECTED`; brakujący digest → `INCOMPLETE_CRITERION_REJECTED`; `execution_authority=true` → `REJECTED_EXECUTION_AUTHORITY`.
- **Nocne aktualizacje uwzględnione:** `uritime/uribus` (`#60/#61` → `fd789c11ea`, wzrost z `190` do `206` passed), `cotutorial/cotutorial` (`#356` → `4eb6fdb6bf`), `prototypowanie/fabless` (`7120ad493f`), `semcod/planfile#675` (`ticket-459`, `0.20.187`, scalony przez `app/ifuri-validator-agent` jako `53702e538d20cc97b93418e21446a72568e584a0`, `PRR_kwDORxWgPs8AAAABhb2yRw`, lease `released`).
- **R3 (niezmierzone metryki):** `cold_load_ms: null`, `warm_ms: null`, `cost_micro_usd: null`, `real_models: "NOT_RUN"`.

<!-- docs:section hypotheses -->
## Hypotheses
- Spójna praca `apifit.mapping`, `uriprocess`, `cotutorial` closure i `validation-attestation` pozwala traktować je jako wspólną, bezefektową warstwę kwalifikacji `R1–R2` dla przyszłych odbiorów kryteriów `UNKNOWN`, bez tworzenia nowych adapterów i bez nadawania `execution_authority`.

<!-- docs:section limitations -->
## Limitations
- `tellmesh/uri2flow` (`cb246f22a2`): 5 plików testów unit poza `test_io_contract.py` nie zbiera się w systemowym Pythonie (`ModuleNotFoundError: No module named 'uri3'`, brak lokalnego `.venv` — `LIM-DEPENDENCY-005`).
- `uritime/uribus` (`fd789c11ea`): nadal `8 skipped` w `tests/test_query_api.py` (brak wspólnego środowiska łączącego `apifit` i `urtlog`).
- `cotutorial/cotutorial` (`4eb6fdb6bf`): główny checkout zawiera nieśledzone `cotutorial.zip` (zachowane), dlatego testy uruchomiono z `-p no:wellmanifest_governance`.
- Zapas dysku na `/` spadł z `34G` do **`24G` (`99%`)** — należy monitorować przed kolejnymi zadaniami budowania.
- `ticket-016` (Fabless), `dot-localhost`, rzeczywista wymiana AnonFlow, `24h` soak oraz benchmark prawdziwych modeli pozostają **`HOLD` / `NOT_RUN`**.

<!-- docs:section recommendations -->
## Recommendations
1. Uporządkować zależność `uri3` (dedykowany `.venv` lub przypięta deklaracja) w `tellmesh/uri2flow`, aby odblokować pełny zbiór testów unit dla `R1`.
2. Rozważyć uwolnienie miejsca na `/` (`LIM-STORAGE-001` przez właściciela hosta), ponieważ zapas `24G` (`99%`) jest bliski progu ostrzegawczego.
3. Utrzymać jawny rozdział między testami na fixture (`PASS`) a niezależnym odbiorem (`564 UNKNOWN`, `HOLD_FOR_READBACK`, `production_gate: HOLD`).