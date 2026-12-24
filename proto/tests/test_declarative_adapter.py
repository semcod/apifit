"""Tests for declarative dual-transport adapter parity and safety gates (AP-02)."""
from __future__ import annotations

import pytest

from apifit.declarative_adapter import evaluate_dual_transport_adapter


def _specs() -> tuple[dict, dict]:
    src = {
        "fields": {"price_cents": {"type": "integer", "unit": "USD_cent", "required": True}},
        "errors": ["INVALID_INPUT"],
        "effects": {"read_only": True, "side_effects": []},
    }
    dst = {
        "fields": {"priceCents": {"type": "integer", "unit": "USD_cent", "required": True}},
        "errors": ["INVALID_INPUT"],
        "effects": {"read_only": True, "side_effects": []},
    }
    return src, dst


def test_dual_transport_parity_without_slm_or_refactoring() -> None:
    src, dst = _specs()
    out = evaluate_dual_transport_adapter(src, dst, {"price_cents": 1500})
    assert out["status"] == "parity_verified"
    assert out["parity"] is True
    assert out["transports"]["http"] == out["transports"]["uri"] == {"priceCents": 1500}
    assert out["sent_to_slm"] is False
    assert out["refactoring_triggered"] is False


def test_uncertainty_never_triggers_refactor_and_production_data_blocked() -> None:
    src, dst = _specs()
    dst["fields"]["priceCents"]["unit"] = "EUR_cent"
    blocked = evaluate_dual_transport_adapter(src, dst, {"price_cents": 1500})
    assert blocked["status"] == "no_fit"
    assert blocked["refactoring_triggered"] is False
    assert blocked["sent_to_slm"] is False

    with pytest.raises(PermissionError):
        evaluate_dual_transport_adapter(
            src, dst, {"price_cents": 1500}, data_classification="production_pii"
        )
