# Ticket 002: Run the CLI test against the current checkout in isolated CI

- **ID**: ticket-002
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Created**: 2026-12-16

## Goal and scope

OneDev runs pytest with PYTHONPATH=src:. and no installed apifit. Pytest
adds proto to its own search path. Exercise the CLI from this checkout in
its child process too. Keep runtime code and verification policy unchanged.

SESSION_EXECUTION_AUTHORIZATION: requested apifit implementation, tests and submission for review.

## Acceptance criteria

- [x] AC-01: The CLI test imports from this checkout and covers valid input and duplicate keys.
- [x] AC-02: All contract tests pass in the isolated OneDev image with PYTHONPATH=src:.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 52/100 |
| Complexity | M |
| Estimated effort | 51 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->

## Verification

31 tests passed locally and in the isolated worker image. Ruff passed.
