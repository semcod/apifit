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

[Atlas r6.34 J02/J03 qualification](analysis/atlas-r634-j02-j03-qualification.md) verifies `reDUP #54` push-CI root cause (`GOV-SYNC-001`) and `ApiFit #33/#34` + `Protos #20` parity (`U4/U6/U7` closed, `R1` residual).
[Machine report](analysis/atlas-r634-j02-j03-qualification.report.json) records exact SHAs, pytest outputs, and `R1` normalizer constraints.

[Atlas r6.35 K02 Protos R1 qualification](analysis/atlas-r635-k02-protos-r1-qualification.md) confirms `12/12` direct parity across `semcod/protos @ 53958c7d` (`PR #21`, `manual-owner-override`, `211 passed`) and `semcod/apifit @ 47a0e191`, documenting `P1b` optional-field semantics and proto3 presence.
[Machine report](analysis/atlas-r635-k02-protos-r1-qualification.report.json) binds exact SHAs, PR `#21` checks, and per-case verdicts.

[Atlas r6.36 L07 CoTutorial standards reuse qualification](analysis/atlas-r636-l07-cotutorial-standards-reuse.md) qualifies `6/6` existing local standards (`wellmanifest/registry`, `dockuri/procache`, `wellmanifest/loop`, `markpact`, `pactown`, `redeploy`) on synthetic non-executing fixtures.
[Machine report](analysis/atlas-r636-l07-cotutorial-standards-reuse.report.json) pins exact SHAs, APIs, negative checks, and `L01` PR `#341` (`32/32`).

[Atlas r6.37 M01 CoTutorial kernel and L02 reDUP consumer qualification](analysis/atlas-r637-m01-l02-cotutorial-kernel-and-redup-qualification.md) records the rebuilt Rust kernel (`49240031db71`), `8/8` PL/EN negation checks, `43/43` + `22/22` Stage 3 acceptance, live Python->Node `v20.19.5` exchange, `ticket/224` blocker receipt, and `reDUP 0.4.49` synthetic + `semcod/gitev` (`165` files, `11` groups) scans.
[Machine report](analysis/atlas-r637-m01-l02-cotutorial-kernel-and-redup-qualification.report.json) pins exact digests, counts, and `NOT_RUN` boundaries.

[Atlas r6.39 O01 cross-repo ApiFit, CoTutorial closure_cli and URIBus parity qualification](analysis/atlas-r639-o01-apifit-cotutorial-uribus-parity.md) confirms `7/7` differential parity, `12/12` `closure_cli run-b5`, `277` ApiFit tests, `190` URIBus tests (`8 skipped`), and raw `Decimal` round-trip.
[Machine report](analysis/atlas-r639-o01-apifit-cotutorial-uribus-parity.report.json) binds exact SHAs, verdicts, and `NOT_RUN` boundaries.

[Atlas r6.42 R1-R3 cross-repo contracts, evidence qualification, and benchmark report](analysis/atlas-r642-r1-r3-reactor-contracts-evidence-benchmark.md) records fresh `2026-12-29` read-only measurements across `uri2flow`, `uriprocess`, `apifit`, `cotutorial@4eb6fdb`, `validation-attestation`, `uribus@fd789c1` (`206 passed, 8 skipped`), and `uribench`, plus `6/6` R1 2-fixture and `4/4` R2 evidence qualification probes.
[Machine report](analysis/atlas-r642-r1-r3-reactor-contracts-evidence-benchmark.report.json) pins exact SHAs, wall timings, `uri3` dependency gap (`LIM-DEPENDENCY-005`), host disk observation (`24G`, `99%`), and explicit `null`/`NOT_RUN` unmeasured metrics.

[Dwie wersje kontraktu zgłoszeń](analysis/contract-version-adaptation.md) sprawdza, czy ApiFit bezstratnie przenosi 80 dokumentów między wersjami i ze starych nazw pól.
[Dane](evidence/contract-version-adaptation.json) podają wynik każdej grupy.
