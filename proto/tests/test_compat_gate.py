# SPDX-License-Identifier: Apache-2.0
"""Tests for offline pre-merge producer-consumer compatibility gate."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from apifit.__main__ import main as apifit_main
from apifit.compat_gate import (
    COMPAT_GATE_SCHEMA,
    evaluate_compat_gate,
    render_compat_gate_markdown,
)

_REV_PROD = "05d0dd75b1890e571971b5e6c812b66644a072c1"
_REV_CONS = "f78043835e63bfb6c3633699285bb7d20672ed12"


def _contract(statuses: list[str], schema_const: str = "v1alpha1") -> dict:
    return {
        "fields": {
            "schema": {"type": "string", "const": schema_const, "required": True},
            "status": {"type": "string", "enum": statuses, "required": True},
        }
    }


def _bundle(repo: str, rev: str, contracts: dict) -> dict:
    return {"repository": repo, "revision": rev, "contracts": contracts}


def test_matching_pinned_contracts_pass() -> None:
    prod = _bundle(
        "wellmanifest/report",
        _REV_PROD,
        {"evidence-record": _contract(["access_denied", "observed"])},
    )
    cons = _bundle(
        "wellmanifest/validation-attestation",
        _REV_CONS,
        {"evidence-record": _contract(["access_denied", "observed"])},
    )
    report = evaluate_compat_gate(prod, cons)
    assert report["schema"] == COMPAT_GATE_SCHEMA
    assert report["gate_decision"] == "pass"
    assert report["summary"]["mapped"] == 1
    assert report["summary"]["mismatches_caught"] == 0
    assert report["auto_apply_allowed"] is False
    assert report["grants_authority"] is False
    assert report["advisory_only"] is True
    assert report["report_digest"].startswith("sha256:")


def test_divergent_status_enum_blocked_pre_merge() -> None:
    prod = _bundle(
        "wellmanifest/report",
        _REV_PROD,
        {"criterion-evidence-gaps": _contract(["FAIL", "PASS", "UNKNOWN"])},
    )
    cons = _bundle(
        "wellmanifest/validation-attestation",
        _REV_CONS,
        {"criterion-evidence-gaps": _contract(["PASS", "UNKNOWN"])},
    )
    report = evaluate_compat_gate(prod, cons)
    assert report["gate_decision"] == "block"
    assert report["summary"]["no_fit"] == 1
    assert report["summary"]["mismatches_caught"] == 1
    assert report["matrix"][0]["decision"] == "no_fit"
    assert report["auto_apply_allowed"] is False


def test_const_drift_and_missing_consumer_contract_block() -> None:
    prod = _bundle(
        "wellmanifest/report",
        _REV_PROD,
        {
            "evidence-record": _contract(["observed"], schema_const="v1alpha1"),
            "extra-contract": _contract(["PASS"]),
        },
    )
    cons = _bundle(
        "wellmanifest/validation-attestation",
        _REV_CONS,
        {
            "evidence-record": _contract(["observed"], schema_const="v1beta1"),
        },
    )
    report = evaluate_compat_gate(prod, cons)
    assert report["gate_decision"] == "block"
    assert report["summary"]["no_fit"] == 2
    by_id = {row["contract_id"]: row for row in report["matrix"]}
    assert by_id["extra-contract"]["reason"] == "missing_on_consumer"
    assert by_id["evidence-record"]["decision"] == "no_fit"


def test_missing_revision_and_unknown_field_hold_fail_closed() -> None:
    bad_pin = evaluate_compat_gate(
        _bundle("wellmanifest/report", "not-a-sha", {"c1": _contract(["PASS"])}),
        _bundle("wellmanifest/validation-attestation", _REV_CONS, {"c1": _contract(["PASS"])}),
    )
    assert bad_pin["gate_decision"] == "hold_unknown"
    assert "producer_invalid_or_missing_revision" in bad_pin["findings"]

    empty_fields = evaluate_compat_gate(
        _bundle("wellmanifest/report", _REV_PROD, {"c1": {"fields": {}}}),
        _bundle("wellmanifest/validation-attestation", _REV_CONS, {"c1": {"fields": {}}}),
    )
    assert empty_fields["gate_decision"] == "hold_unknown"
    assert empty_fields["summary"]["unknown"] == 1


def test_markdown_renderer_includes_matrix_and_guardrails() -> None:
    report = evaluate_compat_gate(
        _bundle("wellmanifest/report", _REV_PROD, {"c1": _contract(["FAIL", "PASS"])}),
        _bundle("wellmanifest/validation-attestation", _REV_CONS, {"c1": _contract(["PASS"])}),
    )
    md = render_compat_gate_markdown(report)
    assert "# ApiFit Pre-Merge Compatibility Gate" in md
    assert "`block`" in md
    assert "`c1`" in md
    assert "`auto_apply_allowed`: `false`" in md


def test_cli_compat_gate_exit_codes(tmp_path: Path, monkeypatch, capsys) -> None:
    prod_ok = tmp_path / "prod_ok.json"
    cons_ok = tmp_path / "cons_ok.json"
    cons_bad = tmp_path / "cons_bad.json"
    prod_ok.write_text(json.dumps(_bundle("p", _REV_PROD, {"c1": _contract(["PASS", "FAIL"])})))
    cons_ok.write_text(json.dumps(_bundle("c", _REV_CONS, {"c1": _contract(["PASS", "FAIL"])})))
    cons_bad.write_text(json.dumps(_bundle("c", _REV_CONS, {"c1": _contract(["PASS"])})))

    monkeypatch.setattr(sys, "argv", ["apifit", "compat-gate", str(prod_ok), str(cons_ok), "--json"])
    assert apifit_main() == 0
    assert json.loads(capsys.readouterr().out)["gate_decision"] == "pass"

    monkeypatch.setattr(sys, "argv", ["apifit", "compat-gate", str(prod_ok), str(cons_bad), "--markdown"])
    assert apifit_main() == 1
    assert "`block`" in capsys.readouterr().out

    monkeypatch.setattr(sys, "argv", ["apifit", "compat-gate", "-", "-"])
    assert apifit_main() == 2
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "multiple_stdin"
