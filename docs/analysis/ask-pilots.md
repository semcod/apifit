---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "ask-pilots",
  "kind": "analysis",
  "version": 2,
  "title": "Odczyt danych z Planfile i Diagit przez ApiFit",
  "status": "draft",
  "owner": "semcod/apifit",
  "scope": "repository",
  "created": "2026-12-16",
  "updated": "2026-12-16",
  "review_after": "2027-03-16",
  "source_revision": "e4a8f0db679000c8afd7c425b4d73319b35def1d",
  "affected_repositories": [
    "semcod/apifit"
  ],
  "evidence": [
    "https://github.com/semcod/apifit/blob/e4a8f0db679000c8afd7c425b4d73319b35def1d/proto/apifit/ask.py",
    "https://github.com/semcod/planfile/blob/847cc02e34ecf9c76dc90630e6aa4298bd67ad83/tests/test_ask_read.py",
    "https://github.com/semcod/diagit/blob/197086d247331580aba588226b42f35c9f35b7f3/tests/test_ask_read.py",
    "https://github.com/semcod/diagit/blob/c36d266b0055b8a99e3bbb73a7525fd0e68dac02/tests/test_audit_cli.py"
  ]
}
---

# Odczyt danych z Planfile i Diagit przez ApiFit

<!-- docs:section question -->
## Jak dostać wynik od razu?

Wpisz pytanie po polsku lub angielsku. Domyślnie zobaczysz odpowiedź tekstową.
Opcja `--json` zwraca dane do dalszej automatyzacji.

```bash
NO_AUTOUPDATE=1 planfile ask "pokaż otwarte zadania"
NO_AUTOUPDATE=1 planfile ask "show ticket PLF-007" --json
diagit ask "pokaż repozytorium semcod/diagit"
diagit ask "pokaż to repozytorium" --json
```

W Planfile lista dotyczy bieżącego sprintu. Podaj `--project` z katalogiem
innego projektu, jeśli chcesz zmienić źródło. W Diagit odczytujesz zapisany
audyt. Pole `freshness` dla repozytorium wskazuje, czy zapisany commit
odpowiada lokalnemu HEAD. Wynik `stale` oznacza starszą lub inną wersję,
`unknown` oznacza brak porównania. Równość commitów nie uwzględnia
niezatwierdzonych zmian.

<!-- docs:section scope -->
## Instalacja i zakres

Wymagane zmiany zawierają [Planfile #597](https://github.com/semcod/planfile/pull/597),
[Diagit #115](https://github.com/semcod/diagit/pull/115) i [rejestracja polecenia](https://github.com/semcod/diagit/pull/116).
Użyj Pythona 3.11 lub nowszego dla ApiFit. W katalogu źródłowym każdego programu
zainstaluj dodatek w środowisku tego programu. Ustaw `WHEELS` na zaufany katalog
z prywatnym pakietem ApiFit 0.4.1, `jsonschema` i zależnościami.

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
## Jak sprawdzić decyzję bez odczytu?

```bash
NO_AUTOUPDATE=1 planfile ask --preview "pokaż otwarte zadania" --json
diagit ask --preview "show findings"
diagit ask --explain "co jest do poprawy?"
```

Podgląd zwraca nazwę operacji i argumenty. W Diagit pokazuje również DSL.
Opcja `--explain` wyjaśnia wybór. W obu trybach `executed` ma wartość
`false`. Podgląd nie korzysta z modelu. Poza podglądem pytania spoza
szablonów, z ograniczonego słownika, mogą trafić do lokalnego `d1:2b`.
Model wybiera filtr zadań albo widok audytu. Nie otrzymuje zawartości
kolejki ani raportu. Użyj `--no-fallback`, żeby wyłączyć ten krok.

<!-- docs:section evidence -->
## Dowody

[Raport](ask-pilots.report.json) podaje rewizje wejściowe i skróty lokalnych
wyników testów. Zakres oceny obejmuje integrację biblioteki ApiFit z dwoma
katalogami zapytań. Samo `apifit ask` nadal wyłącznie przygotowuje plan.
Odczyt wykonuje program, w którym zadano pytanie.

<!-- docs:section facts -->
## Co sprawdzono

- Planfile odczytał zadania z głównej kolejki w powiązanym worktree.
  Bez kolejki zgłosił brak danych i nie utworzył nowego katalogu.
- Diagit wykrył rozbieżność między wersją z audytu i lokalnym commitem.
  Sam odczyt nie uruchomił kolejnego audytu.
- Przy braku odpowiedzi modelu lub niskiej pewności pytanie wymaga doprecyzowania.
  Sprawdzone proste frazy nie zależą od dostępności modelu.

<!-- docs:section hypotheses -->
## Co warto sprawdzić dalej

Większy zbiór niezależnych parafraz pozwoli ocenić, kiedy warto rozbudować
słownik pytań. Testy regresji nie mierzą trafności dla dowolnych wypowiedzi.

<!-- docs:section limitations -->
## Co wymaga uwagi

Planfile odróżnia brak kolejki od pustego sprintu. Nie pobiera wówczas
automatycznie zgłoszeń z GitHub. Diagit korzysta z istniejącej bazy,
którą można wskazać przez `diagit --state-dir KATALOG ask "show summary"`.
Polecenie `python -m diagit.ask` zachowuje tryb podglądu.

<!-- docs:section recommendations -->
## Jak ograniczyć zmiany?

Do odczytu pomiń `--confirm`. W Planfile ta flaga zatwierdza jedno
obsługiwane polecenie zmiany zadania. Sprawdź najpierw projekt i identyfikator.
Diagit w trybie `ask` obsługuje wyłącznie zapytania. Nie przekazuj tekstu
wygenerowanego przez model do powłoki.
