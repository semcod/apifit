# Ticket 030: Atlas r6.32 R04 unit and null parity readback

- **ID**: ticket-030
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-28

## Goal and scope

Zapisanie trwałego raportu `Atlas r6.32` `R04` (`docs/analysis/atlas-r632-r04-unit-parity.md`
oraz linku w `docs/README.md`) porównującego 10 syntetycznych przypadków jednostek, `null`,
białych znaków, wielkości liter, tablic `items.unit`, `required` i typu między
`semcod/apifit@4c1ecab` a `semcod/protos` (`main@3cad708` i `PR #20@c5779f2`, scalony jako
`manual-owner-override` `bbefa537` z identycznym drzewem `3c2f1b7df019a5b07114a0627b2198df69026dd2`;
wyodrębnione wyłącznie przez `git archive`). Zakres nie obejmuje zmian kodu źródłowego,
ingerencji w cudzy worktree `semcod/protos` (`ticket-005`) ani importów `Planfile`.

## Acceptance criteria

- [x] AC-01: Wykonano macierz 10 syntetycznych przypadków (`results.json`, `sha256: 1311f75d...`) przez `cotutorial --twinerd`.
- [x] AC-02: Zapisano `docs/analysis/atlas-r632-r04-unit-parity.md` (0 błędów/ostrzeżeń w `wellmanifest/docs@68b1dedf`) i dodano link w `docs/README.md`.
- [x] AC-03: `governance_check.py --base main --head HEAD` przechodzi na zakresie `ticket-030`.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 48/100 |
| Complexity | M |
| Estimated effort | 47 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
