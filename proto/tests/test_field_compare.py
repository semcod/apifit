"""Tests for field, unit, requiredness, error, and effect comparison with no-fit (AP-01)."""
from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

PROTO_ROOT = Path(__file__).resolve().parents[1]
if str(PROTO_ROOT) not in sys.path:
    sys.path.insert(0, str(PROTO_ROOT))

from apifit.field_compare import compare_contracts  # noqa: E402


def _pair() -> tuple[dict, dict]:
    source = {
        "fields": {
            "price_cents": {
                "type": "integer",
                "unit": "USD_cent",
                "required": True,
                "price_impact": True,
            },
            "item_id": {"type": "string", "unit": "id", "required": True},
        },
        "errors": ["INVALID_INPUT", "NOT_FOUND"],
        "effects": {"read_only": True, "side_effects": []},
    }
    target = {
        "fields": {
            "priceCents": {
                "type": "integer",
                "unit": "USD_cent",
                "required": True,
                "price_impact": True,
            },
            "itemId": {"type": "string", "unit": "id", "required": True},
        },
        "errors": ["INVALID_INPUT", "NOT_FOUND"],
        "effects": {"read_only": True, "side_effects": []},
    }
    return source, target


class FieldCompareTests(unittest.TestCase):
    def test_compatible_pair_maps_cleanly_without_mutation(self) -> None:
        src, dst = _pair()
        before = copy.deepcopy((src, dst))
        result = compare_contracts(src, dst)
        self.assertEqual(before, (src, dst))
        self.assertEqual(result["decision"], "mapped")
        self.assertEqual(result["differences"], [])
        self.assertEqual(len(result["mappings"]), 2)
        self.assertIs(result["auto_apply_allowed"], False)

    def test_material_price_unit_or_effect_difference_requires_justification_or_no_fit(self) -> None:
        src, dst = _pair()
        dst["fields"]["priceCents"]["unit"] = "EUR_cent"
        no_fit = compare_contracts(src, dst)
        self.assertEqual(no_fit["decision"], "no_fit")
        self.assertEqual(no_fit["unjustified_material_count"], 1)

        reviewed = compare_contracts(
            src,
            dst,
            justifications={"field:price_cents": "explicit FX conversion approved by owner"},
        )
        self.assertEqual(reviewed["decision"], "review_required")
        self.assertEqual(reviewed["unjustified_material_count"], 0)
        self.assertIs(reviewed["auto_apply_allowed"], False)

        eff_src, eff_dst = _pair()
        eff_dst["effects"] = {"read_only": False, "side_effects": ["charge_card"]}
        self.assertEqual(compare_contracts(eff_src, eff_dst)["decision"], "no_fit")

        req_src, req_dst = _pair()
        req_dst["fields"]["itemId"]["required"] = False
        req_dst["errors"] = ["INVALID_INPUT"]
        diff_res = compare_contracts(req_src, req_dst)
        self.assertEqual(diff_res["decision"], "no_fit")
        self.assertEqual(diff_res["unjustified_material_count"], 2)

        imp_src, imp_dst = _pair()
        imp_dst["fields"]["itemId"]["effect_impact"] = True
        imp_res = compare_contracts(imp_src, imp_dst)
        self.assertEqual(imp_res["decision"], "no_fit")
        self.assertEqual(imp_res["unjustified_material_count"], 1)
        self.assertIn("effect_impact", imp_res["differences"][0]["attributes"])

        price_src, price_dst = _pair()
        price_dst["fields"]["priceCents"]["price_impact"] = False
        price_res = compare_contracts(price_src, price_dst)
        self.assertEqual(price_res["decision"], "no_fit")
        self.assertIn("price_impact", price_res["differences"][0]["attributes"])

        fmt_src, fmt_dst = _pair()
        fmt_src["fields"]["item_id"]["format"] = "uuid"
        fmt_res = compare_contracts(fmt_src, fmt_dst)
        self.assertEqual(fmt_res["decision"], "no_fit")
        self.assertIn("format", fmt_res["differences"][0]["attributes"])

    def test_vocabulary_and_message_are_material_even_without_impact_flags(self) -> None:
        key = "x-apifit-message"
        for left, right, attr in (
            ({"enum": ["joined", "left"]}, {"enum": ["idle", "active"]}, "enum"),
            ({"enum": ["joined", "left"]}, {"enum": ["joined", "held"]}, "enum"),
            ({"enum": ["joined"]}, {}, "enum"),
            ({}, {"enum": ["joined"]}, "enum"),
            ({"enum": [True]}, {"enum": [1]}, "enum"),
            ({"enum": []}, {"enum": []}, "enum"),
            ({"enum": ["left", "left"]}, {"enum": ["left", "left"]}, "enum"),
            ({key: "room.finished"}, {key: "call_leg.hangup"}, key),
            ({key: "room.finished"}, {}, key),
            ({}, {key: "room.finished"}, key),
        ):
            with self.subTest(left=left, right=right):
                src, dst = _pair()
                src["fields"]["item_id"].update(left)
                dst["fields"]["itemId"].update(right)
                original = copy.deepcopy((src, dst))
                result = compare_contracts(src, dst)
                self.assertEqual(result["decision"], "no_fit")
                self.assertEqual(result["differences"][0]["attributes"], [attr])
                review = compare_contracts(src, dst, justifications={"field:item_id": "manual review"})
                self.assertEqual(review["decision"], "review_required")
                self.assertEqual((src, dst), original)

    def test_vocabulary_order_is_irrelevant_for_json_values(self) -> None:
        src, dst = _pair()
        src["fields"]["item_id"]["enum"] = ["left", "joined"]
        dst["fields"]["itemId"]["enum"] = ["joined", "left"]
        self.assertEqual(compare_contracts(src, dst)["decision"], "mapped")


if __name__ == "__main__":
    unittest.main()
