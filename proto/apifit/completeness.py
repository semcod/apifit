"""Fail-closed P01 snapshot completeness checks for Projan and Diagit."""
from __future__ import annotations

from typing import Any

SCHEMA = "semcod.apifit.snapshot-completeness/v1"
INCOMPLETE_STATUSES: frozenset[str] = frozenset(
    {"cancelled", "canceled", "partial", "incomplete", "timeout", "failed", "error"}
)
COMPLETE_STATUSES: frozenset[str] = frozenset(
    {"ok", "pass", "passed", "complete", "completed", "success", "succeeded", "clean"}
)


def _strict_int(value: Any) -> int | None:
    """Return value iff it is strictly an int (rejecting bool)."""
    return value if type(value) is int else None


def _overall_status(findings: list[dict[str, Any]]) -> str:
    severities = {item.get("severity") for item in findings}
    if "incomplete" in severities:
        return "incomplete"
    if "unknown" in severities:
        return "unknown"
    return "complete"


def check_duplication_snapshot(snapshot: Any) -> dict[str, Any]:
    """Validate completeness of a Projan duplication snapshot."""
    findings: list[dict[str, Any]] = []
    if not isinstance(snapshot, dict):
        findings.append(
            {
                "code": "P01-SCAN-INVALID",
                "severity": "unknown",
                "message": "duplication snapshot must be a dict",
            }
        )
        return {
            "status": "unknown",
            "complete": False,
            "files_scanned": None,
            "findings": findings,
        }

    if "files_scanned" in snapshot:
        raw_scanned = snapshot.get("files_scanned")
    elif "scanned_files" in snapshot:
        raw_scanned = snapshot.get("scanned_files")
    elif isinstance(snapshot.get("stats"), dict):
        raw_scanned = snapshot["stats"].get("files_scanned")
    else:
        raw_scanned = None

    files_scanned = _strict_int(raw_scanned)
    if files_scanned is None or files_scanned < 0:
        findings.append(
            {
                "code": "P01-SCAN-COUNT-MISSING",
                "severity": "unknown",
                "message": "files_scanned must be a non-negative integer",
            }
        )
    elif files_scanned == 0:
        findings.append(
            {
                "code": "P01-FALSE-CLEAN-ZERO-SCANNED",
                "severity": "incomplete",
                "message": "files_scanned is 0; snapshot cannot be treated as clean",
            }
        )

    raw_requested = snapshot.get("requested_files")
    requested_files = _strict_int(raw_requested)
    if raw_requested is not None and (requested_files is None or requested_files < 0):
        findings.append(
            {
                "code": "P01-REQUESTED-FILES-INVALID",
                "severity": "unknown",
                "message": "requested_files must be a non-negative integer",
            }
        )
    if (
        requested_files is not None
        and requested_files > 0
        and files_scanned is not None
        and 0 < files_scanned < requested_files
    ):
        findings.append(
            {
                "code": "P01-PARTIAL-COVERAGE",
                "severity": "incomplete",
                "message": f"scanned {files_scanned} of {requested_files} requested files",
            }
        )

    if "incomplete" in snapshot and type(snapshot.get("incomplete")) is not bool:
        findings.append(
            {
                "code": "P01-SNAPSHOT-INCOMPLETE-FLAG-INVALID",
                "severity": "unknown",
                "message": "snapshot incomplete flag must be a boolean",
            }
        )
    raw_status = snapshot.get("status")
    incomplete_emitted = False
    if snapshot.get("incomplete") is True:
        findings.append(
            {
                "code": "P01-SNAPSHOT-INCOMPLETE",
                "severity": "incomplete",
                "message": "snapshot marks itself incomplete or ended in a non-complete status",
            }
        )
        incomplete_emitted = True
    if "status" in snapshot and raw_status is not None:
        if not isinstance(raw_status, str) or not raw_status.strip():
            findings.append(
                {
                    "code": "P01-SNAPSHOT-STATUS-UNKNOWN",
                    "severity": "unknown",
                    "message": "snapshot status must be a non-empty string",
                }
            )
        else:
            norm_status = raw_status.strip().lower()
            if norm_status in INCOMPLETE_STATUSES:
                if not incomplete_emitted:
                    findings.append(
                        {
                            "code": "P01-SNAPSHOT-INCOMPLETE",
                            "severity": "incomplete",
                            "message": "snapshot marks itself incomplete or ended in a non-complete status",
                        }
                    )
            elif norm_status not in COMPLETE_STATUSES:
                findings.append(
                    {
                        "code": "P01-SNAPSHOT-STATUS-UNKNOWN",
                        "severity": "unknown",
                        "message": f"snapshot status '{norm_status}' is not a recognized complete status",
                    }
                )

    status = _overall_status(findings)
    return {
        "status": status,
        "complete": status == "complete",
        "files_scanned": files_scanned,
        "findings": findings,
    }


def check_diagit_audit(audit: Any) -> dict[str, Any]:
    """Validate completeness of a Diagit audit report."""
    findings: list[dict[str, Any]] = []
    if not isinstance(audit, dict):
        findings.append(
            {
                "code": "P01-DIAGIT-INVALID",
                "severity": "unknown",
                "message": "diagit audit must be a dict",
            }
        )
        return {
            "status": "unknown",
            "complete": False,
            "findings": findings,
        }

    incomplete = audit.get("incomplete")
    if type(incomplete) is not bool:
        findings.append(
            {
                "code": "P01-DIAGIT-INCOMPLETE-FLAG-MISSING",
                "severity": "unknown",
                "message": "diagit audit incomplete flag must be a boolean",
            }
        )
    elif incomplete is True:
        findings.append(
            {
                "code": "P01-DIAGIT-INCOMPLETE",
                "severity": "incomplete",
                "message": "diagit audit reports incomplete=True",
            }
        )

    raw_status = audit.get("status")
    if "status" in audit and raw_status is not None:
        if not isinstance(raw_status, str) or not raw_status.strip():
            findings.append(
                {
                    "code": "P01-DIAGIT-STATUS-UNKNOWN",
                    "severity": "unknown",
                    "message": "diagit audit status must be a non-empty string",
                }
            )
        else:
            norm_status = raw_status.strip().lower()
            if norm_status in INCOMPLETE_STATUSES:
                findings.append(
                    {
                        "code": "P01-DIAGIT-NON-COMPLETE-STATUS",
                        "severity": "incomplete",
                        "message": f"diagit audit status '{norm_status}' is not complete",
                    }
                )
            elif norm_status not in COMPLETE_STATUSES:
                findings.append(
                    {
                        "code": "P01-DIAGIT-STATUS-UNKNOWN",
                        "severity": "unknown",
                        "message": f"diagit audit status '{norm_status}' is not a recognized complete status",
                    }
                )

    done: int | None = None
    for count_key in ("completed", "processed", "scanned"):
        if count_key in audit and audit[count_key] is not None:
            parsed_done = _strict_int(audit[count_key])
            if parsed_done is None or parsed_done < 0:
                findings.append(
                    {
                        "code": "P01-DIAGIT-COUNT-INVALID",
                        "severity": "unknown",
                        "message": "diagit processed count must be a non-negative integer",
                    }
                )
            else:
                done = parsed_done
            break

    total: int | None = None
    if "total" in audit and audit["total"] is not None:
        parsed_total = _strict_int(audit["total"])
        if parsed_total is None or parsed_total < 0:
            findings.append(
                {
                    "code": "P01-DIAGIT-COUNT-INVALID",
                    "severity": "unknown",
                    "message": "diagit total must be a non-negative integer",
                }
            )
        elif parsed_total == 0:
            total = 0
            findings.append(
                {
                    "code": "P01-DIAGIT-ZERO-TOTAL",
                    "severity": "incomplete",
                    "message": "diagit total is 0; audit cannot be treated as complete",
                }
            )
        else:
            total = parsed_total

    if done is not None and total is not None and total > 0 and done < total:
        findings.append(
            {
                "code": "P01-DIAGIT-PARTIAL-COUNT",
                "severity": "incomplete",
                "message": f"diagit processed {done} of {total} items",
            }
        )
    elif done is not None and total is not None and total > 0 and done > total:
        findings.append(
            {
                "code": "P01-DIAGIT-COUNT-INVALID",
                "severity": "unknown",
                "message": f"diagit processed count {done} exceeds total {total}",
            }
        )

    status = _overall_status(findings)
    return {
        "status": status,
        "complete": status == "complete",
        "findings": findings,
    }


def check_snapshot_completeness(
    *,
    duplication: Any = None,
    diagit: Any = None,
    file_counts: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Aggregate completeness checks across Projan duplication, Diagit audit, and file counts."""
    findings: list[dict[str, Any]] = []
    checks: dict[str, Any] = {}

    if duplication is None and diagit is None and file_counts is None:
        findings.append(
            {
                "code": "P01-NO-EVIDENCE",
                "severity": "unknown",
                "message": "no snapshot evidence provided",
            }
        )
        return {
            "schema": SCHEMA,
            "decision": "unknown",
            "complete": False,
            "findings": findings,
            "checks": checks,
            "auto_apply_allowed": False,
            "grants_execution_authority": False,
        }

    if duplication is not None:
        dup_result = check_duplication_snapshot(duplication)
        checks["duplication"] = dup_result
        findings.extend(dup_result["findings"])

    if diagit is not None:
        diagit_result = check_diagit_audit(diagit)
        checks["diagit"] = diagit_result
        findings.extend(diagit_result["findings"])

    if file_counts is not None:
        if not isinstance(file_counts, dict) or not file_counts:
            findings.append(
                {
                    "code": "P01-SCOPE-COUNT-INVALID",
                    "severity": "unknown",
                    "message": "file_counts must be a non-empty dict",
                }
            )
            checks["file_counts"] = {"status": "unknown", "complete": False}
        else:
            valid: dict[str, int] = {}
            invalid = False
            for name, raw_count in file_counts.items():
                count = _strict_int(raw_count)
                if count is None or count <= 0:
                    invalid = True
                else:
                    valid[name] = count
            if invalid:
                findings.append(
                    {
                        "code": "P01-SCOPE-COUNT-INVALID",
                        "severity": "unknown",
                        "message": "all file_counts values must be positive integers",
                        "file_counts": dict(file_counts),
                    }
                )
                checks["file_counts"] = {"status": "unknown", "complete": False}
            elif len(set(valid.values())) > 1:
                findings.append(
                    {
                        "code": "P01-SCOPE-DRIFT",
                        "severity": "incomplete",
                        "message": "file counts differ across snapshot artifacts",
                        "file_counts": dict(file_counts),
                    }
                )
                checks["file_counts"] = {"status": "incomplete", "complete": False}
            else:
                checks["file_counts"] = {"status": "complete", "complete": True}

    decision = _overall_status(findings)
    return {
        "schema": SCHEMA,
        "decision": decision,
        "complete": decision == "complete",
        "findings": findings,
        "checks": checks,
        "auto_apply_allowed": False,
        "grants_execution_authority": False,
    }
