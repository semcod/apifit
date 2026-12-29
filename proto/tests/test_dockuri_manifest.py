# SPDX-License-Identifier: Apache-2.0
"""Tests for operations/dockuri.json read-only catalog manifest."""

from __future__ import annotations

import importlib
import inspect
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROTO_DIR = ROOT / "proto"
MANIFEST_PATH = ROOT / "operations" / "dockuri.json"
SECRET_PATTERN = re.compile(
    r"(?:"
    + "gh" + r"p_|"
    + "github_" + r"pat_|"
    + "sk" + r"-[A-Za-z0-9_-]{12,}|"
    + "AK" + r"IA[0-9A-Z]{16}|"
    + "PRIV" + r"ATE KEY|"
    + r"bearer\s+[A-Za-z0-9._-]{16,})",
    re.IGNORECASE,
)


def _load_strict(path: Path) -> dict:
    def unique_object(pairs: list[tuple[str, object]]) -> dict:
        result: dict = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


class ApifitDockuriManifestTests(unittest.TestCase):
    def test_manifest_is_closed_read_only_and_secret_free(self) -> None:
        raw_text = MANIFEST_PATH.read_text(encoding="utf-8")
        self.assertIsNone(SECRET_PATTERN.search(raw_text))

        manifest = _load_strict(MANIFEST_PATH)
        self.assertEqual(manifest["schema"], "wellmanifest.dockuri/manifest/v1")
        self.assertEqual(manifest["app"], "semcod-apifit")
        self.assertEqual(manifest["repository"], "https://github.com/semcod/apifit")
        self.assertEqual(manifest["authority"], "catalog_only_no_execution_grant")
        self.assertIs(manifest["grants_execution_authority"], False)

        ops = manifest["operations"]
        self.assertEqual(len(ops), 5)
        ids = [op["id"] for op in ops]
        uris = [op["uri"] for op in ops]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(uris), len(set(uris)))

        for op in ops:
            self.assertTrue(op["uri"].startswith("proc://semcod-apifit/"))
            self.assertTrue(op["uri"].endswith("/v1"))
            self.assertTrue(op["effects"])
            self.assertTrue(set(op["effects"]).issubset({"pure", "read"}))
            self.assertEqual(op["inputSchema"]["type"], "object")
            self.assertIs(op["inputSchema"]["additionalProperties"], False)

    def test_runtime_refs_resolve_match_signatures_and_smoke_invoke(self) -> None:
        if str(PROTO_DIR) not in sys.path:
            sys.path.insert(0, str(PROTO_DIR))
        manifest = _load_strict(MANIFEST_PATH)
        resolved: dict[str, object] = {}
        for op in manifest["operations"]:
            rel_path, symbol = op["runtimeRef"].split(":", 1)
            self.assertTrue(rel_path.startswith("proto/apifit/"), rel_path)
            mod_name = rel_path.removeprefix("proto/").removesuffix(".py").replace("/", ".")
            module = importlib.import_module(mod_name)
            target = getattr(module, symbol, None)
            self.assertTrue(callable(target), f"{op['runtimeRef']} is not callable")
            params = set(inspect.signature(target).parameters)
            declared = set(op["inputSchema"]["properties"])
            required = set(op["inputSchema"]["required"])
            self.assertTrue(required.issubset(params))
            self.assertTrue(declared.issubset(params))
            resolved[op["id"]] = target

        fn = resolved["check_snapshot_completeness"]
        assert callable(fn)
        result = fn()
        self.assertIsInstance(result, dict)

    def _operation_by_id(self, op_id: str) -> dict:
        manifest = _load_strict(MANIFEST_PATH)
        for op in manifest["operations"]:
            if op["id"] == op_id:
                return op
        self.fail(f"missing operation {op_id}")

    def test_compare_contracts_output_schema_validates_live_decisions_and_rejects_authority_escalation(
        self,
    ) -> None:
        if str(PROTO_DIR) not in sys.path:
            sys.path.insert(0, str(PROTO_DIR))
        from apifit.field_compare import compare_contracts
        from jsonschema import Draft202012Validator

        op = self._operation_by_id("compare_contracts")
        validator = Draft202012Validator(op["outputSchema"])
        self.assertIs(op["outputSchema"]["additionalProperties"], False)

        base = {"fields": {"id": {"type": "string", "required": True}}}
        mapped = compare_contracts(base, base)
        self.assertEqual(mapped["decision"], "mapped")
        self.assertEqual(list(validator.iter_errors(mapped)), [])

        no_fit = compare_contracts(
            {"version": "1.0", **base},
            {"version": "2.0", **base},
        )
        self.assertEqual(no_fit["decision"], "no_fit")
        self.assertEqual(list(validator.iter_errors(no_fit)), [])

        review_required = compare_contracts(
            {"version": "1.0", **base},
            {"version": "2.0", **base},
            justifications={"envelope:version": "documented compatible projection"},
        )
        self.assertEqual(review_required["decision"], "review_required")
        self.assertEqual(list(validator.iter_errors(review_required)), [])

        unknown = compare_contracts(
            base,
            {"fields": {"id": {"type": "mystery_type", "required": True}}},
        )
        self.assertEqual(unknown["decision"], "unknown")
        self.assertEqual(list(validator.iter_errors(unknown)), [])

        for forged in (
            {**mapped, "auto_apply_allowed": True},
            {**mapped, "decision": "auto_execute"},
            {**mapped, "extra_field": "unexpected"},
        ):
            self.assertFalse(validator.is_valid(forged))

    def test_completeness_output_schemas_validate_live_results_and_reject_authority_escalation(
        self,
    ) -> None:
        if str(PROTO_DIR) not in sys.path:
            sys.path.insert(0, str(PROTO_DIR))
        from apifit.completeness import check_duplication_snapshot, check_snapshot_completeness
        from jsonschema import Draft202012Validator

        dup_op = self._operation_by_id("check_duplication_snapshot")
        dup_validator = Draft202012Validator(dup_op["outputSchema"])
        self.assertIs(dup_op["outputSchema"]["additionalProperties"], False)

        for expected_status, payload in (
            ("complete", {"files_scanned": 10, "status": "complete"}),
            ("incomplete", {"files_scanned": 0, "status": "complete"}),
            ("unknown", "not-a-dict"),
        ):
            res = check_duplication_snapshot(payload)
            self.assertEqual(res["status"], expected_status)
            self.assertEqual(list(dup_validator.iter_errors(res)), [])
        self.assertFalse(
            dup_validator.is_valid(
                {**check_duplication_snapshot({"files_scanned": 1}), "extra": True}
            )
        )

        snap_op = self._operation_by_id("check_snapshot_completeness")
        snap_validator = Draft202012Validator(snap_op["outputSchema"])
        self.assertIs(snap_op["outputSchema"]["additionalProperties"], False)

        no_ev = check_snapshot_completeness()
        self.assertEqual(no_ev["decision"], "unknown")
        self.assertEqual(list(snap_validator.iter_errors(no_ev)), [])

        incomplete = check_snapshot_completeness(
            duplication={"files_scanned": 2, "requested_files": 5, "status": "partial"},
            diagit={"incomplete": True, "status": "partial", "completed": 1, "total": 3},
            file_counts={"a": 5, "b": 4},
        )
        self.assertEqual(incomplete["decision"], "incomplete")
        self.assertEqual(list(snap_validator.iter_errors(incomplete)), [])

        complete = check_snapshot_completeness(
            duplication={"files_scanned": 5, "requested_files": 5, "status": "complete"},
            diagit={"incomplete": False, "status": "complete", "completed": 3, "total": 3},
            file_counts={"a": 5, "b": 5},
        )
        self.assertEqual(complete["decision"], "complete")
        self.assertEqual(list(snap_validator.iter_errors(complete)), [])

        for forged in (
            {**complete, "grants_execution_authority": True},
            {**complete, "auto_apply_allowed": True},
            {**complete, "extra_field": "unexpected"},
        ):
            self.assertFalse(snap_validator.is_valid(forged))


if __name__ == "__main__":
    unittest.main()
