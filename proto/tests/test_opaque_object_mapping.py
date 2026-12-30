# SPDX-License-Identifier: Apache-2.0
"""Regression tests for identical property-less open object pass-through in apifit.mapping."""

from __future__ import annotations

import copy
import math
from typing import Any

import pytest
from apifit.mapping import Incompatible, translate, verify_round_trip


def _envelope(metadata_schema: dict[str, Any], **extra_props: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["id"],
        "properties": {
            "id": {"type": "string"},
            "metadata": metadata_schema,
            **extra_props,
        },
    }


def _expect_code(code: str, fn, *args) -> None:
    with pytest.raises(Incompatible) as exc_info:
        fn(*args)
    assert exc_info.value.code == code


def test_identical_open_object_round_trips_and_deep_copies() -> None:
    left = _envelope({"type": "object", "description": "Old upstream metadata"})
    right = _envelope({"type": "object", "title": "Metadata", "description": "New description"})
    doc = {
        "id": "PLF-100",
        "metadata": {
            "source": "atlas-r678",
            "note": "żółć",
            "attempt": 2,
            "verified": False,
            "nested": {"tags": ["a", "b"], "empty": None},
        },
    }
    original = copy.deepcopy(doc)
    result = verify_round_trip(doc, left, right)
    assert result["lossless"] is True
    assert result["forwardFields"] == []
    assert result["reverseFields"] == []
    assert result["mapped"] == original
    assert result["restored"] == original

    # Returned nested containers must be independent copies.
    result["mapped"]["metadata"]["nested"]["tags"].append("mutated")
    assert doc == original

    # Empty object also passes through identically.
    empty_doc = {"id": "PLF-101", "metadata": {}}
    assert verify_round_trip(empty_doc, left, right)["mapped"] == empty_doc


def test_identical_typed_additional_properties_passes_and_drift_fails_closed() -> None:
    typed_str = {"type": "object", "additionalProperties": {"type": "string"}}
    typed_int = {"type": "object", "additionalProperties": {"type": "integer"}}
    omitted = {"type": "object"}

    doc = {"id": "PLF-1", "metadata": {"owner": "team-a"}}
    assert verify_round_trip(doc, _envelope(typed_str), _envelope(typed_str))["mapped"] == doc

    _expect_code(
        "undeclared_field",
        translate,
        doc,
        _envelope(omitted),
        _envelope(typed_str),
        "request",
    )
    _expect_code(
        "undeclared_field",
        translate,
        doc,
        _envelope(typed_str),
        _envelope(omitted),
        "request",
    )
    _expect_code(
        "undeclared_field",
        translate,
        doc,
        _envelope(typed_str),
        _envelope(typed_int),
        "request",
    )


def test_nullable_object_union_requires_identical_type_declaration() -> None:
    nullable = _envelope({"type": ["object", "null"]})
    non_null = _envelope({"type": "object"})

    assert verify_round_trip({"id": "PLF-1", "metadata": None}, nullable, nullable)["mapped"] == {
        "id": "PLF-1",
        "metadata": None,
    }
    doc = {"id": "PLF-2", "metadata": {"k": "v"}}
    assert verify_round_trip(doc, nullable, nullable)["mapped"] == doc

    _expect_code("undeclared_field", translate, doc, nullable, non_null, "request")
    _expect_code("undeclared_field", translate, doc, non_null, nullable, "request")


def test_additional_properties_true_vs_omitted_fails_closed() -> None:
    omitted = _envelope({"type": "object"})
    explicit_true = _envelope({"type": "object", "additionalProperties": True})
    doc = {"id": "PLF-1", "metadata": {"k": "v"}}

    _expect_code("undeclared_field", translate, doc, omitted, explicit_true, "request")
    _expect_code("undeclared_field", translate, doc, explicit_true, omitted, "request")


@pytest.mark.parametrize(
    ("left_meta", "right_meta"),
    [
        ({"type": "object", "maxProperties": 5}, {"type": "object", "maxProperties": 3}),
        ({"type": "object", "minProperties": 0}, {"type": "object", "minProperties": 1}),
        ({"type": "object"}, {"type": "object", "default": {}}),
        (
            {"type": "object"},
            {"type": "object", "propertyNames": {"pattern": "^[a-z]+$"}},
        ),
        (
            {"type": "object", "properties": {"a": {"type": "string"}}, "additionalProperties": True},
            {"type": "object", "properties": {"a": {"type": "string"}}, "additionalProperties": True},
        ),
        (
            {"type": "object"},
            {"type": "object", "properties": {"a": {"type": "string"}}, "additionalProperties": True},
        ),
        (
            {"type": "object", "additionalProperties": False},
            {"type": "object", "additionalProperties": False},
        ),
        (
            {"type": "object"},
            {"type": "object", "additionalProperties": False},
        ),
        (
            {"type": "object", "patternProperties": {"^x-": {"type": "string"}}},
            {"type": "object", "patternProperties": {"^x-": {"type": "string"}}},
        ),
        (
            {"type": "object", "allOf": [{"type": "object"}]},
            {"type": "object", "allOf": [{"type": "object"}]},
        ),
    ],
)
def test_structural_and_constraint_drift_stays_fail_closed(
    left_meta: dict[str, Any], right_meta: dict[str, Any]
) -> None:
    doc = {"id": "PLF-1", "metadata": {"extra": "value"}}
    with pytest.raises(Incompatible) as exc_info:
        translate(doc, _envelope(left_meta), _envelope(right_meta), "request")
    assert exc_info.value.code in {"undeclared_field", "request_source", "request_target"}


def test_parent_with_declared_properties_and_unmapped_consent_stay_fail_closed() -> None:
    left_parent = {
        "type": "object",
        "additionalProperties": True,
        "required": ["id"],
        "properties": {
            "id": {"type": "string"},
            "metadata": {"type": "object"},
            "consent": {"type": "object", "additionalProperties": False, "properties": {"granted": {"type": "boolean"}}},
        },
    }
    right_parent = {
        "type": "object",
        "additionalProperties": True,
        "required": ["id"],
        "properties": {
            "id": {"type": "string"},
            "metadata": {"type": "object"},
        },
    }

    _expect_code(
        "undeclared_field",
        translate,
        {"id": "PLF-1", "metadata": {"k": "v"}, "note": "unexpected"},
        left_parent,
        right_parent,
        "request",
    )
    _expect_code(
        "unmapped_field",
        translate,
        {"id": "PLF-1", "metadata": {"k": "v"}, "consent": {"granted": True}},
        left_parent,
        right_parent,
        "request",
    )


@pytest.mark.parametrize("bad_number", [math.nan, math.inf, -math.inf])
def test_non_finite_float_inside_opaque_object_fails_closed(bad_number: float) -> None:
    schema = _envelope({"type": "object"})
    _expect_code(
        "invalid_json",
        translate,
        {"id": "PLF-1", "metadata": {"metric": bad_number}},
        schema,
        schema,
        "request",
    )
