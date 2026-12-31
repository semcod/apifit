# Ticket 063: Add Apache-2.0 LICENSE file (PLF-44496)

- **ID**: ticket-063
- **Owner**: tom-sapletta-com
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-31

## Goal and scope

ServiceRadar 0.7.0 `vendor/PROVENANCE.json` flagged `semcod/apifit` (`f68e0c5`)
with `license: null`. Add the canonical Apache License 2.0 text matching
sibling `semcod/*` repositories (`planfile`, `code2llm`, `bottlenecks`).
Adding the `license = "Apache-2.0"` field in `pyproject.toml` is a separate
follow-up in the `integration` workstream (`GOV-WORK-START-001` owns
`pyproject.toml` there).

Authorization: `SESSION_EXECUTION_AUTHORIZATION` from owner confirmation `"tak"`
on 2026-12-31 to add Apache-2.0 licensing to `semcod/apifit` (`PLF-44496`).

## Acceptance criteria

- [x] AC-01: Root `LICENSE` contains the canonical Apache License 2.0 text matching `semcod/planfile/LICENSE`.
- [x] AC-02: `./project/governance-check.sh` passes with 0 errors.
