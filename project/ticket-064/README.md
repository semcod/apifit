# Ticket 064: Declare Apache-2.0 license metadata in pyproject.toml

- **ID**: ticket-064
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-31

## Goal and scope

SESSION_EXECUTION_AUTHORIZATION (PLF-44496 follow-up, owner request 2026-12-31):
Add PEP 639 `license = "Apache-2.0"` and `license-files = ["LICENSE"]` metadata
to `pyproject.toml`, matching the root `LICENSE` file merged in PR #67.

## Acceptance criteria

- [x] AC-01: `pyproject.toml` declares `license = "Apache-2.0"`, `license-files = ["LICENSE"]`, and `setuptools>=77` matching root `LICENSE`.
- [x] AC-02: `./project/governance-check.sh` passes cleanly and metadata parses validly with `tomllib` / `setuptools`.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 44/100 |
| Complexity | M |
| Estimated effort | 48 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->
