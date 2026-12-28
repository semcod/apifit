# apifit documentation

[apifit v1](information/apifit.md) specifies identity matching, transport selection, message conversion, failure behavior and the conformance examples.

[Przygotowanie danych z lokalnym D1](analysis/d1-prepare.md) zawiera sześć operacji, przykłady, ograniczenia i wyniki testów.
[Raport maszynowy](analysis/d1-prepare.report.json) wiąże wyniki z wersją źródeł.

[Odczyt danych z Planfile i Diagit](analysis/ask-pilots.md) opisuje pytania, podgląd i tryb JSON.
[Raport z testów](analysis/ask-pilots.report.json) zawiera wersje źródeł i skróty dowodów.

[Scoped request preparation](information/scoped-routing.md) documents the Scope and URLNI pilot for TellMesh, Lockerless and Cotutorial.

[Atlas r6.30 P01/P02 pilot](analysis/atlas-r630-p01-p02-pilot.md) compares historical Projan/Diagit snapshots and 6-case ApiFit/Protos contract parity.
[Machine report](analysis/atlas-r630-p01-p02-pilot.report.json) binds digests, completeness checks and `FIT / NO-FIT / UNKNOWN` verdicts.

[Atlas r6.32 R04 unit and null parity readback](analysis/atlas-r632-r04-unit-parity.md) compares 10 synthetic unit/null/whitespace/case/array/required/type cases across `apifit@4c1ecab` and `protos` (`3cad708` vs PR `#20` merged as `bbefa537`).
