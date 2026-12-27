# Ticket 025: Preserve AP-01 vocabularies and meaning and AP-02 fixture validation

- **ID**: ticket-025
- **Owner**: agent:codex
- **Status**: IN_PROGRESS
- **Workflow state**: EDIT
- **Created**: 2026-12-27

## Goal and scope

Correct false parity in the local comparator and synthetic adapter for AP-01 and AP-02.
A shared example cannot establish agreement on the full vocabulary or field meaning.
Preserve enum membership through translation and both wire codecs. Require a working
RFC 3339 checker and fail closed for an unavailable format.

## Acceptance criteria

- [x] AC-01: Different meanings and vocabularies block mapping. Reordered sets and equivalent messages still work. Missing validators and invalid times produce no output.
- [x] AC-02: Run the project suite, independent local probes on the raw adapter and the managed governance check.

## Tracking boundary

The nine offline cases are synthetic reconstructions. Keep the original register, deployment and real delivery separate.

## Local evidence

- Baseline on the nine reconstructed cases: 6/9 without the optional checker and
  7/9 with the checker. The changed comparator and adapter meet 9/9 in each run,
  including the native control. No external acceptance guard was in the call path.
- With the declared RFC 3339 dependency, valid instants pass. Without it all
  date-time contracts stop before serialization, including the valid time control.
- Two controls expect invalid_fixture where the comparator now returns no_fit.
  Both have an enum on only one side. The adapter blocks the full contract even
  when a sample happens to satisfy it.
- Both profiles passed 250 project tests and 19 subtests. The 18 safety controls
  matched the expected accept or block result. Seven positive events retained all
  ten fields. Twelve negative events produced empty transports.
- The managed governance check against origin/main passed without cache.
