"""Tests for fail-closed P01 snapshot completeness checks."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

PROTO_ROOT = Path(__file__).resolve().parents[1]
if str(PROTO_ROOT) not in sys.path:
    sys.path.insert(0, str(PROTO_ROOT))

from apifit.completeness import (  # noqa: E402
    SCHEMA,
    check_diagit_audit,
    check_duplication_snapshot,
    check_snapshot_completeness,
)


class TestCompleteness(unittest.TestCase):
    def test_projan_false_clean_zero_scanned(self) -> None:
        result = check_duplication_snapshot({"dup_groups": 0, "files_scanned": 0})
        self.assertEqual(result["status"], "incomplete")
        self.assertIs(result["complete"], False)
        self.assertEqual(result["files_scanned"], 0)
        codes = {f["code"] for f in result["findings"]}
        self.assertIn("P01-FALSE-CLEAN-ZERO-SCANNED", codes)

    def test_projan_nested_stats_files_scanned(self) -> None:
        zero = check_duplication_snapshot({"stats": {"files_scanned": 0}})
        self.assertEqual(zero["status"], "incomplete")
        self.assertIs(zero["complete"], False)
        self.assertIn("P01-FALSE-CLEAN-ZERO-SCANNED", {f["code"] for f in zero["findings"]})

        partial = check_duplication_snapshot(
            {"stats": {"files_scanned": 18}, "requested_files": 22}
        )
        self.assertEqual(partial["status"], "incomplete")
        self.assertIs(partial["complete"], False)
        self.assertIn("P01-PARTIAL-COVERAGE", {f["code"] for f in partial["findings"]})

        complete = check_duplication_snapshot(
            {"stats": {"files_scanned": 22}, "requested_files": 22}
        )
        self.assertEqual(complete["status"], "complete")
        self.assertIs(complete["complete"], True)
        self.assertEqual(complete["findings"], [])

    def test_projan_missing_bool_and_non_dict(self) -> None:
        for bad in ({"files_scanned": True}, {"files_scanned": None}, {}):
            result = check_duplication_snapshot(bad)
            self.assertEqual(result["status"], "unknown")
            self.assertIs(result["complete"], False)
            self.assertIn("P01-SCAN-COUNT-MISSING", {f["code"] for f in result["findings"]})

        invalid = check_duplication_snapshot(["not-a-dict"])
        self.assertEqual(invalid["status"], "unknown")
        self.assertIs(invalid["complete"], False)
        self.assertIn("P01-SCAN-INVALID", {f["code"] for f in invalid["findings"]})

    def test_diagit_incomplete_cancelled_partial(self) -> None:
        result = check_diagit_audit(
            {"incomplete": True, "completed": 107, "total": 1025, "status": "cancelled"}
        )
        self.assertEqual(result["status"], "incomplete")
        self.assertIs(result["complete"], False)
        codes = {f["code"] for f in result["findings"]}
        self.assertEqual(
            codes,
            {
                "P01-DIAGIT-INCOMPLETE",
                "P01-DIAGIT-NON-COMPLETE-STATUS",
                "P01-DIAGIT-PARTIAL-COUNT",
            },
        )

    def test_diagit_missing_non_bool_and_clean(self) -> None:
        for bad in ({}, {"incomplete": 0}, {"incomplete": "false"}):
            result = check_diagit_audit(bad)
            self.assertEqual(result["status"], "unknown")
            self.assertIs(result["complete"], False)
            self.assertIn(
                "P01-DIAGIT-INCOMPLETE-FLAG-MISSING", {f["code"] for f in result["findings"]}
            )

        clean = check_diagit_audit(
            {"incomplete": False, "completed": 1025, "total": 1025, "status": "completed"}
        )
        self.assertEqual(clean["status"], "complete")
        self.assertIs(clean["complete"], True)
        self.assertEqual(clean["findings"], [])

    def test_file_counts_scope_drift_equal_and_invalid(self) -> None:
        drift = check_snapshot_completeness(
            file_counts={"map.toon.yaml": 22, "project.toon.yaml": 9}
        )
        self.assertEqual(drift["decision"], "incomplete")
        self.assertIs(drift["complete"], False)
        finding = next(f for f in drift["findings"] if f["code"] == "P01-SCOPE-DRIFT")
        self.assertEqual(finding["file_counts"], {"map.toon.yaml": 22, "project.toon.yaml": 9})

        equal = check_snapshot_completeness(
            file_counts={"map.toon.yaml": 22, "project.toon.yaml": 22}
        )
        self.assertEqual(equal["decision"], "complete")
        self.assertIs(equal["complete"], True)
        self.assertEqual(equal["findings"], [])

        for bad_counts in ({}, {"map.toon.yaml": True}, {"map.toon.yaml": 0}):
            res = check_snapshot_completeness(file_counts=bad_counts)
            self.assertEqual(res["decision"], "unknown")
            self.assertIs(res["complete"], False)
            self.assertIn("P01-SCOPE-COUNT-INVALID", {f["code"] for f in res["findings"]})

    def test_combined_clean_empty_and_authority_flags(self) -> None:
        empty = check_snapshot_completeness()
        self.assertEqual(empty["schema"], SCHEMA)
        self.assertEqual(empty["decision"], "unknown")
        self.assertIs(empty["complete"], False)
        self.assertIs(empty["auto_apply_allowed"], False)
        self.assertIs(empty["grants_execution_authority"], False)
        self.assertIn("P01-NO-EVIDENCE", {f["code"] for f in empty["findings"]})

        clean = check_snapshot_completeness(
            duplication={"files_scanned": 22, "requested_files": 22, "dup_groups": 0},
            diagit={"incomplete": False, "completed": 1025, "total": 1025, "status": "completed"},
            file_counts={"map.toon.yaml": 22, "project.toon.yaml": 22},
        )
        self.assertEqual(clean["schema"], SCHEMA)
        self.assertEqual(clean["decision"], "complete")
        self.assertIs(clean["complete"], True)
        self.assertEqual(clean["findings"], [])
        self.assertIs(clean["auto_apply_allowed"], False)
        self.assertIs(clean["grants_execution_authority"], False)


    def test_malformed_incomplete_and_requested_files_fail_closed_to_unknown(self) -> None:
        import json

        from jsonschema import Draft202012Validator

        manifest = json.loads((PROTO_ROOT.parent / "operations" / "dockuri.json").read_text(encoding="utf-8"))
        dup_schema = next(
            op["outputSchema"] for op in manifest["operations"] if op["id"] == "check_duplication_snapshot"
        )
        agg_schema = next(
            op["outputSchema"] for op in manifest["operations"] if op["id"] == "check_snapshot_completeness"
        )
        dup_validator = Draft202012Validator(dup_schema)
        agg_validator = Draft202012Validator(agg_schema)

        bad_inc = check_duplication_snapshot({"files_scanned": 5, "incomplete": "true"})
        dup_validator.validate(bad_inc)
        self.assertEqual(bad_inc["status"], "unknown")
        self.assertIs(bad_inc["complete"], False)
        self.assertIn("P01-SNAPSHOT-INCOMPLETE-FLAG-INVALID", {f["code"] for f in bad_inc["findings"]})

        for bad_req in ("10", -1, True):
            with self.subTest(bad_req=bad_req):
                res = check_duplication_snapshot({"files_scanned": 5, "requested_files": bad_req})
                dup_validator.validate(res)
                self.assertEqual(res["status"], "unknown")
                self.assertIs(res["complete"], False)
                self.assertIn("P01-REQUESTED-FILES-INVALID", {f["code"] for f in res["findings"]})

        agg = check_snapshot_completeness(duplication={"files_scanned": 5, "incomplete": "true"})
        agg_validator.validate(agg)
        self.assertEqual(agg["decision"], "unknown")
        self.assertIs(agg["complete"], False)
        self.assertIs(agg["auto_apply_allowed"], False)
        self.assertIs(agg["grants_execution_authority"], False)


    def test_diagit_malformed_negative_and_zero_counts_fail_closed(self) -> None:
        import json

        from jsonschema import Draft202012Validator

        manifest = json.loads((PROTO_ROOT.parent / "operations" / "dockuri.json").read_text(encoding="utf-8"))
        agg_schema = next(
            op["outputSchema"] for op in manifest["operations"] if op["id"] == "check_snapshot_completeness"
        )
        agg_validator = Draft202012Validator(agg_schema)

        for payload in (
            {"incomplete": False, "completed": 5, "total": "100"},
            {"incomplete": False, "completed": "5", "total": 100},
            {"incomplete": False, "completed": -5, "total": -1},
            {"incomplete": False, "completed": 5, "total": True},
        ):
            with self.subTest(payload=payload):
                res = check_diagit_audit(payload)
                self.assertEqual(res["status"], "unknown")
                self.assertIs(res["complete"], False)
                self.assertIn("P01-DIAGIT-COUNT-INVALID", {f["code"] for f in res["findings"]})
                agg = check_snapshot_completeness(diagit=payload)
                agg_validator.validate(agg)
                self.assertEqual(agg["decision"], "unknown")
                self.assertIs(agg["complete"], False)
                self.assertIs(agg["auto_apply_allowed"], False)
                self.assertIs(agg["grants_execution_authority"], False)

        zero_total = check_diagit_audit({"incomplete": False, "completed": 0, "total": 0})
        self.assertEqual(zero_total["status"], "incomplete")
        self.assertIs(zero_total["complete"], False)
        self.assertIn("P01-DIAGIT-ZERO-TOTAL", {f["code"] for f in zero_total["findings"]})
        agg_zero = check_snapshot_completeness(diagit={"incomplete": False, "completed": 0, "total": 0})
        agg_validator.validate(agg_zero)
        self.assertEqual(agg_zero["decision"], "incomplete")
        self.assertIs(agg_zero["complete"], False)
        self.assertIs(agg_zero["auto_apply_allowed"], False)
        self.assertIs(agg_zero["grants_execution_authority"], False)


    def test_unrecognized_or_non_str_status_and_done_gt_total_fail_closed(self) -> None:
        import json

        from jsonschema import Draft202012Validator

        manifest = json.loads((PROTO_ROOT.parent / "operations" / "dockuri.json").read_text(encoding="utf-8"))
        agg_schema = next(
            op["outputSchema"] for op in manifest["operations"] if op["id"] == "check_snapshot_completeness"
        )
        agg_validator = Draft202012Validator(agg_schema)

        for bad_status in ("aborted", 123, "   "):
            with self.subTest(kind="duplication", bad_status=bad_status):
                res = check_duplication_snapshot({"files_scanned": 5, "status": bad_status})
                self.assertEqual(res["status"], "unknown")
                self.assertIs(res["complete"], False)
                self.assertIn("P01-SNAPSHOT-STATUS-UNKNOWN", {f["code"] for f in res["findings"]})
                agg = check_snapshot_completeness(duplication={"files_scanned": 5, "status": bad_status})
                agg_validator.validate(agg)
                self.assertEqual(agg["decision"], "unknown")
                self.assertIs(agg["complete"], False)

            with self.subTest(kind="diagit", bad_status=bad_status):
                res = check_diagit_audit({"incomplete": False, "completed": 5, "total": 5, "status": bad_status})
                self.assertEqual(res["status"], "unknown")
                self.assertIs(res["complete"], False)
                self.assertIn("P01-DIAGIT-STATUS-UNKNOWN", {f["code"] for f in res["findings"]})
                agg = check_snapshot_completeness(
                    diagit={"incomplete": False, "completed": 5, "total": 5, "status": bad_status}
                )
                agg_validator.validate(agg)
                self.assertEqual(agg["decision"], "unknown")
                self.assertIs(agg["complete"], False)

        dup_ok = check_duplication_snapshot({"files_scanned": 5, "status": "completed"})
        self.assertEqual(dup_ok["status"], "complete")
        self.assertIs(dup_ok["complete"], True)

        gt = check_diagit_audit({"incomplete": False, "completed": 99, "total": 5, "status": "completed"})
        self.assertEqual(gt["status"], "unknown")
        self.assertIs(gt["complete"], False)
        self.assertIn("P01-DIAGIT-COUNT-INVALID", {f["code"] for f in gt["findings"]})
        agg_gt = check_snapshot_completeness(
            diagit={"incomplete": False, "completed": 99, "total": 5, "status": "completed"}
        )
        agg_validator.validate(agg_gt)
        self.assertEqual(agg_gt["decision"], "unknown")
        self.assertIs(agg_gt["complete"], False)


if __name__ == "__main__":
    unittest.main()
