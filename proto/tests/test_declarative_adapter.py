"""Tests for declarative dual-transport adapter parity and safety gates (AP-02)."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

PROTO_ROOT = Path(__file__).resolve().parents[1]
if str(PROTO_ROOT) not in sys.path:
    sys.path.insert(0, str(PROTO_ROOT))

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

    def test_disagreeing_contracts_never_reach_the_codecs(self) -> None:
        for left, right in (
            ({"enum": ["joined", "left"]}, {"enum": ["joined", "held"]}),
            ({"enum": ["joined", "left"]}, {"enum": ["active", "idle"]}),
            ({"x-apifit-message": "room.finished"}, {"x-apifit-message": "call_leg.hangup"}),
        ):
            with self.subTest(left=left, right=right):
                result = self._event(left, right, "joined")
                self._blocked(result, "no_fit")

    def _event(self, left: dict, right: dict, value: str) -> dict:
        field = {"type": "string", "required": True}
        return evaluate_dual_transport_adapter(
            {"fields": {"media_state": {**field, **left}}},
            {"fields": {"mediaState": {**field, **right}}},
            {"media_state": value},
        )

    def _blocked(self, result: dict, status: str) -> None:
        self.assertEqual(result["status"], status)
        self.assertFalse(result["parity"])
        self.assertEqual(result["transports"], {})
        self.assertFalse(result["sent_to_slm"])
        self.assertFalse(result["refactoring_triggered"])

    def test_vocabulary_survives_projection_and_both_codecs(self) -> None:
        left = {"enum": ["joined", "left"], "x-apifit-message": "room.state"}
        right = {**left, "enum": ["left", "joined"]}
        result = self._event(left, right, "left")
        self.assertEqual(result["status"], "parity_verified")
        self.assertEqual(result["transports"]["http"], {"mediaState": "left"})
        self.assertEqual(result["transports"]["uri"], {"mediaState": "left"})
        self._blocked(self._event(left, right, "held"), "invalid_fixture")

    def test_unprojectable_field_constraints_block_transport(self) -> None:
        for meta in ({"const": "joined"}, {"x-apifit-message": " "}, {"format": None}):
            with self.subTest(meta=meta):
                self._blocked(self._event(meta, meta, "joined"), "invalid_fixture")

    def test_unsupported_format_never_produces_parity(self) -> None:
        meta = {"format": "unregistered-audio-format"}
        result = self._event(meta, meta, "opaque")
        self._blocked(result, "invalid_fixture")
        self.assertEqual(result["reason"], "unsupported_format")

    def test_date_time_requires_a_working_checker(self) -> None:
        from jsonschema import FormatChecker

        meta = {"format": "date-time"}
        good = "2024-02-29T15:22:05.123456+02:00"
        for value in ("not-a-date", "2026-02-30T12:00:00Z", "2026-02-28T12:00:00"):
            with self.subTest(value=value):
                self._blocked(self._event(meta, meta, value), "invalid_fixture")
        result = self._event(meta, meta, good)
        if "date-time" in FormatChecker.checkers:
            self.assertEqual(result["status"], "parity_verified")
        else:
            self._blocked(result, "invalid_fixture")
            self.assertEqual(result["reason"], "unsupported_format")
        for registry in ({}, {"date-time": (lambda value: True, ())}):
            with patch.object(FormatChecker, "checkers", registry):
                result = self._event(meta, meta, good)
                self._blocked(result, "invalid_fixture")
                self.assertEqual(result["reason"], "unsupported_format")

    def test_pr_25_criterion_evidence_is_strict_pinned_and_hold(self) -> None:
        repo_root = PROTO_ROOT.parent
        evidence_path = repo_root / "docs" / "evidence" / "PR-25.json"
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
        self.assertEqual(doc["task_ref"], "semcod/apifit/ap-02")
        self.assertEqual(doc["repository"], "semcod/apifit")
        self.assertEqual(doc["pr_number"], 25)
        self.assertEqual(doc["merge_commit"], "8b6cf723e29714f8ed310ac05a83f071bb0c2c6b")
        self.assertEqual(doc["review_id"], "PRR_kwDOWWCkic8AAAABhIBqLQ")

        self.assertEqual(doc["head_sha"], "384b84841bf8ef10e0c1e419b1a28f0a6b67306a")
        self.assertEqual(doc["pr_url"], "https://github.com/semcod/apifit/pull/25")
        self.assertEqual(
            set(doc["fixture_files"]),
            {
                "proto/apifit/declarative_adapter.py",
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

        # Separately preserve the working-file check from the evidence publication.
        # This version first appeared on main in PR #26.
        current = repo_root / "proto/apifit/declarative_adapter.py"
        self.assertEqual(
            hashlib.sha256(current.read_bytes()).hexdigest(),
            "4603c655a52cf0b1e64a0b2e270793231fb50a31c0e144d800c2a5ba46cf2490",
        )

        records = doc["evidence_records"]
        expected_digests = {
            "semcod/apifit/ap-02#primary:66c31ca9ba5a191c": (
                "66c31ca9ba5a191cbda8ffd2649f8f005eb2781dbd662ebee871d996fdaa2eba"
            ),
            "semcod/apifit/ap-02#r611-residual:9679bc5b199a161f": (
                "9679bc5b199a161f799227717b00b4f414ff31213b19e29cb9ff5d3969a3d49e"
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


if __name__ == "__main__":
    unittest.main()
