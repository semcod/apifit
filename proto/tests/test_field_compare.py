"""Tests for field, unit, requiredness, error, and effect comparison with no-fit (AP-01)."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

PROTO_ROOT = Path(__file__).resolve().parents[1]
if str(PROTO_ROOT) not in sys.path:
    sys.path.insert(0, str(PROTO_ROOT))

from apifit.field_compare import compare_contracts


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

    def test_envelope_mismatch_returns_no_fit_fail_closed(self) -> None:
        src, dst = _pair()
        src.update(
            {
                "version": "1.0.0",
                "transport": "uribus",
                "scope": "public-redacted",
                "privacy": "digests-only",
                "source": "owner-local",
            }
        )
        dst.update(
            {
                "version": "2.0.0",
                "transport": "http-external",
                "scope": "private-raw",
                "privacy": "raw-source",
                "source": "untrusted",
            }
        )
        res = compare_contracts(src, dst)
        self.assertEqual(res["decision"], "no_fit")
        self.assertEqual(res["unjustified_material_count"], 5)
        self.assertEqual(
            [d["aspect"] for d in res["differences"]],
            [
                "envelope:version",
                "envelope:transport",
                "envelope:scope",
                "envelope:privacy",
                "envelope:source",
            ],
        )
        self.assertTrue(all(d["kind"] == "envelope_mismatch" for d in res["differences"]))
        self.assertIs(res["auto_apply_allowed"], False)

    def test_envelope_missing_or_blank_returns_unknown_and_matching_maps(self) -> None:
        src, dst = _pair()
        strict_missing = compare_contracts(src, dst, require_envelope=True)
        self.assertEqual(strict_missing["decision"], "unknown")
        self.assertEqual(strict_missing["unjustified_material_count"], 5)
        self.assertTrue(all(d["kind"] == "envelope_unknown" for d in strict_missing["differences"]))

        partial_src, partial_dst = _pair()
        partial_src["scope"] = "owner-only"
        partial = compare_contracts(partial_src, partial_dst)
        self.assertEqual(partial["decision"], "unknown")
        self.assertEqual(partial["differences"][0]["aspect"], "envelope:scope")

        envelope = {
            "version": "1.0.0",
            "transport": "uribus",
            "scope": "public-redacted",
            "privacy": "digests-only",
            "source": "owner-local",
        }
        ok_src, ok_dst = _pair()
        ok_src.update(envelope)
        ok_dst.update(envelope)
        matched = compare_contracts(ok_src, ok_dst, require_envelope=True)
        self.assertEqual(matched["decision"], "mapped")
        self.assertEqual(matched["differences"], [])

        # Conflict takes precedence over unknown -> no_fit
        conflict_src, conflict_dst = _pair()
        conflict_src.update({"scope": "public-redacted"})
        conflict_dst.update({"scope": "private-raw"})
        conflict = compare_contracts(conflict_src, conflict_dst, require_envelope=True)
        self.assertEqual(conflict["decision"], "no_fit")

    def test_unit_whitespace_and_blank_normalization_and_case_sensitivity(self) -> None:
        # Whitespace trimmed -> mapped
        src, dst = _pair()
        src["fields"]["price_cents"]["unit"] = " ms "
        dst["fields"]["priceCents"]["unit"] = "ms"
        before = copy.deepcopy((src, dst))
        res = compare_contracts(src, dst)
        self.assertEqual((src, dst), before)
        self.assertEqual(res["decision"], "mapped")
        self.assertEqual(res["differences"], [])

        # Blank, whitespace-only, and None match missing unit
        for blank in ("", "   ", None):
            with self.subTest(blank=blank):
                s, d = _pair()
                s["fields"]["item_id"]["unit"] = blank
                d["fields"]["itemId"].pop("unit", None)
                before = copy.deepcopy((s, d))
                r = compare_contracts(s, d)
                self.assertEqual((s, d), before)
                self.assertEqual(r["decision"], "mapped")

        # Case sensitivity preserved -> no_fit
        s, d = _pair()
        s["fields"]["item_id"]["unit"] = "ms"
        d["fields"]["itemId"]["unit"] = "MS"
        r = compare_contracts(s, d)
        self.assertEqual(r["decision"], "no_fit")
        self.assertEqual(r["differences"][0]["attributes"], ["unit"])

        # Present vs missing -> no_fit
        s, d = _pair()
        s["fields"]["item_id"]["unit"] = "ms"
        d["fields"]["itemId"].pop("unit", None)
        r = compare_contracts(s, d)
        self.assertEqual(r["decision"], "no_fit")
        self.assertEqual(r["differences"][0]["attributes"], ["unit"])

        # Fail-closed non-string and strict bool/int equality
        for left, right in ((1, None), (True, 1)):
            with self.subTest(left=left, right=right):
                s, d = _pair()
                s["fields"]["item_id"]["unit"] = left
                d["fields"]["itemId"]["unit"] = right
                r = compare_contracts(s, d)
                self.assertEqual(r["decision"], "no_fit")
                self.assertEqual(r["differences"][0]["attributes"], ["unit"])

    def test_array_items_unit_mismatch_returns_no_fit_and_supports_review(self) -> None:
        # Array items.unit mismatch surfaced as attribute "unit"
        src, dst = _pair()
        src["fields"]["samples"] = {"type": "array", "items": {"type": "number", "unit": "ms"}}
        dst["fields"]["samples"] = {"type": "array", "items": {"type": "number", "unit": "s"}}
        before = copy.deepcopy((src, dst))
        res = compare_contracts(src, dst)
        self.assertEqual((src, dst), before)
        self.assertEqual(res["decision"], "no_fit")
        self.assertEqual(res["differences"][0]["aspect"], "field:samples")
        self.assertEqual(res["differences"][0]["attributes"], ["unit"])
        self.assertEqual(res["differences"][0]["source"], {"unit": "ms"})
        self.assertEqual(res["differences"][0]["target"], {"unit": "s"})

        # Justified review_required keeps auto_apply_allowed False
        reviewed = compare_contracts(
            src,
            dst,
            justifications={"field:samples": "scale seconds to milliseconds"},
        )
        self.assertEqual(reviewed["decision"], "review_required")
        self.assertIs(reviewed["auto_apply_allowed"], False)

        # Whitespace trimmed on items.unit -> mapped
        s, d = _pair()
        s["fields"]["samples"] = {"type": "array", "items": {"type": "number", "unit": " ms "}}
        d["fields"]["samples"] = {"type": "array", "items": {"type": "number", "unit": "ms"}}
        self.assertEqual(compare_contracts(s, d)["decision"], "mapped")

        # items.x-unit fallback matches items.unit
        s, d = _pair()
        s["fields"]["samples"] = {"type": "array", "items": {"type": "number", "x-unit": "ms"}}
        d["fields"]["samples"] = {"type": "array", "items": {"type": "number", "unit": "ms"}}
        self.assertEqual(compare_contracts(s, d)["decision"], "mapped")

        # Matching top-level unit with differing items.unit reports "items.unit"
        s, d = _pair()
        s["fields"]["samples"] = {
            "type": "array",
            "unit": "batch",
            "items": {"type": "number", "unit": "ms"},
        }
        d["fields"]["samples"] = {
            "type": "array",
            "unit": "batch",
            "items": {"type": "number", "unit": "s"},
        }
        before = copy.deepcopy((s, d))
        r = compare_contracts(s, d)
        self.assertEqual((s, d), before)
        self.assertEqual(r["decision"], "no_fit")
        self.assertEqual(r["differences"][0]["attributes"], ["items.unit"])
        self.assertEqual(r["differences"][0]["source"], {"items.unit": "ms"})
        self.assertEqual(r["differences"][0]["target"], {"items.unit": "s"})
        reviewed_items = compare_contracts(
            s,
            d,
            justifications={"field:samples": "element unit conversion verified"},
        )
        self.assertEqual(reviewed_items["decision"], "review_required")
        self.assertIs(reviewed_items["auto_apply_allowed"], False)

    def test_unknown_field_type_stays_unknown_and_conflict_takes_precedence(self) -> None:
        for bad_type in ("decimal", None, ["string", "mystery"], [], ["string", "string"]):
            with self.subTest(bad_type=bad_type):
                src, dst = _pair()
                src["fields"]["price_cents"]["type"] = bad_type
                dst["fields"]["priceCents"]["type"] = bad_type
                res = compare_contracts(src, dst)
                self.assertEqual(res["decision"], "unknown")
                self.assertEqual(res["differences"][0]["kind"], "field_unknown_type")
                self.assertEqual(res["differences"][0]["attributes"], ["type"])
                self.assertIs(res["auto_apply_allowed"], False)

        # Missing type attribute stays unknown
        src, dst = _pair()
        del src["fields"]["item_id"]["type"]
        res = compare_contracts(src, dst)
        self.assertEqual(res["decision"], "unknown")
        self.assertEqual(res["differences"][0]["kind"], "field_unknown_type")

        # Unknown type combined with hard conflict yields no_fit
        src, dst = _pair()
        src["fields"]["price_cents"]["type"] = "decimal"
        src["version"] = "1.0.0"
        dst["version"] = "2.0.0"
        res = compare_contracts(src, dst)
        self.assertEqual(res["decision"], "no_fit")
        self.assertEqual({d["kind"] for d in res["differences"]}, {"field_unknown_type", "envelope_mismatch"})

    def test_boolean_vs_number_and_missing_vs_null_are_no_fit(self) -> None:
        # Type boolean vs number / integer
        for num_type in ("number", "integer"):
            with self.subTest(num_type=num_type):
                src, dst = _pair()
                src["fields"]["item_id"]["type"] = "boolean"
                dst["fields"]["itemId"]["type"] = num_type
                res = compare_contracts(src, dst)
                self.assertEqual(res["decision"], "no_fit")
                self.assertIn("type", res["differences"][0]["attributes"])

        # Strict boolean flags reject 1/0 coercion
        for attr, bad_val in (("required", 1), ("price_impact", 1), ("effect_impact", 0)):
            with self.subTest(attr=attr, bad_val=bad_val):
                src, dst = _pair()
                if attr == "effect_impact":
                    src["fields"]["item_id"][attr] = False
                    dst["fields"]["itemId"][attr] = bad_val
                else:
                    src["fields"]["price_cents"][attr] = True
                    dst["fields"]["priceCents"][attr] = bad_val
                res = compare_contracts(src, dst)
                self.assertEqual(res["decision"], "no_fit")
                self.assertIn(attr, res["differences"][0]["attributes"])

        # Missing attribute vs explicit None (null)
        for attr in ("format", "required", "nullable"):
            with self.subTest(missing_vs_null=attr):
                src, dst = _pair()
                if attr == "required":
                    src["fields"]["item_id"][attr] = None
                    dst["fields"]["itemId"].pop(attr, None)
                else:
                    src["fields"]["item_id"][attr] = None
                res = compare_contracts(src, dst)
                self.assertEqual(res["decision"], "no_fit")
                self.assertIn(attr, res["differences"][0]["attributes"])

        # Nullable true vs missing
        src, dst = _pair()
        src["fields"]["item_id"]["nullable"] = True
        self.assertEqual(compare_contracts(src, dst)["decision"], "no_fit")

        # Union ["string", "null"] vs "string" -> no_fit; reordered union -> mapped
        src, dst = _pair()
        src["fields"]["item_id"]["type"] = ["string", "null"]
        dst["fields"]["itemId"]["type"] = "string"
        self.assertEqual(compare_contracts(src, dst)["decision"], "no_fit")

        dst["fields"]["itemId"]["type"] = ["null", "string"]
        self.assertEqual(compare_contracts(src, dst)["decision"], "mapped")

    def test_pr_33_criterion_evidence_is_strict_pinned_and_hold(self) -> None:
        repo_root = PROTO_ROOT.parent
        evidence_path = repo_root / "docs" / "evidence" / "PR-33.json"
        raw = evidence_path.read_text(encoding="utf-8")
        self.assertNotIn("/home/", raw)
        self.assertNotIn("/Users/", raw)

        def unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
            out: dict[str, object] = {}
            for key, value in pairs:
                if key in out:
                    raise ValueError(f"duplicate JSON key: {key}")
                out[key] = value
            return out

        doc = json.loads(raw, object_pairs_hook=unique_object)
        self.assertEqual(doc["schema"], "wellmanifest.urg/criterion-evidence-record/v1alpha1")
        self.assertEqual(doc["task_ref"], "semcod/apifit/ap-01")
        self.assertEqual(doc["repository"], "semcod/apifit")
        self.assertEqual(doc["pr_number"], 33)
        self.assertEqual(doc["merge_commit"], "6b1fda6273a856ffced6f24e29b0ef83d99f6e57")
        self.assertEqual(doc["review_id"], "PRR_kwDOWWCkic8AAAABhV0iSw")

        self.assertEqual(doc["head_sha"], "b8393e2127372e946f30095c60b8dd6cf1ec0658")
        self.assertEqual(doc["pr_url"], "https://github.com/semcod/apifit/pull/33")
        self.assertEqual(
            set(doc["fixture_files"]),
            {
                "proto/apifit/field_compare.py",
            },
        )
        for rel_path, expected_sha in doc["fixture_files"].items():
            # Read the file as merged, even if a later commit changed it.
            ref = doc["merge_commit"] + ":" + rel_path
            source = subprocess.check_output(
                ["git", "--no-replace-objects", "cat-file", "blob", ref],
                cwd=repo_root,
                env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
            )
            self.assertEqual(hashlib.sha256(source).hexdigest(), expected_sha, ref)

        # Separately preserve the PR #41 (ticket-040) blob check from evidence publication.
        pr41_ref = "9c6d516a482c5b95d3ed2b1ac0ee97f1fc195ad5:proto/apifit/field_compare.py"
        pr41_source = subprocess.check_output(
            ["git", "--no-replace-objects", "cat-file", "blob", pr41_ref],
            cwd=repo_root,
            env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
        )
        self.assertEqual(
            hashlib.sha256(pr41_source).hexdigest(),
            "d9fd81513b47d94e1b0ca14217c15c2d36c7aabed0bb1e41426db0d1d9c56e7c",
            pr41_ref,
        )

        records = doc["evidence_records"]
        expected_digests = {
            "semcod/apifit/ap-01#primary:1023a51591824c08": (
                "1023a51591824c0881f758c7573d16e928eaa5a864019a90d6676527863bae6b"
            ),
            "semcod/apifit/ap-01#r611-residual:e28392bdf9cf1a76": (
                "e28392bdf9cf1a76cba6448284b2f47ecda9f8dcf19622a856e4d55750821138"
            ),
        }
        self.assertEqual(len(records), len(expected_digests))
        self.assertEqual({rec["criterion_id"] for rec in records}, set(expected_digests))
        for rec in records:
            self.assertEqual(rec["criterion_version"], 1)
            expected_source = doc["pr_url"].removeprefix("https://") + "@" + doc["merge_commit"]
            self.assertEqual(rec["source"], expected_source)
            self.assertEqual(rec["criterion_sha256"], expected_digests[rec["criterion_id"]])
            self.assertNotEqual(rec["actor"], rec["verifier_actor"])
            self.assertIs(rec["authority"], False)
            self.assertIs(rec["acceptance_granted"], False)
            self.assertEqual(rec["production_gate"], "HOLD")


    def test_empty_contracts_fail_closed_to_unknown(self) -> None:
        from jsonschema import Draft202012Validator

        manifest = json.loads((PROTO_ROOT.parent / "operations" / "dockuri.json").read_text(encoding="utf-8"))
        out_schema = next(op["outputSchema"] for op in manifest["operations"] if op["id"] == "compare_contracts")
        validator = Draft202012Validator(out_schema)

        empty_both = compare_contracts({}, {})
        validator.validate(empty_both)
        self.assertEqual(empty_both["decision"], "unknown")
        self.assertEqual(empty_both["unjustified_material_count"], 1)
        self.assertEqual(empty_both["differences"][0]["kind"], "contract_fields_empty")
        self.assertIs(empty_both["auto_apply_allowed"], False)

        empty_fields = compare_contracts({"fields": {}}, {"fields": {}})
        validator.validate(empty_fields)
        self.assertEqual(empty_fields["decision"], "unknown")
        self.assertEqual(empty_fields["unjustified_material_count"], 1)
        self.assertIs(empty_fields["auto_apply_allowed"], False)

        justified = compare_contracts({}, {}, justifications={"contract:fields": "marker contract"})
        validator.validate(justified)
        self.assertEqual(justified["decision"], "review_required")
        self.assertEqual(justified["unjustified_material_count"], 0)
        self.assertIs(justified["auto_apply_allowed"], False)

        conflict = compare_contracts({"version": "2.0.0"}, {"version": "1.0.0"})
        validator.validate(conflict)
        self.assertEqual(conflict["decision"], "no_fit")
        self.assertEqual({d["kind"] for d in conflict["differences"]}, {"contract_fields_empty", "envelope_mismatch"})
        self.assertIs(conflict["auto_apply_allowed"], False)


    def test_const_drift_and_authority_escalation_are_no_fit(self) -> None:
        from jsonschema import Draft202012Validator

        manifest = json.loads((PROTO_ROOT.parent / "operations" / "dockuri.json").read_text(encoding="utf-8"))
        out_schema = next(op["outputSchema"] for op in manifest["operations"] if op["id"] == "compare_contracts")
        validator = Draft202012Validator(out_schema)

        base = {
            "fields": {
                "authority": {"type": "boolean", "required": True, "const": False},
                "production_gate": {"type": "string", "required": True, "const": "HOLD"},
            }
        }
        matched = compare_contracts(base, base)
        validator.validate(matched)
        self.assertEqual(matched["decision"], "mapped")
        self.assertEqual(matched["differences"], [])
        self.assertIs(matched["auto_apply_allowed"], False)

        escalated = compare_contracts(
            {
                "fields": {
                    "authority": {"type": "boolean", "required": True, "const": True},
                    "production_gate": {"type": "string", "required": True, "const": "GO"},
                }
            },
            base,
        )
        validator.validate(escalated)
        self.assertEqual(escalated["decision"], "no_fit")
        self.assertEqual(escalated["unjustified_material_count"], 2)
        self.assertTrue(all("const" in d["attributes"] for d in escalated["differences"]))
        self.assertIs(escalated["auto_apply_allowed"], False)

        for left_c, right_c, val_type in ((False, 0, "boolean"), (True, 1, "boolean")):
            with self.subTest(left_c=left_c, right_c=right_c):
                res = compare_contracts(
                    {"fields": {"flag": {"type": val_type, "required": True, "const": left_c}}},
                    {"fields": {"flag": {"type": val_type, "required": True, "const": right_c}}},
                )
                validator.validate(res)
                self.assertEqual(res["decision"], "no_fit")
                self.assertIn("const", res["differences"][0]["attributes"])

        removed = compare_contracts(
            {"fields": {"production_gate": {"type": "string", "required": True, "const": "HOLD"}}},
            {"fields": {"production_gate": {"type": "string", "required": True}}},
        )
        validator.validate(removed)
        self.assertEqual(removed["decision"], "no_fit")
        self.assertIn("const", removed["differences"][0]["attributes"])

        added = compare_contracts(
            {"fields": {"production_gate": {"type": "string", "required": True}}},
            {"fields": {"production_gate": {"type": "string", "required": True, "const": "HOLD"}}},
        )
        validator.validate(added)
        self.assertEqual(added["decision"], "no_fit")
        self.assertIn("const", added["differences"][0]["attributes"])

        justified = compare_contracts(
            {"fields": {"production_gate": {"type": "string", "required": True, "const": "GO"}}},
            {"fields": {"production_gate": {"type": "string", "required": True, "const": "HOLD"}}},
            justifications={"field:production_gate": "reviewed gate transition"},
        )
        validator.validate(justified)
        self.assertEqual(justified["decision"], "review_required")
        self.assertIs(justified["auto_apply_allowed"], False)


    def test_one_sided_field_unknown_type_and_non_bool_flags_fail_closed(self) -> None:
        from jsonschema import Draft202012Validator

        manifest = json.loads((PROTO_ROOT.parent / "operations" / "dockuri.json").read_text(encoding="utf-8"))
        out_schema = next(op["outputSchema"] for op in manifest["operations"] if op["id"] == "compare_contracts")
        validator = Draft202012Validator(out_schema)

        base = {"fields": {"a": {"type": "string", "required": True}}}
        for extra in ({"type": "not_a_type", "required": False}, {"required": False}):
            with self.subTest(side="source_only", extra=extra):
                res = compare_contracts({"fields": {"a": {"type": "string", "required": True}, "b": extra}}, base)
                validator.validate(res)
                self.assertEqual(res["decision"], "unknown")
                self.assertIn("field_unknown_type", {d["kind"] for d in res["differences"]})
                self.assertIs(res["auto_apply_allowed"], False)
            with self.subTest(side="target_only", extra=extra):
                res = compare_contracts(base, {"fields": {"a": {"type": "string", "required": True}, "b": extra}})
                validator.validate(res)
                self.assertEqual(res["decision"], "unknown")
                self.assertIn("field_unknown_type", {d["kind"] for d in res["differences"]})
                self.assertIs(res["auto_apply_allowed"], False)

        valid_opt = compare_contracts(
            {"fields": {"a": {"type": "string", "required": True}, "b": {"type": "string", "required": False}}},
            base,
        )
        validator.validate(valid_opt)
        self.assertEqual(valid_opt["decision"], "mapped")
        self.assertIs(valid_opt["auto_apply_allowed"], False)

        for flag_name, bad_val in (("required", 0), ("price_impact", "false")):
            with self.subTest(flag_name=flag_name, bad_val=bad_val):
                extra_meta = {"type": "string", flag_name: bad_val}
                res = compare_contracts(
                    {"fields": {"a": {"type": "string", "required": True}, "b": extra_meta}},
                    base,
                )
                validator.validate(res)
                self.assertEqual(res["decision"], "no_fit")
                self.assertIs(res["differences"][0]["material"], True)
                self.assertIs(res["auto_apply_allowed"], False)


    def test_errors_and_effects_strict_validation_and_bool_int_parity(self) -> None:
        from jsonschema import Draft202012Validator

        manifest = json.loads((PROTO_ROOT.parent / "operations" / "dockuri.json").read_text(encoding="utf-8"))
        out_schema = next(op["outputSchema"] for op in manifest["operations"] if op["id"] == "compare_contracts")
        validator = Draft202012Validator(out_schema)

        base = {"fields": {"a": {"type": "string", "required": True}}}
        for bad_spec in (
            {**base, "errors": "E1"},
            {**base, "errors": [1, "a"]},
            {**base, "errors": [""]},
            {**base, "effects": ["write"]},
        ):
            with self.subTest(bad_spec=bad_spec):
                with self.assertRaisesRegex(ValueError, "invalid_contract"):
                    compare_contracts(bad_spec, base)

        eff_drift = compare_contracts(
            {**base, "effects": {"write": True}},
            {**base, "effects": {"write": 1}},
        )
        validator.validate(eff_drift)
        self.assertEqual(eff_drift["decision"], "no_fit")
        self.assertEqual(eff_drift["differences"][0]["kind"], "effect_mismatch")
        self.assertIs(eff_drift["auto_apply_allowed"], False)


if __name__ == "__main__":
    unittest.main()
