# SPDX-License-Identifier: Apache-2.0
"""Regression tests for fail-closed oneOf shape comparison in field_compare and compat_gate."""

from __future__ import annotations

import copy
import math
from typing import Any

import pytest
from apifit.compat_gate import evaluate_compat_gate
from apifit.field_compare import compare_contracts

GOAL_ONEOF: dict[str, Any] = {
    "description": "Concrete autonomous task goal",
    "oneOf": [
        {"type": "string", "minLength": 1},
        {
            "type": "object",
            "additionalProperties": False,
            "required": ["title"],
            "properties": {
                "title": {"type": "string", "minLength": 1},
                "description": {"type": "string"},
                "intent": {"type": "string"},
            },
        },
    ],
}

SCOPE_ONEOF: dict[str, Any] = {
    "description": "Bounded repository-relative write scope",
    "oneOf": [
        {
            "type": "object",
            "additionalProperties": False,
            "required": ["allowedPaths"],
            "properties": {
                "allowedPaths": {
                    "type": "array",
                    "minItems": 1,
                    "items": {"type": "string", "minLength": 1},
                },
                "forbiddenPaths": {
                    "type": "array",
                    "items": {"type": "string", "minLength": 1},
                },
                "components": {
                    "type": "array",
                    "items": {"type": "string", "minLength": 1},
                },
            },
        },
        {"type": "array", "minItems": 1, "items": {"type": "string", "minLength": 1}},
    ],
}


def _bundle(revision: str, fields: dict[str, Any], repo: str = "wellmanifest/autonomy") -> dict[str, Any]:
    return {"repository": repo, "revision": revision, "contracts": {"intake": {"fields": fields}}}


def _assert_no_authority(report: dict[str, Any]) -> None:
    assert report["auto_apply_allowed"] is False
    assert report["grants_authority"] is False
    assert report["advisory_only"] is True


def test_identical_oneof_branches_reordered_and_reannotated_pass() -> None:
    src = {"fields": {"goal": GOAL_ONEOF, "scope": SCOPE_ONEOF}}
    goal_reordered = {
        "oneOf": list(reversed(copy.deepcopy(GOAL_ONEOF["oneOf"]))),
    }
    goal_reordered["oneOf"][0]["description"] = "Structured goal"
    scope_reordered = {"oneOf": list(reversed(copy.deepcopy(SCOPE_ONEOF["oneOf"])))}
    dst = {"fields": {"goal": goal_reordered, "scope": scope_reordered}}

    cmp_res = compare_contracts(src, dst)
    assert cmp_res["decision"] == "mapped"
    assert cmp_res["differences"] == []
    assert cmp_res["auto_apply_allowed"] is False

    gate = evaluate_compat_gate(_bundle("1111111", src["fields"]), _bundle("2222222", dst["fields"]))
    assert gate["gate_decision"] == "pass"
    assert gate["summary"]["mismatches_caught"] == 0
    _assert_no_authority(gate)


def test_divergent_oneof_branches_block_as_no_fit() -> None:
    dropped = {"oneOf": [copy.deepcopy(GOAL_ONEOF["oneOf"][0])]}
    added = {"oneOf": [*copy.deepcopy(GOAL_ONEOF["oneOf"]), {"type": "null"}]}
    tightened = copy.deepcopy(GOAL_ONEOF)
    tightened["oneOf"][0]["minLength"] = 3
    bool_branch = {"oneOf": [{"type": "boolean", "const": True}, {"type": "null"}]}
    int_branch = {"oneOf": [{"type": "integer", "const": 1}, {"type": "null"}]}

    for src_field, dst_field in (
        (GOAL_ONEOF, dropped),
        (GOAL_ONEOF, added),
        (GOAL_ONEOF, tightened),
        (bool_branch, int_branch),
    ):
        cmp_res = compare_contracts({"fields": {"goal": src_field}}, {"fields": {"goal": dst_field}})
        assert cmp_res["decision"] == "no_fit"
        assert cmp_res["differences"][0]["kind"] == "field_mismatch"
        assert "oneOf" in cmp_res["differences"][0]["attributes"]

        gate = evaluate_compat_gate(
            _bundle("aaaaaaa", {"goal": src_field}),
            _bundle("bbbbbbb", {"goal": dst_field}),
        )
        assert gate["gate_decision"] == "block"
        assert gate["summary"]["no_fit"] == 1
        assert gate["summary"]["mismatches_caught"] == 1
        _assert_no_authority(gate)


def test_type_vs_oneof_mismatch_blocks_as_no_fit() -> None:
    src = {"fields": {"goal": {"type": "string"}}}
    dst = {"fields": {"goal": GOAL_ONEOF}}

    cmp_res = compare_contracts(src, dst)
    assert cmp_res["decision"] == "no_fit"
    assert cmp_res["differences"][0]["attributes"] == ["type", "oneOf"]

    gate = evaluate_compat_gate(_bundle("aaaaaaa", src["fields"]), _bundle("bbbbbbb", dst["fields"]))
    assert gate["gate_decision"] == "block"
    assert gate["summary"]["mismatches_caught"] == 1
    _assert_no_authority(gate)


def test_one_sided_valid_oneof_omits_spurious_unknown_type() -> None:
    optional_goal = copy.deepcopy(GOAL_ONEOF)
    opt_cmp = compare_contracts({"fields": {"id": {"type": "string"}}}, {"fields": {"id": {"type": "string"}, "goal": optional_goal}})
    assert opt_cmp["decision"] == "mapped"
    assert all(d["kind"] != "field_unknown_type" for d in opt_cmp["differences"])

    required_goal = {**copy.deepcopy(GOAL_ONEOF), "required": True}
    req_cmp = compare_contracts({"fields": {"id": {"type": "string"}}}, {"fields": {"id": {"type": "string"}, "goal": required_goal}})
    assert req_cmp["decision"] == "no_fit"
    assert all(d["kind"] != "field_unknown_type" for d in req_cmp["differences"])


def _deep_nested_oneof(depth: int) -> dict[str, Any]:
    node: dict[str, Any] = {"type": "string"}
    for _ in range(depth):
        node = {"oneOf": [node, {"type": "null"}]}
    return node


@pytest.mark.parametrize(
    "bad_meta",
    [
        {"oneOf": []},
        {"oneOf": "string"},
        {"oneOf": [{"minLength": 1}]},
        {"oneOf": [{"type": "object", "$ref": "#/$defs/x"}]},
        {"oneOf": [{"type": "string"}, {"type": "string"}]},
        {"type": "string", "oneOf": [{"type": "string"}]},
        {"oneOf": [{"type": "number", "minimum": math.nan}]},
        {"oneOf": [{"type": "number", "maximum": math.inf}]},
        _deep_nested_oneof(6),
    ],
)
def test_malformed_oneof_fails_closed_as_unknown_and_hold(bad_meta: dict[str, Any]) -> None:
    cmp_res = compare_contracts({"fields": {"goal": bad_meta}}, {"fields": {"goal": bad_meta}})
    assert cmp_res["decision"] == "unknown"
    assert cmp_res["differences"][0]["kind"] == "field_unknown_type"

    gate = evaluate_compat_gate(
        _bundle("aaaaaaa", {"goal": bad_meta}),
        _bundle("bbbbbbb", {"goal": bad_meta}),
    )
    assert gate["gate_decision"] == "hold_unknown"
    assert gate["summary"]["unknown"] == 1
    _assert_no_authority(gate)
