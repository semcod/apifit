---
{
  "schema": "wellmanifest.docs/document/v1",
  "id": "d1-prepare",
  "kind": "analysis",
  "version": 1,
  "title": "Przygotowanie danych z lokalnym modelem d1:2b",
  "status": "draft",
  "owner": "semcod/apifit",
  "scope": "repository",
  "created": "2026-12-16",
  "updated": "2026-12-16",
  "review_after": "2027-03-16",
  "source_revision": "0a85834add54dc951a09b743277745704a36a3db",
  "affected_repositories": ["semcod/apifit"],
  "evidence": [
    "https://github.com/semcod/apifit/blob/0a85834add54dc951a09b743277745704a36a3db/proto/tests/test_prepare.py",
    "https://github.com/semcod/apifit/blob/0a85834add54dc951a09b743277745704a36a3db/proto/apifit/decision.py",
    "https://github.com/semcod/apifit/blob/0a85834add54dc951a09b743277745704a36a3db/proto/apifit/operations.py"
  ]
}
---

# Przygotowanie danych z lokalnym modelem d1:2b

<!-- docs:section question -->
## Którą operację wykonać?

Polecenie `apifit prepare` prosi lokalny model o wybór jednej operacji.
ApiFit sam sprawdza odpowiedź i przekształca dane. Wynik trafia na standardowe wyjście.

```bash
apifit prepare --list
printf 'name,code\nAla,001\n' | apifit prepare --from csv "Zamień CSV na JSON"
printf '{"name":{"first":"Ala"}}\n' | apifit prepare "Spłaszcz zagnieżdżone pola"
printf '{"id":7}\n' | apifit prepare --operation wrap
```

Pierwsza konwersja zwraca `[{"name":"Ala","code":"001"}]`. Druga daje
`[{"name.first":"Ala"}]`. Ostatni przykład działa bez modelu i zwraca `[{"id":7}]`.

<!-- docs:section scope -->
## Sześć dostępnych operacji

| Identyfikator | Wejście | Wynik | Przykład polecenia |
| --- | --- | --- | --- |
| `json` | CSV, JSONL | Tablica obiektów JSON | Zamień CSV na JSON |
| `jsonl` | JSON, CSV | Jeden obiekt JSON w każdym wierszu | Zamień CSV na JSONL |
| `csv` | JSON, JSONL | Tabela z nagłówkiem w kolejności pierwszego rekordu | Convert JSON to CSV |
| `describe` | JSON, JSONL, CSV | Liczba rekordów i zaobserwowane typy pól najwyższego poziomu | Pokaż typy pól |
| `flatten` | JSON, JSONL z obiektami zagnieżdżonymi | Tablica z kluczami rozdzielonymi kropkami | Spłaszcz zagnieżdżone pola |
| `wrap` | Jeden obiekt JSON | Tablica z jednym rekordem | Opakuj obiekt w listę |

Użyj `--input plik.csv --from csv` do odczytu pliku. Domyślne wejście to JSON ze stdin.
Dla JSONL podaj `--from jsonl`. W Pythonie dostępna jest ta sama funkcja.

```python
from apifit.prepare import prepare

print(prepare(b'{"id":7}', "json", prompt="Opakuj obiekt w listę"), end="")
```

<!-- docs:section method -->
## Jak zapada decyzja

1. ApiFit sprawdza wszystkie rekordy i ogranicza katalog według formatu i kształtu danych.
2. Krótkie polecenie PL lub EN, format wejścia i dostępne opcje wraz z `reject`
   trafiają do `POST http://127.0.0.1:11434/v1/systemone` na lokalnej bramce OQLLM.
   Zmienna `APIFIT_D1_PORT` pozwala zmienić port. Klient nie korzysta z proxy i nie śledzi przekierowań.
   Zawartość pliku i jego nazwa pozostają lokalne. Lista opcji może ujawnić rodzaj struktury.
   Treść polecenia jest przekazywana w całości. Nie wpisuj w niej danych poufnych.
3. Wymagany jest model `d1:2b`, jedna odpowiedź `choice`, pełny rozkład prawdopodobieństw
   i jedno maksimum zgodne z oceną pewności, co najmniej 0,60. Jawne żądanie formatu
   lub czynności musi zgadzać się z wyborem. Przy poleceniu pośrednim, np. „Pokaż nazwy pól”,
   o wyborze decyduje model. Próba odczytu odpowiedzi ma limit 16 KiB, a operacja sieciowa 12 s.
4. Odmowa, konflikt lub niedostępność modelu kończą pracę kodem 2 bez wyniku.
   Opcja `--operation ID` wybiera operację jawnie i pomija model. W obu trybach obowiązują te same kontrole danych.

<!-- docs:section evidence -->
## Jak sprawdzić wynik

[Zestaw testów](../../proto/tests/test_prepare.py) sprawdza między innymi odrzucenie
błędnych decyzji, utratę precyzji, wycieki danych i próby przekierowania klienta.

```bash
python -m pytest -q -p no:cacheprovider -p no:wellmanifest_governance
printf '{"id":7}\n' | apifit prepare --operation wrap --log
```

Opcja `--log` zapisuje na stderr dwa zdarzenia JSONL na próbę przetworzenia.
Każdy strumień zaczyna się od sekwencji 1. Drugie zdarzenie wskazuje poprzednie przez
`previousHash` i `causationId`. Pole `source` rozróżnia D1 i tryb ręczny.
Przy sukcesie `subjectRef` wskazuje operację, przy odmowie `subjectState` podaje powód.
Dziennik zawiera SHA-256 odczytanych bajtów. Chroń go przed ujawnieniem, bo skrót
może umożliwić rozpoznanie znanej próbki. Treść polecenia, rekordy i odpowiedź modelu
nie są rejestrowane. Błędy składni CLI i otwarcia pliku poprzedzają utworzenie strumienia.

<!-- docs:section facts -->
## Wyniki z 16 grudnia 2026

Wszystkie 157 testów przeszło lokalnie i w izolowanym obrazie OneDev bez sieci.
W osobnej próbie na danych syntetycznych wynik dziewięciu poleceń PL i EN był identyczny
z wynikiem oczekiwanej operacji w trybie ręcznym. Próba objęła wszystkie sześć operacji.
Najniższy wynik pewności wyniósł 0,7492 dla „show data structure”.
Walidator WellManifest Logs v0.5 zaakceptował cztery zdarzenia z dwóch prób, udanej i odrzuconej.
[Manifest raportu](d1-prepare.report.json) identyfikuje wersję kodu i skróty dowodów lokalnych.

<!-- docs:section hypotheses -->
## Co wymaga dalszych prób

Wstępny filtr błędnie uznał wyraz „pola” za drugą operację w prośbie o spłaszczenie.
Test regresji chroni ten przypadek. Szersza próba z odmianami polskich słów może ujawnić
kolejne niejednoznaczności. Dziewięć przykładów nie pozwala oszacować trafności dla innych poleceń.

<!-- docs:section limitations -->
## Granice użycia

- Wejście UTF-8 do 1 MiB, do 10 000 niepustych rekordów, do 32 poziomów zagnieżdżenia,
  wyjście do 4 MiB. Polecenie może mieć do 256 znaków. Akceptowany jest ograniczony zbiór znaków i słów.
- CSV używa przecinka i nagłówka. Odczyt zachowuje tekst. Eksport wymaga tych samych pól
  tekstowych w każdym rekordzie. Odrzuca podejrzane prefiksy formuł i wybrane znaki kontrolne.
- Spłaszczanie zachowuje tablice jako wartości i odrzuca kropki w rozwijanych nazwach.
  Opis zawiera nazwy pól. Użytkownik odpowiada za ochronę wyniku.
- Program nie wykonuje wygenerowanego kodu ani poleceń powłoki. Nie interpretuje
  `policy-dsl`, XML ani YAML. Polecenia `ask`, `fit` i narzędzia MCP działają niezależnie od D1.

<!-- docs:section recommendations -->
## Zalecenia

Przy pierwszym kontakcie z danymi wybierz `describe`. Zweryfikuj wynik na próbce przed
przekazaniem go kolejnej aplikacji. W powtarzalnym procesie przypnij sprawdzone
`--operation`. Przy odmowie sprawdź format wejścia i podaj tylko jedną czynność.
