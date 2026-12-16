"""Contract tests for the public examples, safety boundaries and CLI."""

import json
import os
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest
from apifit import Incompatible, catalog, fit

EX = Path(__file__).parents[1] / "examples"


def doc(name):
    return json.loads((EX / f"{name}.json").read_text())


def test_round_trip():
    source, target = doc("client"), doc("service")
    result = fit(source, target, "lookupScenario", doc("request"), reply=doc("reply"))
    assert result["request"] == {"method": "GET", "path": "/scenarios/A%20B?include_steps=false"}
    assert result["response"] == {"scenarioId": "A B", "displayName": "Trial"}
    assert result["responseStatus"] == "validated" and result["executed"] is False
    assert (source, target) == (doc("client"), doc("service"))
    assert result == fit(source, target, "lookupScenario", doc("request"), reply=doc("reply"))


def test_reverse_and_real_jsonrpc_envelope():
    result = fit(
        doc("service"),
        doc("client"),
        "getScenario",
        {"scenario_id": "A B", "include_steps": False},
        reply={"scenarioId": "A B", "displayName": "Trial"},
    )
    assert result["request"] == {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": "lookupScenario", "arguments": doc("request")},
    }
    assert result["response"] == doc("reply")


def reject(code, *args, **kwargs):
    with pytest.raises(Incompatible) as caught:
        fit(*args, **kwargs)
    assert caught.value.code == code
    assert "private-value" not in str(caught.value)


@pytest.mark.parametrize("value", ["", True, None, 1, {}, []])
def test_bad_path(value):
    with pytest.raises(Incompatible):
        fit(doc("client"), doc("service"), "lookupScenario", {"scenarioId": value})


def test_validates_target_and_never_uses_payload_as_endpoint():
    service = doc("service")
    op = service["paths"]["/scenarios/{scenario_id}"]["get"]
    op["parameters"][0]["schema"]["enum"] = ["known"]
    reject("request_target", doc("client"), service, "lookupScenario", {"scenarioId": "private-value"})
    value = fit(doc("client"), doc("service"), "lookupScenario", {"scenarioId": "a/?x=1#"})
    assert value["request"]["path"] == "/scenarios/a%2F%3Fx%3D1%23"
    reject("invalid_path_value", doc("client"), doc("service"), "lookupScenario", {"scenarioId": ".."})


def test_duplicate_candidates_and_distinct_meanings():
    client = doc("client")
    second = deepcopy(client["tools"][0])
    second["name"] = "lookup_scenario"
    client["tools"].append(second)
    reject("ambiguous_operation", doc("client"), client, "lookupScenario", doc("request"))
    client["tools"].pop()
    client["tools"][0]["x-apifit-id"] = "deleteScenario"
    reject("no_operation", doc("client"), client, "lookupScenario", doc("request"))


def test_closed_world_and_alias_collisions():
    client = doc("client")
    props = client["tools"][0]["inputSchema"]["properties"]
    props["scenario_id"] = {"type": "string"}
    reject("ambiguous_field", doc("client"), client, "lookupScenario", doc("request"))
    reject(
        "ambiguous_field", client, doc("client"), "lookupScenario", {**doc("request"), "scenario_id": "x"}
    )
    props.pop("scenario_id")
    props["includeSteps"]["x-apifit-key"] = "unrelated"
    reject("unmapped_field", doc("client"), client, "lookupScenario", doc("request"))


def test_optional_to_required():
    client = doc("client")
    client["tools"][0]["inputSchema"]["required"].append("includeSteps")
    reject("missing_field", doc("client"), client, "lookupScenario", {"scenarioId": "a"})
    assert fit(doc("client"), client, "lookupScenario", doc("request"))["responseStatus"] == "unchecked"


def test_rejects_failures_in_reply():
    reject(
        "response_source",
        doc("client"),
        doc("service"),
        "lookupScenario",
        doc("request"),
        reply={"error": "private-value"},
    )
    client = doc("client")
    del client["tools"][0]["outputSchema"]
    reject(
        "missing_output_schema",
        client,
        doc("service"),
        "lookupScenario",
        doc("request"),
        reply=doc("reply"),
    )


@pytest.mark.parametrize(
    "hint,reason", [(False, "read_only_required"), ("true", "invalid_hint"), (1, "invalid_hint")]
)
def test_effect(hint, reason):
    client = doc("client")
    client["tools"][0]["annotations"]["readOnlyHint"] = hint
    reject(reason, doc("client"), client, "lookupScenario", doc("request"))


def test_never_fetch_references():
    service = doc("service")
    service["components"]["schemas"]["Summary"] = {"$ref": "https://invalid.invalid/schema"}
    reject("unsupported_reference", doc("client"), service, "lookupScenario", doc("request"))
    service["components"]["schemas"]["Summary"] = {"$ref": "#/components/schemas/Summary"}
    reject("unsupported_reference", doc("client"), service, "lookupScenario", doc("request"))


def registry():
    return {
        "schema": "wellmanifest.api-registry/v1",
        "endpoints": [
            {
                "id": "semcod.regix",
                "readOnly": True,
                "service": "koru",
                "mcp": {
                    "tool": "koru_semcod_regix",
                    "inputSchema": {"type": "object", "properties": {"action": {"enum": ["describe"]}}},
                },
                "uri": {"uri": "proc://semcod/regix"},
                "rest": {"path": "/api/v1/dsl", "method": "POST"},
            }
        ],
    }


def test_koru_and_aliases():
    reg = registry()
    args = {"action": "describe"}
    payload = {"uri": "proc://semcod/regix", "payload": args}
    for via, expected in [
        ("uri", payload),
        ("http", {"path": "/api/v1/dsl", "method": "POST", "json": payload}),
    ]:
        assert fit(reg, reg, "semcod.regix", args, via=via)["request"] == expected
    dst = deepcopy(reg)
    dst["endpoints"][0]["mcp"]["name"] = "other"
    reject("conflicting_tool", reg, dst, "semcod.regix", args)
    dst["endpoints"][0]["mcp"]["name"] = "koru_semcod_regix"
    assert catalog(dst)[0].bindings["mcp"] == "koru_semcod_regix"
    dst["endpoints"][0]["uri"]["uri"] = "proc://semcod/other"
    reject("conflicting_binding", reg, dst, "semcod.regix", args, via="http")


def test_nested_pipe_and_unit_mismatch():
    def message(key, unit):
        item = {"type": "object", "properties": {key: {"type": "number", "x-apifit-unit": unit}}}
        return {
            "type": "object",
            "x-apifit-message": "readings/v1",
            "properties": {"values": {"type": "array", "items": item}},
        }

    source, target = doc("client"), doc("client")
    source["tools"][0]["outputSchema"] = message("timeMs", "ms")
    tool = target["tools"][0]
    tool["name"] = "summarize"
    tool["inputSchema"] = message("time_ms", "ms")
    data = {"values": [{"timeMs": 33}]}
    result = fit(source, target, "lookupScenario", data, mode="pipe")
    assert result["request"]["params"]["arguments"] == {"values": [{"time_ms": 33}]}
    tool["inputSchema"] = message("time_ms", "s")
    reject("incompatible_semantics", source, target, "lookupScenario", data, mode="pipe")
    reject("missing_message_id", doc("client"), target, "lookupScenario", data, mode="pipe")


def test_cli_and_duplicate_keys():
    cmd = [
        sys.executable,
        "-m",
        "apifit",
        "fit",
        str(EX / "client.json"),
        str(EX / "service.json"),
        "lookupScenario",
        "-",
    ]

    def run(text):
        # Pytest's pythonpath setting only affects the parent interpreter.
        result = subprocess.run(
            cmd,
            input=text,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
            env={**os.environ, "PYTHONPATH": str(EX.parent)},
        )
        assert result.returncode in (0, 2), result.stderr
        return result.returncode, json.loads(result.stdout)

    assert run(json.dumps(doc("request")))[0] == 0
    code, error = run('{"scenarioId":"x","scenarioId":"private-value"}')
    assert code == 2 and error["error"]["code"] == "duplicate_key"


def test_post_body_and_no_hidden_writes():
    client = doc("client")
    op = {
        "operationId": "lookupScenario",
        "requestBody": {"content": {"application/json": {"schema": client["tools"][0]["inputSchema"]}}},
        "responses": {"200": {"description": "OK"}},
    }
    api = {"openapi": "3.1.1", "paths": {"/find": {"post": op}}}
    reject("read_only_required", client, api, "lookupScenario", doc("request"))
    op["x-apifit-read-only"] = True
    assert fit(client, api, "lookupScenario", doc("request"))["request"]["json"] == doc("request")


def test_flat_hints_and_conflicting_alias():
    reg = registry()
    tool = reg["endpoints"][0]["mcp"]
    tool["readOnlyHint"] = "false"
    reject("invalid_hint", reg, reg, "semcod.regix", {})
    tool["readOnlyHint"] = True
    tool["annotations"] = {"readOnlyHint": False}
    reject("conflicting_effect", reg, reg, "semcod.regix", {})
    tool["annotations"] = {"destructiveHint": True}
    reject("conflicting_effect", reg, reg, "semcod.regix", {})


def test_native_mcp_stdio():
    import asyncio

    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def verify():
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "apifit", "mcp"],
            env={"PYTHONPATH": str(EX.parent), "PATH": os.environ["PATH"], "PYTHONDONTWRITEBYTECODE": "1"},
        )
        async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
            await session.initialize()
            assert [tool.name for tool in (await session.list_tools()).tools] == ["apifit_match"]
            request = {
                "source": doc("client"),
                "target": doc("service"),
                "operation": "lookupScenario",
                "payload": doc("request"),
            }
            response = await session.call_tool("apifit_match", request)
            assert not response.isError
            assert response.structuredContent == fit(**request)
            assert json.loads(response.content[0].text) == response.structuredContent
            request["payload"] = {}
            assert (await session.call_tool("apifit_match", request)).isError

    asyncio.run(asyncio.wait_for(verify(), timeout=30))


def test_automatic_transport_resolution():
    client, service = doc("client"), doc("service")
    mcp = fit(service, client, "getScenario", {"scenario_id": "A B", "include_steps": False})["request"]
    assert (
        fit(client, service, "@wire", mcp)["request"]
        == fit(client, service, "lookupScenario", doc("request"))["request"]
    )
    reject("invalid_envelope", client, service, "@wire", {**mcp, "headers": {}})
    mcp["params"]["name"] = "other"
    reject("unknown_operation", client, service, "@wire", mcp)
    reg = registry()
    args = {"action": "describe"}
    uri = fit(reg, reg, "semcod.regix", args, via="uri")["request"]
    assert fit(reg, reg, "@wire", uri, via="mcp")["request"]["params"]["arguments"] == args
    reject("invalid_envelope", reg, reg, "@wire", {"uri": None, "payload": args})


def test_unknown_effect_and_unknown_fields():
    client = doc("client")
    client["tools"][0].pop("annotations")
    reject("read_only_required", client, doc("service"), "lookupScenario", doc("request"))
    client = doc("client")
    client["tools"][0]["inputSchema"]["additionalProperties"] = True
    reject(
        "undeclared_field",
        client,
        doc("service"),
        "lookupScenario",
        dict(doc("request"), note="private-value"),
    )


def test_reject_ambiguous_pipe_even_if_one_candidate_is_a_write():
    client = doc("client")
    client["tools"][0]["outputSchema"]["x-apifit-message"] = "scenario/v1"
    target = doc("client")
    target["tools"][0]["inputSchema"]["x-apifit-message"] = "scenario/v1"
    other = deepcopy(target["tools"][0])
    other["name"] = "other"
    other["annotations"]["readOnlyHint"] = False
    target["tools"].append(other)
    reject("ambiguous_operation", client, target, "lookupScenario", {}, mode="pipe")


@pytest.mark.parametrize(
    "path", ["//other/{scenario_id}", "/x?{scenario_id}", "/../{scenario_id}", "/x%2F{scenario_id}"]
)
def test_relative_templates_only(path):
    service = doc("service")
    service["paths"][path] = service["paths"].pop("/scenarios/{scenario_id}")
    reject("invalid_path", doc("client"), service, "lookupScenario", doc("request"))


def test_version_and_wrong_wheel(tmp_path):
    from zipfile import ZipFile

    from apifit.version_probe import probe

    assert probe(tmp_path)["source"] == (EX.parents[1] / "VERSION").read_text().strip()
    with ZipFile(tmp_path / "apifit-0.1.0-py3-none-any.whl", "w") as archive:
        archive.writestr("apifit/__init__.py", "wrong")
    assert "build_content_differs" in probe(tmp_path)["issues"]
