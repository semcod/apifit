# Ticket 004: Translate natural language into CLI arguments and POSIX shell previews

- **ID**: ticket-004
- **Owner**: unresolved:human
- **Status**: IN_PROGRESS
- **Workflow state**: PUBLICATION
- **Created**: 2026-12-16

## Goal and scope

Implement the requested natural language to CLI conversion in apifit, following the Lockerless ask interaction.

SESSION_EXECUTION_AUTHORIZATION: user requested direct NL to CLI support and private review.

## Acceptance criteria

- [x] AC-01: Translate Polish and English prompts to read-only plans via CLI, library and opt-in MCP, with Lockerless and Koru examples.
- [x] AC-02: Reject unknown, conflicting or unsafe inputs without running commands. Verify installed CLI and registry templates.

## Tracking boundary

This directory contains the minimal reviewed intent. Optional participant prose
and raw command logs are not required delivery output.

<!-- ticket-radar:start -->
## Ticket Radar

Initial planned-scope estimate; advisory only, not execution or merge approval.

| Measure | Initial assessment |
| --- | --- |
| Impact score | 72/100 |
| Complexity | L |
| Estimated effort | 114 min |
| Planning budget | 30 min |
| Split recommended | yes |

Diagnostics: RADAR-ACCEPTANCE-MISSING, RADAR-BUDGET-EXCEEDED.
<!-- ticket-radar:end -->

## Verification

102 tests passed locally and in the isolated OneDev image, including a
real MCP client. Ruff, Regix and the WellManifest NL-API example schema
check passed. Verified both distribution metadata files and compared wheel
contents to the source. The installed library compiled 152 description
previews against 38 Koru entries in a fresh schema export. The preview
tests did not invoke the generated commands or access the Lockerless vault.
