# SPDX-License-Identifier: Apache-2.0
"""Offline pre-merge producer-consumer compatibility gate and regression matrix."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from typing import Any

from .field_compare import compare_contracts

COMPAT_GATE_SCHEMA = "semcod.apifit.premerge-compat-gate/v1"
_PIN_HEX_RE = re.compile(r"^[0-9a-fA-F]+$")


def _is_valid_revision(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    text = value.strip()
    if not text or not _PIN_HEX_RE.fullmatch(text):
        return False
    return 7 <= len(text) <= 40 or len(text) == 64


def _canonical_sha256(payload: Any) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _validate_bundle(bundle: Any, label: str) -> tuple[dict[str, Any] | None, list[str]]:
    findings: list[str] = []
    if not isinstance(bundle, Mapping):
        return None, [f"{label}_invalid_bundle"]
    repo = bundle.get("repository")
    if not isinstance(repo, str) or not repo.strip():
        findings.append(f"{label}_missing_repository")
    rev = bundle.get("revision")
    if not _is_valid_revision(rev):
        findings.append(f"{label}_invalid_or_missing_revision")
    contracts = bundle.get("contracts")
    if not isinstance(contracts, Mapping):
        findings.append(f"{label}_invalid_contracts")
        return None, findings
    if not contracts:
        findings.append(f"{label}_empty_contracts")
    norm = {
        "repository": repo.strip() if isinstance(repo, str) and repo.strip() else None,
        "revision": rev.strip().lower() if isinstance(rev, str) and _is_valid_revision(rev) else None,
        "contracts": dict(contracts),
    }
    return norm, findings


def evaluate_compat_gate(
    producer: Mapping[str, Any],
    consumer: Mapping[str, Any],
    *,
    require_envelope: bool = False,
) -> dict[str, Any]:
    """Compare pinned producer and consumer contract bundles fail-closed."""
    prod_norm, prod_findings = _validate_bundle(producer, "producer")
    cons_norm, cons_findings = _validate_bundle(consumer, "consumer")
    findings = sorted(set(prod_findings + cons_findings))

    matrix: list[dict[str, Any]] = []
    prod_contracts = prod_norm["contracts"] if prod_norm is not None else {}
    cons_contracts = cons_norm["contracts"] if cons_norm is not None else {}
    all_ids = sorted(set(prod_contracts.keys()) | set(cons_contracts.keys()))

    for contract_id in all_ids:
        in_prod = contract_id in prod_contracts
        in_cons = contract_id in cons_contracts
        if in_prod and not in_cons:
            matrix.append(
                {
                    "contract_id": contract_id,
                    "decision": "no_fit",
                    "reason": "missing_on_consumer",
                    "difference_count": 1,
                    "unjustified_material_count": 1,
                    "differences": [
                        {
                            "aspect": "contract",
                            "kind": "missing_on_consumer",
                            "source": contract_id,
                            "target": None,
                            "material": True,
                            "justified": False,
                            "justification": None,
                        }
                    ],
                    "auto_apply_allowed": False,
                }
            )
            continue
        if in_cons and not in_prod:
            matrix.append(
                {
                    "contract_id": contract_id,
                    "decision": "no_fit",
                    "reason": "missing_on_producer",
                    "difference_count": 1,
                    "unjustified_material_count": 1,
                    "differences": [
                        {
                            "aspect": "contract",
                            "kind": "missing_on_producer",
                            "source": None,
                            "target": contract_id,
                            "material": True,
                            "justified": False,
                            "justification": None,
                        }
                    ],
                    "auto_apply_allowed": False,
                }
            )
            continue

        prod_spec = prod_contracts[contract_id]
        cons_spec = cons_contracts[contract_id]
        if not isinstance(prod_spec, Mapping) or not isinstance(cons_spec, Mapping):
            matrix.append(
                {
                    "contract_id": contract_id,
                    "decision": "unknown",
                    "reason": "invalid_contract_spec",
                    "difference_count": 0,
                    "unjustified_material_count": 0,
                    "differences": [],
                    "auto_apply_allowed": False,
                }
            )
            continue

        cmp_result = compare_contracts(
            dict(prod_spec),
            dict(cons_spec),
            require_envelope=require_envelope,
        )
        matrix.append(
            {
                "contract_id": contract_id,
                "decision": cmp_result["decision"],
                "reason": None if cmp_result["decision"] == "mapped" else "contract_comparison_drift",
                "difference_count": len(cmp_result["differences"]),
                "unjustified_material_count": cmp_result["unjustified_material_count"],
                "differences": cmp_result["differences"],
                "auto_apply_allowed": False,
            }
        )

    counts = {
        "total": len(matrix),
        "mapped": sum(1 for row in matrix if row["decision"] == "mapped"),
        "no_fit": sum(1 for row in matrix if row["decision"] == "no_fit"),
        "unknown": sum(1 for row in matrix if row["decision"] == "unknown"),
        "review_required": sum(1 for row in matrix if row["decision"] == "review_required"),
    }
    counts["mismatches_caught"] = counts["no_fit"] + counts["review_required"]

    if findings or counts["total"] == 0:
        gate_decision = "hold_unknown"
    elif counts["no_fit"] > 0 or counts["review_required"] > 0:
        gate_decision = "block"
    elif counts["unknown"] > 0:
        gate_decision = "hold_unknown"
    elif counts["mapped"] == counts["total"]:
        gate_decision = "pass"
    else:
        gate_decision = "hold_unknown"

    body: dict[str, Any] = {
        "schema": COMPAT_GATE_SCHEMA,
        "gate_decision": gate_decision,
        "producer": {
            "repository": prod_norm["repository"] if prod_norm else None,
            "revision": prod_norm["revision"] if prod_norm else None,
            "contract_count": len(prod_contracts),
        },
        "consumer": {
            "repository": cons_norm["repository"] if cons_norm else None,
            "revision": cons_norm["revision"] if cons_norm else None,
            "contract_count": len(cons_contracts),
        },
        "findings": findings,
        "summary": counts,
        "matrix": matrix,
        "auto_apply_allowed": False,
        "grants_authority": False,
        "advisory_only": True,
    }
    body["report_digest"] = _canonical_sha256(body)
    return body


def _md_cell(value: Any) -> str:
    if value is None:
        return "-"
    text = str(value).replace("\r", " ").replace("\n", " ").replace("|", r"\|").strip()
    return text or "-"


def render_compat_gate_markdown(report: Mapping[str, Any]) -> str:
    """Render a deterministic Markdown regression matrix for a compat-gate report."""
    prod = report.get("producer") if isinstance(report.get("producer"), Mapping) else {}
    cons = report.get("consumer") if isinstance(report.get("consumer"), Mapping) else {}
    summary = report.get("summary") if isinstance(report.get("summary"), Mapping) else {}
    findings = report.get("findings") or []
    matrix = report.get("matrix") or []
    lines = [
        "# ApiFit Pre-Merge Compatibility Gate",
        "",
        f"- `gate_decision`: `{_md_cell(report.get('gate_decision'))}`",
        f"- `producer`: `{_md_cell(prod.get('repository'))}` @ `{_md_cell(prod.get('revision'))}`",
        f"- `consumer`: `{_md_cell(cons.get('repository'))}` @ `{_md_cell(cons.get('revision'))}`",
        (
            f"- `summary`: total={_md_cell(summary.get('total'))}"
            f" mapped={_md_cell(summary.get('mapped'))}"
            f" no_fit={_md_cell(summary.get('no_fit'))}"
            f" unknown={_md_cell(summary.get('unknown'))}"
            f" review_required={_md_cell(summary.get('review_required'))}"
            f" mismatches_caught={_md_cell(summary.get('mismatches_caught'))}"
        ),
        "- `auto_apply_allowed`: `false` | `grants_authority`: `false` | `advisory_only`: `true`",
        f"- `report_digest`: `{_md_cell(report.get('report_digest'))}`",
    ]
    if findings:
        lines.append(f"- `findings`: {', '.join(f'`{_md_cell(f)}`' for f in findings)}")
    lines.extend(["", "## Regression Matrix", ""])
    if matrix:
        lines.extend(["| Contract ID | Decision | Diffs | Unjustified | Reason |", "| --- | --- | ---: | ---: | --- |"])
        for row in matrix:
            if not isinstance(row, Mapping):
                continue
            lines.append(
                f"| `{_md_cell(row.get('contract_id'))}`"
                f" | `{_md_cell(row.get('decision'))}`"
                f" | {_md_cell(row.get('difference_count'))}"
                f" | {_md_cell(row.get('unjustified_material_count'))}"
                f" | {_md_cell(row.get('reason'))} |"
            )
    else:
        lines.append("_none_")
    return "\n".join(lines) + "\n"
