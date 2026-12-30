---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "contract-version-adaptation",
  "kind": "analysis",
  "version": 1,
  "title": "ApiFit nie gubi danych między dwiema wersjami kontraktu, ale odrzuca swobodne metadane",
  "status": "proposed",
  "owner": "semcod/apifit",
  "scope": "repository",
  "created": "2026-12-30",
  "updated": "2026-12-30",
  "review_after": "2027-03-30",
  "source_revision": "4de814854ead6b7270420c51830a3479b5447e0a",
  "affected_repositories": [
    "semcod/apifit"
  ],
  "evidence": [
    "repo://docs/evidence/contract-version-adaptation.json",
    "repo://docs/evidence/contract_version_adaptation.py"
  ]
}
---

# ApiFit nie gubi danych między dwiema wersjami kontraktu, ale odrzuca swobodne metadane

<!-- docs:section question -->
## Pytanie i rezultat

Czy ApiFit bezstratnie przenosi dokumenty między zgodnymi wersjami i ze starszego formatu, a każdą rozbieżność zgłasza?

**Tak, żaden dokument nie stracił danych po cichu.** Jest jedno zbyt ostrożne odrzucenie.

| Próba | Wynik |
|---|---|
| Dokumenty poprawne w obu wersjach (24) | 23 bez zmian w obie strony, 1 wstrzymany |
| Dokumenty z polami tylko z nowej wersji (11), powrót do starej | 11 wstrzymanych, z nazwą pola |
| Dokumenty ze starymi nazwami pól (24) | 23 równe bieżącym, 1 wstrzymany |
| Stara i nowa nazwa pola naraz | wstrzymany |
| Bramka zgodności wersji | `hold_unknown` |

<!-- docs:section scope -->
## Zakres

- Kontrakt zgłoszeń Autonomy w dwóch opublikowanych wersjach: `25f7295` i `6322818`. Nowa dodaje pola `consent` i `missingInputs`.
- 80 dokumentów testowych z `semcod/planfile` w commicie `34210bf`.
- Stare nazwy: `ticket_id` i `acceptanceCriteria`.

<!-- docs:section method -->
## Metoda

Każdy dokument przechodzi do drugiej wersji i z powrotem. Wynik porównano z oryginałem ściśle, z rozróżnieniem typów. Poprawność w każdej wersji ustala osobno walidator JSON Schema.

<!-- docs:section evidence -->
## Dowody

- [Wyniki z nazwami przypadków](../evidence/contract-version-adaptation.json) i [skrypt](../evidence/contract_version_adaptation.py). Skrypt czyta stałe commity i nie używa sieci ani kolejki zadań.

<!-- docs:section facts -->
## Ustalenia

- **Zgoda nie ginie.** Przejście do starej wersji wstrzymują `unmapped_field request/consent` albo `request/missingInputs`.
- **Zbędne wstrzymanie:** `metadata` jest w kontrakcie obiektem bez listy pól. ApiFit zgłasza `undeclared_field`, choć dokument jest poprawny w obu wersjach.
- **Bramka** nie ocenia pól `goal` i `scope`, bo mają kilka dozwolonych kształtów (`oneOf`). Nowe pola opcjonalne pokazuje jako nieistotne (`material: false`), także `consent`.
- Bramka zwraca `grants_authority: false`. ApiFit nie interpretuje uprawnień.

<!-- docs:section hypotheses -->
## Hipotezy

- Inne kontrakty ze swobodnymi obiektami będą wstrzymywane tak samo. Nie sprawdzono tego.

<!-- docs:section limitations -->
## Ograniczenia

- Porównano jedną parę wersji jednego kontraktu. Dokumenty są testowe, nie pochodzą z działającej kolejki.
- Stare nazwy odtworzono mechanicznie na tych samych dokumentach.

<!-- docs:section recommendations -->
## Rekomendacje

- Pozwolić przenosić obiekt bez listy pól tylko wtedy, gdy obie wersje opisują go identycznie.
- Do decyzji właściciela: czy bramka ma oznaczać nowe pole dotyczące zgody jako istotne.
- Wycofanie: usunąć raport, dane i skrypt. Kod ApiFit się nie zmienił.
