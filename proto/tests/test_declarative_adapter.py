"""Tests for declarative dual-transport adapter parity and safety gates (AP-02)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

PROTO_ROOT = Path(__file__).resolve().parents[1]
if str(PROTO_ROOT) not in sys.path:
    sys.path.insert(0, str(PROTO_ROOT))

from apifit.declarative_adapter import evaluate_dual_transport_adapter  # noqa: E402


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


def _item_specs() -> tuple[dict, dict]:
    src = {
        "fields": {"item_id": {"type": "string", "unit": "id", "required": True}},
        "errors": [],
        "effects": {"read_only": True, "side_effects": []},
    }
    dst = {
        "fields": {"itemId": {"type": "string", "unit": "id", "required": True}},
        "errors": [],
        "effects": {"read_only": True, "side_effects": []},
    }
    return src, dst


class DeclarativeAdapterTests(unittest.TestCase):
    def test_dual_transport_parity_without_slm_or_refactoring(self) -> None:
        src, dst = _specs()
        out = evaluate_dual_transport_adapter(src, dst, {"price_cents": 1500})
        self.assertEqual(out["status"], "parity_verified")
        self.assertIs(out["parity"], True)
        self.assertEqual(out["transports"]["http"], {"priceCents": 1500})
        self.assertEqual(out["transports"]["uri"], {"priceCents": 1500})
        self.assertIs(out["sent_to_slm"], False)
        self.assertIs(out["refactoring_triggered"], False)

    def test_uncertainty_never_triggers_refactor_and_classification_allowlist(self) -> None:
        src, dst = _specs()
        dst["fields"]["priceCents"]["unit"] = "EUR_cent"
        blocked = evaluate_dual_transport_adapter(src, dst, {"price_cents": 1500})
        self.assertEqual(blocked["status"], "no_fit")
        self.assertIs(blocked["refactoring_triggered"], False)
        self.assertIs(blocked["sent_to_slm"], False)

        for cls in ("production_pii", "unknown_internal_tier", "", "customer_export"):
            with self.assertRaises(PermissionError):
                evaluate_dual_transport_adapter(
                    src, dst, {"price_cents": 1500}, data_classification=cls
                )

    def test_missing_required_wrong_type_and_collision_fail_closed(self) -> None:
        src, dst = _item_specs()

        missing = evaluate_dual_transport_adapter(src, dst, {})
        self.assertEqual(missing["status"], "invalid_fixture")
        self.assertIs(missing["parity"], False)
        self.assertEqual(missing["transports"], {})

        wrong_type = evaluate_dual_transport_adapter(src, dst, {"item_id": 123})
        self.assertEqual(wrong_type["status"], "invalid_fixture")
        self.assertIs(wrong_type["parity"], False)
        self.assertEqual(wrong_type["transports"], {})

        collision = evaluate_dual_transport_adapter(
            src, dst, {"item_id": "first", "itemId": "second"}
        )
        self.assertEqual(collision["status"], "invalid_fixture")
        self.assertIs(collision["parity"], False)
        self.assertEqual(collision["transports"], {})

    def test_declared_alias_collision_rejected_by_mapping_translate(self) -> None:
        src = {
            "fields": {
                "item_id": {"type": "string", "x-apifit-key": "item", "required": True},
                "itemId": {"type": "string", "x-apifit-key": "item_alias", "required": False},
            },
            "errors": [],
            "effects": {"read_only": True, "side_effects": []},
        }
        dst = {
            "fields": {
                "itemId": {"type": "string", "x-apifit-key": "item", "required": True},
            },
            "errors": [],
            "effects": {"read_only": True, "side_effects": []},
        }
        # compare_contracts already flags the extra field as unmapped/source_only;
        # verify evaluate_dual_transport_adapter never reports parity_verified.
        res = evaluate_dual_transport_adapter(
            src, dst, {"item_id": "first", "itemId": "second"}
        )
        self.assertIs(res["parity"], False)
        self.assertNotEqual(res["status"], "parity_verified")


if __name__ == "__main__":
    unittest.main()
