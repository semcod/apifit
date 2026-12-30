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
        self.assertEqual(len(ops), 6)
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

        invalid_counts = check_snapshot_completeness(
            file_counts={"a": True, "b": "bad", "c": None}
        )
        self.assertEqual(invalid_counts["decision"], "unknown")
        self.assertEqual(list(snap_validator.iter_errors(invalid_counts)), [])

        for forged in (
            {**complete, "grants_execution_authority": True},
            {**complete, "auto_apply_allowed": True},
            {**complete, "extra_field": "unexpected"},
            {
                **complete,
                "checks": {
                    **complete["checks"],
                    "duplication": {**complete["checks"]["duplication"], "extra": True},
                },
            },
            {
                **complete,
                "checks": {
                    **complete["checks"],
                    "diagit": {**complete["checks"]["diagit"], "extra": True},
                },
            },
            {
                **incomplete,
                "checks": {
                    **incomplete["checks"],
                    "duplication": {
                        **incomplete["checks"]["duplication"],
                        "findings": [
                            {**incomplete["checks"]["duplication"]["findings"][0], "extra": True}
                        ],
                    },
                },
            },
        ):
            self.assertFalse(snap_validator.is_valid(forged))

    def test_frontend_output_schemas_validate_live_results_and_reject_authority_escalation(
        self,
    ) -> None:
        if str(PROTO_DIR) not in sys.path:
            sys.path.insert(0, str(PROTO_DIR))
        from apifit.frontend_contract import (
            FRONTEND_CONTRACT_SCHEMA,
            validate_frontend_manifest,
            verify_frontend_fixture,
        )
        from jsonschema import Draft202012Validator

        manifest_data = _load_strict(MANIFEST_PATH)
        for op in manifest_data["operations"]:
            out_schema = op.get("outputSchema")
            self.assertIsInstance(out_schema, dict)
            self.assertIs(out_schema.get("additionalProperties"), False)
            self.assertTrue(out_schema.get("required"))
            self.assertTrue(out_schema.get("properties"))
            Draft202012Validator.check_schema(out_schema)

        frontend_manifest = {
            "schema": FRONTEND_CONTRACT_SCHEMA,
            "app_id": "dockuri.demo",
            "version": "0.1.0",
            "runtime_ref": "urn:dockuri:runtime:demo:0.1.0",
            "render_mode": "html",
            "locales": ["en"],
            "themes": ["dark"],
            "execution_authority": False,
            "acceptance_granted": False,
            "adapters": [
                {
                    "adapter_id": "status_read",
                    "protocol": "rest_openapi",
                    "adapter_version": "1.0.0",
                    "process_uri": "uriprocess://demo/status/read",
                    "inputs_urn": "urn:urifront:demo:status-read:in:v1",
                    "logic_urn": "urn:urifront:demo:status-read:logic:v1",
                    "outputs_urn": "urn:urifront:demo:status-read:out:v1",
                    "operation_kind": "read",
                    "idempotency_key_required": False,
                    "input_schema": {
                        "type": "object",
                        "required": ["org"],
                        "properties": {"org": {"type": "string"}},
                        "additionalProperties": False,
                    },
                    "output_schema": {
                        "type": "object",
                        "required": ["ok"],
                        "properties": {"ok": {"type": "boolean"}},
                        "additionalProperties": False,
                    },
                }
            ],
            "views": [
                {
                    "view_id": "status_view",
                    "view_urn": "urn:urifront:demo:view:status:v1",
                    "component_urn": "urn:urifront:demo:component:status:v1",
                    "style_urn": "urn:urifront:demo:style:dark:v1",
                    "states": ["loading", "ready", "empty", "error"],
                    "allowed_adapters": ["status_read"],
                    "organization_scoped": True,
                    "cache_policy": "org_scoped_read_only",
                }
            ],
        }

        mf_op = self._operation_by_id("validate_frontend_manifest")
        mf_validator = Draft202012Validator(mf_op["outputSchema"])
        mf_res = validate_frontend_manifest(frontend_manifest)
        self.assertIs(mf_res["valid"], True)
        mf_json = json.loads(json.dumps(mf_res))
        self.assertEqual(list(mf_validator.iter_errors(mf_json)), [])
        for forged in (
            {**mf_json, "execution_authority": True},
            {**mf_json, "acceptance_granted": True},
            {**mf_json, "production_gate": "PASS"},
            {**mf_json, "extra_field": "unexpected"},
        ):
            self.assertFalse(mf_validator.is_valid(forged))

        fx_op = self._operation_by_id("verify_frontend_fixture")
        fx_validator = Draft202012Validator(fx_op["outputSchema"])
        valid_fixture = {
            "view_id": "status_view",
            "adapter_id": "status_read",
            "state": "ready",
            "locale": "en",
            "theme": "dark",
            "actor_org_id": "org-1",
            "resource_org_id": "org-1",
            "input_payload": {"org": "org-1"},
            "output_payload": {"ok": True},
            "events": [],
        }
        verified = verify_frontend_fixture(frontend_manifest, valid_fixture)
        self.assertEqual(verified["status"], "verified")
        self.assertIs(verified["valid"], True)
        self.assertEqual(list(fx_validator.iter_errors(verified)), [])

        invalid_fixture = {**valid_fixture, "resource_org_id": "org-2"}
        rejected = verify_frontend_fixture(frontend_manifest, invalid_fixture)
        self.assertEqual(rejected["status"], "rejected")
        self.assertIs(rejected["valid"], False)
        self.assertEqual(list(fx_validator.iter_errors(rejected)), [])

        for forged in (
            {**verified, "execution_authority": True},
            {**verified, "acceptance_granted": True},
            {**verified, "production_gate": "PASS"},
            {**verified, "status": "approved"},
            {**verified, "extra_field": "unexpected"},
        ):
            self.assertFalse(fx_validator.is_valid(forged))

    def test_evaluate_compat_gate_output_schema_validates_live_verdicts_and_rejects_escalation(
        self,
    ) -> None:
        if str(PROTO_DIR) not in sys.path:
            sys.path.insert(0, str(PROTO_DIR))
        from apifit.compat_gate import evaluate_compat_gate
        from jsonschema import Draft202012Validator

        op = self._operation_by_id("evaluate_compat_gate")
        validator = Draft202012Validator(op["outputSchema"])
        self.assertIs(op["outputSchema"]["additionalProperties"], False)

        rev_a = "05d0dd75b1890e571971b5e6c812b66644a072c1"
        rev_b = "f78043835e63bfb6c3633699285bb7d20672ed12"
        contract_ok = {
            "fields": {
                "status": {"type": "string", "enum": ["PASS", "UNKNOWN"], "required": True},
            }
        }
        contract_fail = {
            "fields": {
                "status": {"type": "string", "enum": ["FAIL", "PASS", "UNKNOWN"], "required": True},
            }
        }

        res_pass = evaluate_compat_gate(
            {"repository": "wellmanifest/report", "revision": rev_a, "contracts": {"c1": contract_ok}},
            {"repository": "wellmanifest/validation-attestation", "revision": rev_b, "contracts": {"c1": contract_ok}},
        )
        self.assertEqual(res_pass["gate_decision"], "pass")
        self.assertEqual(list(validator.iter_errors(res_pass)), [])

        res_block = evaluate_compat_gate(
            {"repository": "wellmanifest/report", "revision": rev_a, "contracts": {"c1": contract_fail}},
            {"repository": "wellmanifest/validation-attestation", "revision": rev_b, "contracts": {"c1": contract_ok}},
        )
        self.assertEqual(res_block["gate_decision"], "block")
        self.assertEqual(list(validator.iter_errors(res_block)), [])

        res_hold = evaluate_compat_gate(
            {"repository": "wellmanifest/report", "revision": "invalid-pin", "contracts": {"c1": contract_ok}},
            {"repository": "wellmanifest/validation-attestation", "revision": rev_b, "contracts": {"c1": contract_ok}},
        )
        self.assertEqual(res_hold["gate_decision"], "hold_unknown")
        self.assertEqual(list(validator.iter_errors(res_hold)), [])

        for forged in (
            {**res_pass, "auto_apply_allowed": True},
            {**res_pass, "grants_authority": True},
            {**res_pass, "advisory_only": False},
            {**res_pass, "gate_decision": "approved"},
            {**res_pass, "extra_field": "unexpected"},
        ):
            self.assertFalse(validator.is_valid(forged))

    def test_all_schemas_are_recursively_closed(self) -> None:
        manifest = _load_strict(MANIFEST_PATH)
        issues: list[str] = []
        forbidden_ref_keys = ("$ref", "$recursiveRef", "$dynamicRef")

        def _scan(schema: object, path: str) -> None:
            if not isinstance(schema, dict):
                return
            for ref_key in forbidden_ref_keys:
                if ref_key in schema:
                    issues.append(f"{path}: forbidden {ref_key} for CoTutorial repo-registry compatibility")
            raw_type = schema.get("type")
            if isinstance(raw_type, list):
                types = [t for t in raw_type if isinstance(t, str)]
            elif isinstance(raw_type, str):
                types = [raw_type]
            else:
                types = []
            if "object" in types:
                additional = schema.get("additionalProperties")
                typed_map = isinstance(additional, dict) and bool(additional.get("type"))
                if additional is not False and not typed_map:
                    issues.append(f"{path}: open object additionalProperties={additional!r}")
                for prop_name, prop_schema in (schema.get("properties") or {}).items():
                    _scan(prop_schema, f"{path}.properties.{prop_name}")
                if isinstance(additional, dict) and additional.get("type") == "object":
                    _scan(additional, f"{path}.additionalProperties")
            if "array" in types:
                items = schema.get("items")
                if not isinstance(items, dict):
                    issues.append(f"{path}: array missing items schema")
                else:
                    _scan(items, f"{path}.items")
            for branch_key in ("anyOf", "oneOf", "allOf"):
                for idx, branch in enumerate(schema.get(branch_key) or []):
                    _scan(branch, f"{path}.{branch_key}[{idx}]")

        for op in manifest["operations"]:
            _scan(op["inputSchema"], f"{op['id']}.inputSchema")
            _scan(op["outputSchema"], f"{op['id']}.outputSchema")

        self.assertEqual(issues, [])


if __name__ == "__main__":
    unittest.main()
