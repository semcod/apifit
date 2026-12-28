---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "atlas-r632-r04-unit-parity",
  "kind": "analysis",
  "version": 1,
  "title": "Atlas r6.32 R04: parytet jednostek i przypadków null/missing/conflict (ApiFit vs Protos)",
  "status": "accepted",
  "owner": "semcod/apifit",
  "scope": "repository",
  "created": "2026-12-28",
  "updated": "2026-12-28",
  "review_after": "2027-01-28",
  "source_revision": "4c1ecab7991a54d050ce704ed6d2d367cf298f41",
  "affected_repositories": [
    "semcod/apifit"
  ],
  "evidence": [
    "repo://proto/apifit/field_compare.py",
    "repo://docs/analysis/atlas-r630-p01-p02-pilot.md",
    "github://semcod/protos/pull/20",
    "artifact://semcod/apifit/r632-r04/results.json#sha256=1311f75d00228e0dfccfb99adb404db6345f2a2eeccec6828a5e34839c254402",
    "artifact://atlas-r6.32/walidacja/r632/URIReflect-PILOT-RESULTS.md#sha256=9361a27e3ace892ae1eae06eac528ac7cf347f3f5a4ae10ff450233e0ebf772b"
  ]
}
---

# Atlas r6.32 R04: parytet jednostek i przypadków null/missing/conflict (ApiFit vs Protos)

<!-- docs:section question -->
## Pytanie i wynik

Jak po scaleniu `semcod/apifit#30` (`4c1ecab7`) zachowują się `apifit.field_compare.compare_contracts()`
oraz `semcod/protos` `scripts.legacy_bridge.diff_fields()` (zarówno `main@3cad7082`, jak i otwarty
`PR #20@c5779f2f`) na 10 syntetycznych przypadkach jednostek, `null`, białych znaków, wielkości
liter, tablic `items.unit`, `required` i typu?

`ApiFit` zachowuje pełną zgodność względem wcześniejszego pilota `#29` (`C1`–`C6`), nie ma regresji
na `U1`/`U3`/`T1`/`P1`, lecz pozostaje **surowy na normalizację jednostek** (`U4`, `U6` → `NO-FIT`)
i **ślepy na `items.unit` w tablicach** (`U7` → `FIT`). `Protos@PR20` domyka `U1`, `U2`, `U4`, `U5`,
`U6` i `U7`, ale nadal **nie wykrywa `R1` (`required: true` vs `false`)** (`FIT(1.00)`, `0` wpisów),
co występowało także na `main@3cad7082`.

<!-- docs:section scope -->
## Zakres

Read-only porównanie w `semcod/apifit` (`ticket-030`, workstream `integration`). Kod `semcod/protos`
wyodrębniono wyłącznie z archiwów Git (`git archive`) bez dotykania cudzego worktree
`ticket-005--detect-unit-mismatch`, gałęzi ani PR `#20`. Brak zmian w kodzie źródłowym `apifit` i
`protos`, brak importów `Planfile`, produkcja `HOLD`.

<!-- docs:section method -->
## Metoda

1. Uruchomiono macierz `10` syntetycznych przypadków (`U1`–`U7`, `R1`, `T1`, `P1`) w izolowanych
   podprocesach (`PYTHONDONTWRITEBYTECODE=1`) przez `cotutorial --twinerd` (`r632-r04-unit-parity`):
   - `apifit.field_compare.compare_contracts()` z `require_envelope=False` oraz `require_envelope=True`
     (kompletny, zgodny envelope `version/transport/scope/privacy/source`),
   - `protos` `normalize_json_schema()` + `diff_fields()` dla `3cad708219b75b0aaaa8fb364b43a972f95b4360`
     i `c5779f2fc3f298c6cf4921ddedb3a403df6c7feb`.
2. Mapowanie werdyktów: `apifit` `mapped→FIT`, `no_fit→NO-FIT`, `unknown→UNKNOWN`,
   `review_required→REVIEW`; `protos` brak błędów `ERROR→FIT`, wpis `ERROR→NO-FIT`.
3. Odczytano wyłącznie read-only stan otwartego `semcod/protos#20` oraz jego status `onedev/local-verify`.

<!-- docs:section evidence -->
## Dowody

- Wynik maszynowy macierzy: `.subactor/recovery/r632-r04/results.json`
  (`sha256: 1311f75d00228e0dfccfb99adb404db6345f2a2eeccec6828a5e34839c254402`).
- Badane rewizje:
  - `semcod/apifit`: `4c1ecab7991a54d050ce704ed6d2d367cf298f41`
  - `semcod/protos@main`: `3cad708219b75b0aaaa8fb364b43a972f95b4360`
  - `semcod/protos@PR20`: `c5779f2fc3f298c6cf4921ddedb3a403df6c7feb`
- Stan `semcod/protos#20` (`ticket/005-detect-unit-mismatch`, autor `tom-sapletta-com`, utworzony
  `2026-12-28T14:15:26Z`): `OPEN`, `MERGEABLE`, `reviews: []`, status
  `onedev/local-verify`: `failure` — `ValueError: LOCKED_MANIFEST_DIFF_SCOPE_MISMATCH`. Na gałęzi
  brakuje `project/ticket-005/` oraz pliku lease w `.subactor/leases/` (repozytorium nie ma
  `project/new-ticket.sh`).

<!-- docs:section facts -->
## Wyniki

| ID | Przypadek | Oczekiwane | `ApiFit` (`no_env`) | `ApiFit` (`env`) | `Protos@3cad708` | `Protos@c5779f2` (`PR #20`) |
|---|---|---|---|---|---|---|
| `U1` | `ms` vs `s` | `NO-FIT` | `NO-FIT` | `NO-FIT` | `FIT (1.00)` | `NO-FIT (0.00)` (`UNIT_MISMATCH`) |
| `U2` | `ms` vs brak `unit` | `UNKNOWN` | `NO-FIT` | `NO-FIT` | `FIT (1.00)` | `NO-FIT (0.00)` (`UNIT_MISMATCH`) |
| `U3` | `unit: null` vs brak `unit` | `FIT` | `FIT` | `FIT` | `FIT (1.00)` | `FIT (1.00)` |
| `U4` | `' ms '` vs `'ms'` | `FIT` | `NO-FIT` | `NO-FIT` | `FIT (1.00)` | `FIT (1.00)` |
| `U5` | `'ms'` vs `'MS'` | `UNKNOWN/REVIEW` | `NO-FIT` | `NO-FIT` | `FIT (1.00)` | `NO-FIT (0.00)` (`UNIT_MISMATCH`) |
| `U6` | `''` vs brak `unit` | `FIT` | `NO-FIT` | `NO-FIT` | `FIT (1.00)` | `FIT (1.00)` |
| `U7` | `array.items.unit`: `ms` vs `s` | `NO-FIT` | `FIT` | `FIT` | `FIT (1.00)` | `NO-FIT (0.00)` (`UNIT_MISMATCH`) |
| `R1` | `required`: `true` vs `false` | `NO-FIT` | `NO-FIT` | `NO-FIT` | `FIT (1.00)` | `FIT (1.00)` (`0` wpisów) |
| `T1` | `integer` vs `number` (ta sama `ms`) | `NO-FIT` | `NO-FIT` | `NO-FIT` | `NO-FIT (0.00)` | `NO-FIT (0.00)` (`TYPE_MISMATCH`) |
| `P1` | kontrola zgodności | `FIT` | `FIT` | `FIT` | `FIT (1.00)` | `FIT (1.00)` |

Kluczowe rozbieżności:
1. **`U7` (`items.unit`)**: `apifit` porównuje tylko górny klucz `unit` na polu i zwraca `FIT`;
   `protos@c5779f2` pobiera również `items.unit` / `items.x-unit` i zwraca `NO-FIT`.
2. **`U4` i `U6` (normalizacja)**: `protos@c5779f2` normalizuje białe znaki i pusty ciąg `""` do
   `None` (`FIT`), natomiast `apifit` porównuje surową wartość (`NO-FIT`).
3. **`U2` i `U5`**: oba silniki (po `PR #20`) traktują brak jednostki (`ms` vs brak) oraz różnicę
   wielkości liter (`ms` vs `MS`) jako `NO-FIT` (fail-closed, bez rozróżnienia `UNKNOWN`/`REVIEW`).
4. **`R1` (`required`)**: w obu rewizjach `protos` `diff_fields()` zwraca pusty `DiffReport(entries=[], readiness=1.0)`
   mimo obecności `DiffKind.REQUIRED_MISMATCH` w enumie.

<!-- docs:section hypotheses -->
## Interpretacja

`PR #20` w `semcod/protos` adresuje zasadniczą lukę jednostek (`U1`, `U2`, `U5`, `U7`) i zachowuje
wsteczną kompatybilność dla `U3`, `U4`, `U6`, ale jest obecnie zablokowany przez
`LOCKED_MANIFEST_DIFF_SCOPE_MISMATCH` po stronie OneDev (brak przypisania ticketu/zakresu). W
`semcod/apifit` warto osobno ocenić obsługę zagnieżdżonych `items.unit` (`U7`) i spójność
normalizacji pustych/białych znaków (`U4`, `U6`) z `protos`.

<!-- docs:section limitations -->
## Ograniczenia

- Testy używają wyłącznie syntetycznych schematów JSON i `compare_contracts()` — nie uruchamiano
  live API, gRPC, ani `normalize_proto_ast()`.
- `semcod/protos#20` pozostaje otwarty i niezweryfikowany w OneDev; jego stan może ulec zmianie po
  naprawieniu zakresu przez właściciela lub pierwotnego writera.
- Nie zmieniano `apifit` ani `protos`; nie badano pozostałych tematów `P01` (`files_scanned=0`,
  `Diagit incomplete=true`).

<!-- docs:section recommendations -->
## Rekomendacje

1. **Właściciel / writer `semcod/protos#20`**: naprawić `LOCKED_MANIFEST_DIFF_SCOPE_MISMATCH`
   (albo udostępnić poprawny manifest zakresu dla `ticket-005`) przed ewentualnym merge; w osobnym
   kroku zweryfikować lukę `R1` (`REQUIRED_MISMATCH` niewykorzystywany w `diff_fields()`).
2. **Osobny mały ticket w `semcod/apifit`** (po decyzji właściciela): rozważyć porównywanie
   `items.unit` dla tablic (`U7`) oraz jawny kontrakt normalizacji białych znaków / pustego ciągu
   (`U4`, `U6`) i ewentualne rozróżnienie `UNKNOWN` dla `U2` (`ms` vs brak).
3. Zachować oba istniejące raporty (`#29` i `#30`) bez powtarzania ich poprawek.
