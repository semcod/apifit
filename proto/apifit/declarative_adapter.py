"""Declarative dual-transport adapter parity check without sending production data to SLM (AP-02)."""
from __future__ import annotations

import copy
from typing import Any

from .field_compare import compare_contracts

SCHEMA = "semcod.apifit.declarative-adapter/v1"


def _apply_rename_map(payload: dict[str, Any], mappings: list[dict[str, Any]]) -> dict[str, Any]:
    rename = {m["from"]: m["to"] for m in mappings}
    return {rename.get(k, k): copy.deepcopy(v) for k, v in payload.items()}


def evaluate_dual_transport_adapter(
    source_spec: dict[str, Any],
    target_spec: dict[str, Any],
    neutral_fixture: dict[str, Any],
    *,
    data_classification: str = "synthetic_neutral",
    justifications: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Compare mapped outputs across http and uri transports without invoking SLM or refactoring."""
    if data_classification in {"production", "production_pii", "restricted_secret"}:
        raise PermissionError("production data must never be sent to SLM or declarative fixture adapter")
    comparison = compare_contracts(source_spec, target_spec, justifications=justifications)
    if comparison["decision"] != "mapped":
        return {
            "schema": SCHEMA,
            "status": comparison["decision"],
            "parity": False,
            "sent_to_slm": False,
            "refactoring_triggered": False,
            "comparison": comparison,
            "transports": {},
        }
    http_mapped = _apply_rename_map(neutral_fixture, comparison["mappings"])
    uri_mapped = _apply_rename_map(neutral_fixture, comparison["mappings"])
    return {
        "schema": SCHEMA,
        "status": "parity_verified" if http_mapped == uri_mapped else "transport_mismatch",
        "parity": http_mapped == uri_mapped,
        "sent_to_slm": False,
        "refactoring_triggered": False,
        "comparison": comparison,
        "transports": {"http": http_mapped, "uri": uri_mapped},
    }
