---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "atlas-r639-o01-apifit-cotutorial-uribus-parity",
  "kind": "analysis",
  "version": 1,
  "title": "Atlas r6.39 O01: cross-repo ApiFit, CoTutorial closure_cli and URIBus parity qualification",
  "status": "proposed",
  "owner": "semcod/apifit",
  "scope": "repository",
  "created": "2026-12-28",
  "updated": "2026-12-28",
  "review_after": "2027-03-28",
  "source_revision": "bab20dbb4bd8b8bb9873f71860882f0d1430857c",
  "affected_repositories": [
    "semcod/apifit",
    "cotutorial/cotutorial",
    "uritime/uribus"
  ],
  "evidence": [
    "repo://docs/analysis/atlas-r639-o01-apifit-cotutorial-uribus-parity.report.json",
    "repo://docs/analysis/atlas-r637-m01-l02-cotutorial-kernel-and-redup-qualification.md",
    "https://github.com/semcod/apifit/pull/41",
    "https://github.com/cotutorial/cotutorial/pull/353",
    "https://github.com/uritime/uribus/pull/59"
  ]
}
---

# Atlas r6.39 O01 — międzyrepozytoryjna kwalifikacja parytetu ApiFit, CoTutorial `closure_cli` i URIBus

<!-- docs:section question -->
## Question
Czy nowe zmiany kontraktowe z Atlasu r6.39 (`semcod/apifit @ bab20db` PR `#40/#41`, `cotutorial/cotutorial @ bafc5b7` PR `#351/#353` z `cotutorial.closure_cli` oraz `uritime/uribus @ f2ecb5d` PR `#59` z `parse_float=Decimal`) zachowują pełny, deterministyczny parytet offline na identycznych przypadkach pozytywnych i negatywnych bez rozbieżności semantycznych?

<!-- docs:section scope -->
## Scope
Wyłącznie odczytowa kwalifikacja offline zakotwiczona w `semcod/apifit @ bab20dbb4bd8b8bb9873f71860882f0d1430857c` (`ap-01`, `ap-02`) w ramach `ticket-041`.

**0 nowych kanonicznych ID Atlasu.** `execution_authority: false`, `acceptance_granted: false`, `auto_import: false`, `production_gate: HOLD`. Obce repozytoria (`cotutorial/cotutorial`, `uritime/uribus`) sprawdzano wyłącznie read-only (`-B`, `-p no:cacheprovider`).

<!-- docs:section method -->
## Method
1. `semcod/apifit @ bab20db`: pełny przebieg `proto/tests/` w czystym worktree `ticket-041` (`PYTHONPATH=.:proto`).
2. `cotutorial/cotutorial @ bafc5b7`: read-only uruchomienie `python -B -m cotutorial.closure_cli {scenarios,run-b5}` oraz `unittest` dla `test_closure_cli.py`, `test_cotutorial_closure_b2_b4.py`, `test_cotutorial_closure_b5.py`.
3. `uritime/uribus @ f2ecb5d`: read-only `pytest -q -rs -p no:cacheprovider` oraz bezpośrednia próba `records.read_jsonl(..., strict=False, parse_float=Decimal)` na surowym ciągu JSON z 28-cyfrową liczbą dziesiętną.
4. Sonda różnicowa w pamięci (7 przypadków wspólnych + duplikat klucza JSON) uruchamiana równolegle na `apifit.mapping` oraz `cotutorial.multi_dsl_contract`.

<!-- docs:section evidence -->
## Evidence
- Załącznik maszynowy: [atlas-r639-o01-apifit-cotutorial-uribus-parity.report.json](atlas-r639-o01-apifit-cotutorial-uribus-parity.report.json).
- Poprzedni raport bazowy r6.37: [atlas-r637-m01-l02-cotutorial-kernel-and-redup-qualification.md](atlas-r637-m01-l02-cotutorial-kernel-and-redup-qualification.md).
- `semcod/apifit`: **`277 passed, 37 subtests passed in 8.15s`** (`GOV-PASS: passed (0 errors, 0 warnings)`).
- `cotutorial/cotutorial`: `closure_cli run-b5` **`12/12 matched`** (`suiteDigest: sha256:b8f23799...9fc86`); `test_closure_cli.py` + `B2–B5`: **`Ran 24 tests in 2.203s OK`**.
- `uritime/uribus`: **`190 passed, 8 skipped, 39 subtests passed in 24.81s`** (`GOV-PASS`); surowy test `parse_float=Decimal`: `0.1 + 0.2 == Decimal("0.3")`, `"1234567890.123456789012345678"` exact.

<!-- docs:section facts -->
## Facts
- **Sonda różnicowa `apifit` vs `cotutorial`:** **`7/7 agreed (all_agreed: true)`**:

| Przypadek | `apifit` | `cotutorial` | Zgodność |
| --- | --- | --- | --- |
| `valid_product_roundtrip` | `ACCEPT` (`lossless=True`) | `ACCEPT` (`round_trip_ok`) | ✅ |
| `boolean_vs_number_strict_reject` | `REJECT` (`strict_json_equal=False`) | `REJECT` (`boolean_vs_number`) | ✅ |
| `missing_vs_null_distinct` | `REJECT` (`strict_json_equal=False`) | `REJECT` (`NULL` vs `MISSING`) | ✅ |
| `unknown_type_rejected_or_unknown` | `REJECT` (`Incompatible:invalid_schema`) | `REJECT` (`status=UNKNOWN`) | ✅ |
| `version_conflict_rejected` | `REJECT` (`schema/const`) | `REJECT` (`version_conflict`) | ✅ |
| `unit_mismatch_rejected` | `REJECT` (`items/0/unit/const`) | `REJECT` (`unit_mismatch`) | ✅ |
| `bigint_grosze_roundtrip` (`> 2^53`) | `ACCEPT` (`lossless=True`) | `ACCEPT` (`exact_bigint_ok`) | ✅ |

- Dodatkowo `cotutorial.multi_dsl_contract.load_products_json` odrzucił zduplikowany klucz JSON (`code: duplicate_key`).
- **Rozdzielenie merge'ów:** `apifit#40/#41`, `cotutorial#349–#353`, `uribus#59` oraz `fabless#36` = **`autonomous-validator-proof`** (`app/ifuri-validator-agent`); `cotutorial#348` (`tom-sapletta-com`) = **`manual-owner-override`** (odnotowany oddzielnie).

<!-- docs:section hypotheses -->
## Hypotheses
- Zgodność `7/7` i bezstratny round-trip `BigInt` potwierdzają, że moduły kontraktowe `apifit`, `cotutorial.closure_cli` oraz `uribus` `parse_float=Decimal` mogą bezpiecznie służyć jako wspólna, wyłącznie odczytowa warstwa walidacji offline dla `O01` bez wprowadzania nowych adapterów.

<!-- docs:section limitations -->
## Limitations
- `8` testów w `uritime/uribus/tests/test_query_api.py` zostało pominiętych w `uribus/.venv`, ponieważ `uribus/.venv` nie zawiera `apifit`/`jsonschema`, natomiast `apifit/.venv` nie zawiera `urtlog`.
- Żywe sesje modeli (Gemini/Claude/Codex), laboratorium Compose oraz wdrożenia produkcyjne pozostają **`NOT_RUN`** / **`HOLD`**.

<!-- docs:section recommendations -->
## Recommendations
1. Utrzymać `cotutorial.closure_cli` i `apifit.mapping` jako jedyne współdzielone narzędzia kwalifikacji kontraktów dla przyszłych benchmarków modeli `B5` (gdy właściciel zdecyduje o uruchomieniu żywych sesji).
2. Dla pełnego uruchomienia `8` pominiętych testów `uribus/tests/test_query_api.py` w jednym środowisku rozważyć wspólny profil testowy zawierający jednocześnie `urtlog`, `jsonschema` i `apifit`.
