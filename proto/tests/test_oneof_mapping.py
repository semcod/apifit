"""Regression tests for fail-closed JSON Schema oneOf traversal in apifit.mapping."""

from copy import deepcopy

import pytest
from apifit.mapping import Incompatible, _convert, translate, verify_round_trip


def _autonomy_canonical_schema():
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["schema", "ticketId", "repository", "route", "goal", "scope", "successCriteria"],
        "properties": {
            "schema": {
                "type": "string",
                "enum": ["wellmanifest.autonomy/autonomous-ticket-intake/v1"],
            },
            "ticketId": {"type": "string", "minLength": 2, "x-apifit-key": "ticket_id"},
            "repository": {"type": "string", "minLength": 3},
            "route": {
                "type": "object",
                "additionalProperties": False,
                "required": ["executor", "operation"],
                "properties": {
                    "executor": {"type": "string", "minLength": 1},
                    "operation": {"type": "string", "minLength": 1},
                },
            },
            "goal": {
                "oneOf": [
                    {"type": "string", "minLength": 1},
                    {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["title"],
                        "properties": {
                            "title": {"type": "string", "minLength": 1},
                            "description": {"type": "string"},
                        },
                    },
                ]
            },
            "scope": {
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
                                "x-apifit-key": "scope_paths",
                            },
                            "forbiddenPaths": {
                                "type": "array",
                                "items": {"type": "string", "minLength": 1},
                            },
                        },
                    },
                    {
                        "type": "array",
                        "minItems": 1,
                        "items": {"type": "string", "minLength": 1},
                    },
                ]
            },
            "successCriteria": {
                "type": "array",
                "minItems": 1,
                "x-apifit-key": "acceptance_criteria",
                "items": {
                    "oneOf": [
                        {"type": "string", "minLength": 1},
                        {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["id", "description"],
                            "properties": {
                                "id": {"type": "string", "minLength": 1},
                                "description": {"type": "string", "minLength": 1},
                            },
                        },
                    ]
                },
            },
        },
    }


def _autonomy_legacy_schema():
    legacy = deepcopy(_autonomy_canonical_schema())
    props = legacy["properties"]
    props["ticket_id"] = props.pop("ticketId")
    props["acceptanceCriteria"] = props.pop("successCriteria")
    legacy["required"] = [
        {"ticketId": "ticket_id", "successCriteria": "acceptanceCriteria"}.get(k, k)
        for k in legacy["required"]
    ]
    return legacy


def test_autonomy_intake_object_oneof_with_aliases_and_round_trip():
    src = _autonomy_legacy_schema()
    dst = _autonomy_canonical_schema()
    payload = {
        "schema": "wellmanifest.autonomy/autonomous-ticket-intake/v1",
        "ticket_id": "PLF-42",
        "repository": "wellmanifest/autonomy",
        "route": {"executor": "semcod-planfile", "operation": "code_implementation"},
        "goal": {"title": "Fix F4 alignment", "description": "Align schema and checker"},
        "scope": {"allowedPaths": ["src/autonomous_ticket_intake.py"], "forbiddenPaths": ["secrets/**"]},
        "acceptanceCriteria": [
            "all fixtures pass",
            {"id": "SC-1", "description": "schema and checker agree"},
        ],
    }
    mapped, changes = translate(payload, src, dst, "request")
    assert mapped["ticketId"] == "PLF-42"
    assert mapped["goal"] == payload["goal"]
    assert mapped["scope"] == payload["scope"]
    assert mapped["successCriteria"] == payload["acceptanceCriteria"]
    assert {"from": "request/ticket_id", "to": "ticketId"} in changes
    assert {"from": "request/acceptanceCriteria", "to": "successCriteria"} in changes

    rt = verify_round_trip(payload, src, dst, "request")
    assert rt["lossless"] is True
    assert rt["restored"] == payload


def test_autonomy_intake_alternate_oneof_variants():
    src = _autonomy_legacy_schema()
    dst = _autonomy_canonical_schema()
    payload = {
        "schema": "wellmanifest.autonomy/autonomous-ticket-intake/v1",
        "ticket_id": "PLF-43",
        "repository": "semcod/apifit",
        "route": {"executor": "semcod-planfile", "operation": "code_implementation"},
        "goal": "Traverse oneOf branches cleanly",
        "scope": ["proto/apifit/mapping.py"],
        "acceptanceCriteria": ["tests pass"],
    }
    rt = verify_round_trip(payload, src, dst, "request")
    assert rt["mapped"]["goal"] == payload["goal"]
    assert rt["mapped"]["scope"] == payload["scope"]
    assert rt["mapped"]["successCriteria"] == payload["acceptanceCriteria"]
    assert rt["lossless"] is True


def test_nested_alias_rename_inside_oneof_object_branch():
    src = _autonomy_legacy_schema()
    scope_obj = src["properties"]["scope"]["oneOf"][0]
    scope_obj["required"] = ["paths"]
    scope_obj["properties"]["paths"] = scope_obj["properties"].pop("allowedPaths")
    dst = _autonomy_canonical_schema()

    payload = {
        "schema": "wellmanifest.autonomy/autonomous-ticket-intake/v1",
        "ticket_id": "PLF-44",
        "repository": "semcod/apifit",
        "route": {"executor": "semcod-planfile", "operation": "code_implementation"},
        "goal": {"title": "Nested rename"},
        "scope": {"paths": ["proto/apifit/mapping.py"]},
        "acceptanceCriteria": [{"id": "SC-1", "description": "renamed"}],
    }
    rt = verify_round_trip(payload, src, dst, "request")
    assert rt["mapped"]["scope"] == {"allowedPaths": ["proto/apifit/mapping.py"]}
    assert {"from": "request/scope/paths", "to": "allowedPaths"} in rt["forwardFields"]
    assert rt["lossless"] is True


def test_one_sided_oneof_source_and_target():
    concrete_scope = {
        "type": "object",
        "additionalProperties": False,
        "required": ["allowedPaths"],
        "properties": {"allowedPaths": {"type": "array", "minItems": 1, "items": {"type": "string"}}},
    }
    union_scope = {
        "oneOf": [
            deepcopy(concrete_scope),
            {"type": "array", "minItems": 1, "items": {"type": "string"}},
        ]
    }
    src_concrete = {"type": "object", "required": ["scope"], "properties": {"scope": concrete_scope}}
    dst_union = {"type": "object", "required": ["scope"], "properties": {"scope": union_scope}}
    payload = {"scope": {"allowedPaths": ["a.py"]}}

    mapped, _ = translate(payload, src_concrete, dst_union, "request")
    assert mapped == payload
    mapped_rev, _ = translate(payload, dst_union, src_concrete, "request")
    assert mapped_rev == payload


def test_conflicting_ids_rejected_fail_closed():
    src = _autonomy_canonical_schema()
    src["properties"]["ticket_id"] = {"type": "string", "x-apifit-key": "ticket_id"}
    dst = _autonomy_canonical_schema()
    payload = {
        "schema": "wellmanifest.autonomy/autonomous-ticket-intake/v1",
        "ticketId": "PLF-1",
        "ticket_id": "PLF-2",
        "repository": "wellmanifest/autonomy",
        "route": {"executor": "semcod-planfile", "operation": "code_implementation"},
        "goal": {"title": "Conflict"},
        "scope": {"allowedPaths": ["a.py"]},
        "successCriteria": ["ok"],
    }
    with pytest.raises(Incompatible) as exc:
        translate(payload, src, dst, "request")
    assert exc.value.code == "ambiguous_field"


def test_unknown_field_and_forbiden_paths_typo_rejected():
    src = _autonomy_canonical_schema()
    dst = _autonomy_canonical_schema()
    base = {
        "schema": "wellmanifest.autonomy/autonomous-ticket-intake/v1",
        "ticketId": "PLF-1",
        "repository": "wellmanifest/autonomy",
        "route": {"executor": "semcod-planfile", "operation": "code_implementation"},
        "goal": {"title": "Typo check"},
        "scope": {"allowedPaths": ["a.py"], "forbidenPaths": ["secret.py"]},
        "successCriteria": ["ok"],
    }
    with pytest.raises(Incompatible) as exc:
        translate(base, src, dst, "request")
    assert exc.value.code == "request_source"

    # Even when declared in a permissive legacy source schema, unmapped typo fails closed.
    legacy_with_typo = deepcopy(src)
    legacy_with_typo["properties"]["scope"]["oneOf"][0]["properties"]["forbidenPaths"] = {
        "type": "array",
        "items": {"type": "string"},
    }
    with pytest.raises(Incompatible) as exc_unmapped:
        translate(base, legacy_with_typo, dst, "request")
    assert exc_unmapped.value.code == "unmapped_field"


def test_ambiguous_target_and_source_oneof_rejected():
    branch_a = {
        "type": "object",
        "additionalProperties": False,
        "required": ["id"],
        "properties": {"id": {"type": "string", "x-apifit-key": "item"}},
    }
    branch_b = {
        "type": "object",
        "additionalProperties": False,
        "required": ["id"],
        "properties": {"id": {"type": "string", "x-apifit-key": "item"}},
    }
    src = {"type": "object", "required": ["v"], "properties": {"v": deepcopy(branch_a)}}
    dst_ambig = {"type": "object", "required": ["v"], "properties": {"v": {"oneOf": [branch_a, branch_b]}}}
    with pytest.raises(Incompatible) as exc_t:
        translate({"v": {"id": "1"}}, src, dst_ambig, "request")
    assert exc_t.value.code == "ambiguous_oneof"

    # Ambiguous source oneOf: translate() fails closed via Draft 2020-12 validation,
    # and _convert() itself fails closed with ambiguous_oneof.
    src_ambig = {"type": "object", "required": ["v"], "properties": {"v": {"oneOf": [deepcopy(branch_a), deepcopy(branch_b)]}}}
    with pytest.raises(Incompatible) as exc_s:
        translate({"v": {"id": "1"}}, src_ambig, src, "request")
    assert exc_s.value.code == "request_source"

    with pytest.raises(Incompatible) as exc_sc:
        _convert({"id": "1"}, src_ambig["properties"]["v"], src["properties"]["v"], "request/v", [])
    assert exc_sc.value.code == "ambiguous_oneof"


def test_semantic_mismatch_inside_oneof_branch_rejected():
    src = {
        "type": "object",
        "required": ["metric"],
        "properties": {
            "metric": {
                "oneOf": [
                    {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["amount"],
                        "properties": {"amount": {"type": "integer", "x-apifit-unit": "PLN_grosz"}},
                    },
                    {"type": "string"},
                ]
            }
        },
    }
    dst = deepcopy(src)
    dst["properties"]["metric"]["oneOf"][0]["properties"]["amount"]["x-apifit-unit"] = "EUR_cent"
    with pytest.raises(Incompatible) as exc:
        translate({"metric": {"amount": 100}}, src, dst, "request")
    assert exc.value.code == "incompatible_semantics"


def test_no_type_compatible_target_oneof_and_sibling_properties_rejected():
    src = {"type": "object", "required": ["x"], "properties": {"x": {"type": "boolean"}}}
    dst = {
        "type": "object",
        "required": ["x"],
        "properties": {"x": {"oneOf": [{"type": "string"}, {"type": "integer"}]}},
    }
    with pytest.raises(Incompatible) as exc_t:
        translate({"x": True}, src, dst, "request")
    assert exc_t.value.code == "incompatible_oneof"

    bad_src = {
        "type": "object",
        "required": ["x"],
        "properties": {
            "x": {
                "oneOf": [{"type": "object", "properties": {"a": {"type": "string"}}}],
                "properties": {"b": {"type": "string"}},
            }
        },
    }
    with pytest.raises(Incompatible) as exc_sib:
        translate({"x": {"a": "1"}}, bad_src, bad_src, "request")
    assert exc_sib.value.code == "unsupported_shape"
