"""Koru exports one HTTP path for many tools. Only the exact URI selects one."""

import hashlib
import json
from copy import deepcopy

import pytest
from apifit import Incompatible, catalog, fit


def snapshot():
    rows, operations = [], []
    route = {"method": "POST", "path": "/api/v1/dsl"}
    for suffix in ("regix", "docval"):
        uri = "proc://semcod/" + suffix
        inputs = {
            "type": "object",
            "properties": {"action": {"const": "describe"}, "count": {"const": 1}},
            "additionalProperties": False,
        }
        tool = {"name": "koru_semcod_" + suffix, "inputSchema": inputs}
        rows.append(
            {
                "id": "semcod." + suffix,
                "mcp": tool,
                "protocol": "mcp",
                "service": "koru",
                "readOnly": True,
                "rest": {**route, "contentType": "application/json"},
                "uri": {"uri": uri},
            }
        )
        operations.append(
            {
                "id": tool["name"],
                "owner": "semcod/koru",
                "effect": "read",
                "uri": uri,
                "inputSchema": deepcopy(inputs),
                "available": False,
            }
        )
    revision = hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()
    for operation in operations:
        operation["deploymentRevision"] = revision
    return {
        "api": {"schema": "wellmanifest.api-registry/v1", "endpoints": rows},
        "mcp": {"serverName": "koru", "tools": [deepcopy(row["mcp"]) for row in reversed(rows)]},
        "rest": {"endpoints": {"dsl": route}},
        "registry": {
            "schema": "wellmanifest.mcp/registry/v1",
            "revision": revision,
            "expiresAt": "2099-01-01T00:00:00Z",
            "operations": operations,
        },
    }


def request():
    return {
        "method": "POST",
        "path": "/api/v1/dsl",
        "json": {"uri": "proc://semcod/docval", "payload": {"action": "describe"}},
    }


def test_complete_round_trip_and_separate_projections():
    doc = snapshot()
    before = deepcopy(doc)
    assert catalog(doc) == catalog(doc["api"])
    wire = request()
    for via in ("mcp", "uri", "http"):
        adapted = fit(doc, deepcopy(doc), "@wire", wire, via=via)
        assert adapted["executed"] is False
        assert adapted["source"] == adapted["target"] == "semcod.docval"
        wire = adapted["request"]
        if via == "mcp":
            assert wire["params"]["name"] == "koru_semcod_docval"
        if via == "uri":
            assert wire == request()["json"]
    assert wire == request()
    assert doc == before


@pytest.mark.parametrize(
    "path,value,code",
    [
        (("registry", "expiresAt"), "2020-01-01T01:00:00+01:00", "expired_snapshot"),
        (("registry", "expiresAt"), "2099-01-01", "invalid_snapshot"),
        (("registry", "expiresAt"), "bad", "invalid_snapshot"),
        (("registry", "revision"), "old", "revision_mismatch"),
        (("registry", "operations", 1, "effect"), "write", "conflicting_effect"),
        (("registry", "operations", 0, "deploymentRevision"), "other", "conflicting_binding"),
        (("registry", "operations", 0, "uri"), "proc://semcod/docval", "conflicting_binding"),
        (
            ("registry", "operations", 0, "inputSchema", "properties", "count", "const"),
            True,
            "conflicting_binding",
        ),
        (("mcp", "tools", 0, "inputSchema", "type"), "array", "conflicting_binding"),
        (("mcp", "tools", 0, "name"), "koru_semcod_regix", "duplicate_binding"),
        (("mcp", "tools"), [], "conflicting_binding"),
        (("rest", "endpoints", "dsl", "path"), "/api/v1/query", "conflicting_binding"),
        (("api", "endpoints", 1, "id"), "semcod.other", "revision_mismatch"),
    ],
)
def test_inconsistent_sources(path, value, code):
    doc = snapshot()
    obj = doc
    for part in path[:-1]:
        obj = obj[part]
    obj[path[-1]] = value
    with pytest.raises(Incompatible) as exc:
        fit(snapshot(), doc, "@wire", request())
    assert exc.value.code == code


@pytest.mark.parametrize(
    "patch",
    [
        {"method": "GET"},
        {"path": "/api/v1/dsl?tool=regix"},
        {"headers": {}},
        {"json": []},
        {"json": {**request()["json"], "query": "describe regix"}},
        {"json": {"payload": {}}},
        {"json": {**request()["json"], "uri": "proc://semcod/missing"}},
        {"json": {**request()["json"], "payload": {"action": "unsupported"}}},
    ],
)
def test_http_requires_exact_route_and_body(patch):
    doc = snapshot()
    with pytest.raises(Incompatible):
        fit(doc, doc, "@wire", {**request(), **patch})


def test_uri_only_source_cannot_authorize_http():
    doc = snapshot()["api"]
    del doc["endpoints"][1]["rest"]
    with pytest.raises(Incompatible, match="unknown_operation"):
        fit(doc, doc, "@wire", request())


def test_equal_schemas_keep_distinct_instances_and_changes_are_revalidated():
    api = snapshot()["api"]
    first, second = catalog(api)
    assert first.inputs == second.inputs
    assert first.inputs is not second.inputs
    second.inputs["properties"]["count"]["type"] = "invalid"
    with pytest.raises(Incompatible, match="invalid_schema"):
        catalog(api)
