---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "ask-pilots",
  "kind": "analysis",
  "version": 1,
  "title": "Podgląd poleceń w Planfile i Diagit z ApiFit",
  "status": "draft",
  "owner": "semcod/apifit",
  "scope": "repository",
  "created": "2026-12-16",
  "updated": "2026-12-16",
  "review_after": "2027-03-16",
  "source_revision": "b11465c94f21c9b42aad49a10c5483f9ac3e7923",
  "affected_repositories": ["semcod/apifit"],
  "evidence": [
    "https://github.com/semcod/apifit/blob/b11465c94f21c9b42aad49a10c5483f9ac3e7923/proto/apifit/ask.py",
    "https://github.com/semcod/planfile/blob/2cc8de56a0ac1d1bbe678c4d22d61146ff04a3b2/tests/test_apifit_ask.py",
    "https://github.com/semcod/diagit/blob/acf1aeab0fa65fcdce82ff7e1b2e83cc2963a3ed/tests/test_apifit_ask.py"
  ]
}
---

# Podgląd poleceń w Planfile i Diagit z ApiFit

<!-- docs:section question -->
## Jak sprawdzić, co program zrozumiał?

W Planfile dopisz `--preview` do `ask`. W Diagit samo `ask` generuje podgląd.
Pole `argv` zawiera nazwę programu i argumenty. Wartość `executed: false`
oznacza, że program nie wykonał proponowanego polecenia.

```bash
NO_AUTOUPDATE=1 planfile ask --preview "pokaż otwarte zadania" --format json
NO_AUTOUPDATE=1 planfile ask --preview "show ticket PLF-007" --format yaml
diagit ask "pokaż repozytorium semcod/diagit"
diagit ask "show findings"
```

Pierwszy przykład zwraca w polu `argv` listę
`["planfile","ticket","list","--status","open"]`. Katalog projektu trafia
osobno do `cwd`. Trzeci zwraca `["diagit","query","repo","semcod/diagit"]`
i odpowiadające mu zapytanie DSL `QUERY REPOSITORY ID "semcod/diagit"`.

<!-- docs:section scope -->
## Instalacja i zakres

Użyj Pythona 3.11 lub nowszego i środowiska danego programu z zainstalowaną
wersją zawierającą [Planfile #596](https://github.com/semcod/planfile/pull/596)
lub [Diagit #114](https://github.com/semcod/diagit/pull/114).
W katalogu źródłowym każdego programu zainstaluj opcjonalny pakiet.
Ustaw `WHEELS` na zaufany katalog zawierający prywatny pakiet ApiFit 0.4.1,
`jsonschema` i jego zależności.

```bash
python -m pip install --no-index --find-links "${WHEELS:?Ustaw katalog pakietów}" -r tests/apifit/requirements.txt
```

| Program | Pytanie po polsku | Po angielsku | Wynik |
| --- | --- | --- | --- |
| Planfile | pokaż otwarte zadania | show open tickets | open |
| Planfile | pokaż zadania w toku | show tickets in progress | in_progress |
| Planfile | pokaż zadania do przeglądu | show tickets in review | review |
| Planfile | pokaż zablokowane zadania | show blocked tickets | blocked |
| Planfile | pokaż ukończone zadania | show completed tickets | done |
| Planfile | pokaż wszystkie zadania | show all tickets | all w bieżącym sprincie |
| Planfile | pokaż zadanie PLF-007 | show ticket PLF-007 | show PLF-007 |
| Diagit | pokaż podsumowanie | show summary | summary |
| Diagit | pokaż problemy | show findings | findings |
| Diagit | pokaż repozytorium Org/Repo-1 | show repository Org/Repo-1 | repo Org/Repo-1 |

<!-- docs:section method -->
## Jak powtórzyć sprawdzenie

1. W dwóch osobnych środowiskach uruchom polecenia z tabeli, po jednym dla każdego języka.
   W Planfile wybierz JSON i wyłącz globalne sprawdzanie aktualizacji przez `NO_AUTOUPDATE=1`.
2. Porównaj każdy argument z oczekiwanym zapytaniem i sprawdź `executed`.
   W Diagit parser DSL powinien odtworzyć tę samą wiadomość co parser CLI.
3. Dla Planfile sprawdź odmowę dla `show ticket --help`, `zamknij PLF-007`,
   `show summary` i `show ticket ../file`. Dla Diagit użyj `COMMAND REBUILD`,
   `show repository --help`, `usuń repozytorium A/B` i `show ticket PLF-007`.
   Oczekiwany kod wyjścia to 2, bez polecenia na standardowym wyjściu.

<!-- docs:section evidence -->
## Dowody

[Raport](ask-pilots.report.json) ocenia interfejs `ask` z pakietu ApiFit 0.4.1.
Planfile i Diagit dostarczają dwa rejestry do prób. Raport wskazuje
wersje obu klientów i skróty zapisów testów.
Prywatny pakiet `apifit-0.4.1-py3-none-any.whl` w tej próbie miał SHA-256
`0f18be1bc5b6ea197603b58f54ae2ff2fc1d9308368f5af6e79e2983143f5dcb`.

<!-- docs:section facts -->
## Wyniki

| Program | Zgodne zapytania | Poprawne odmowy |
| --- | ---: | ---: |
| Planfile | 14/14 | 4/4 |
| Diagit | 6/6 | 4/4 |

W osobnym przebiegu przeszło 167 testów ApiFit. W obu programach
dopasowanie korzysta z jawnego rejestru operacji odczytu. Model
`d1:2b` jest używany przy [przygotowaniu danych](d1-prepare.md).

<!-- docs:section hypotheses -->
## Co jeszcze sprawdzić

Dodatkowe polskie synonimy mogą zwiększyć liczbę rozpoznawanych pytań.
Sprawdzenie tej hipotezy wymaga niezależnego zestawu parafraz.

<!-- docs:section limitations -->
## Granice wyniku

Próby obejmują ustalone frazy i syntetyczne identyfikatory. Wyniki nie mierzą
jakości dowolnych wypowiedzi ani działania zapytań na prawdziwych danych.
Zwykłe `planfile ask` bez flagi zachowuje dotychczasową ścieżkę wykonania.
Raport dotyczy testów lokalnych. Oddzielna kontrola OneDev dla Planfile
zgłosiła trzy historyczne gałęzie bez otwartego PR.

<!-- docs:section recommendations -->
## Zalecenia dla kolejnych integracji

Publikuj tylko operacje z jawnym `readOnly: true`. Sprawdzaj nazwę operacji
i każdy argument względem parsera programu. Po odmowie zakończ podgląd
bez przełączania na alternatywne wykonanie. Powtarzaj próby z pakietem
i bez niego przy zmianie rejestru lub parsera.
