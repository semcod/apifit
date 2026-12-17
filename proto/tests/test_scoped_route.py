import json
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest
from apifit import Incompatible
from apifit.scoped_route import route

SOURCE = Path(__file__).resolve().parents[1]
EXAMPLE = SOURCE / "examples" / "scoped-discovery.json"


@pytest.fixture
def registry():
    return json.loads(EXAMPLE.read_text())


def test_three_service_matrix(registry):
    tellmesh, lockerless, cotutorial = (op["address"] for op in registry["operations"])
    assert route(registry, tellmesh, {}, via="uri")["request"] == {
        "uri": tellmesh["uri"],
        "payload": {},
    }
    assert route(registry, tellmesh, {}, via="cli")["request"]["argv"] == [
        "tellmesh-node", "llm-bridge", "models",
    ]
    assert route(registry, lockerless, {}, via="http")["request"] == {
        "origin": lockerless["url"],
        "method": "GET",
        "path": "/api/v1/secrets",
    }
    stdio = route(registry, lockerless, {}, via="mcp")["request"]
    assert stdio["stdio"] == ["lockerless", "mcp"]
    assert stdio["message"]["params"]["name"] == "lockerless_secret_list"
    assert route(registry, cotutorial, {}, via="http")["request"]["path"] == "/v1/catalog"
    remote = route(registry, cotutorial, {}, via="mcp")
    assert remote["request"]["endpoint"] == "https://api.cotutorial.com/mcp"
    assert remote["request"]["message"]["params"] == {"name": "cotutorial.catalog", "arguments": {}}
    assert remote["executed"] is False
    with pytest.raises(Incompatible, match="unavailable_transport"):
        route(registry, tellmesh, {}, via="mcp")


@pytest.mark.parametrize(
    ("field", "value", "code"),
    [
        ("url", "https://wrong.example.org", "origin_mismatch"),
        ("url", "https://tellmesh.com/gw", "invalid_origin"),
        ("url", "https://user@tellmesh.com", "invalid_origin"),
        ("scope", "scope://example.org/acme/inference", "unknown_scoped_operation"),
        ("scope", "scope://example.org/acme", "invalid_scope"),
        ("urn", "urn:example:device:node-02", "unknown_scoped_operation"),
        ("uri", "proc://device/node-01/llm/chat/v1", "unknown_scoped_operation"),
    ],
)
def test_exact_address(registry, field, value, code):
    address = {**registry["operations"][0]["address"], field: value}
    with pytest.raises(Incompatible, match=code):
        route(registry, address, {}, via="cli")


def test_ambiguous_route_and_write_refused(registry):
    op = registry["operations"][1]
    copy = deepcopy(op)
    copy["address"]["url"] = "https://elsewhere.example.org"
    registry["operations"].append(copy)
    with pytest.raises(Incompatible, match="duplicate_scoped_operation"):
        route(registry, op["address"], {}, via="mcp")
    registry["operations"].pop()
    op["effect"] = "write"
    with pytest.raises(Incompatible, match="read_only_required"):
        route(registry, op["address"], {}, via="mcp")
    op["effect"] = "read"
    op["bindings"]["mcp"]["contract"]["tools"][0]["annotations"]["readOnlyHint"] = False
    with pytest.raises(Incompatible, match="read_only_required"):
        route(registry, op["address"], {}, via="mcp")


def test_typed_projection_and_no_silent_payload_drop(registry):
    op = registry["operations"][2]
    with pytest.raises(Incompatible, match="request_source"):
        route(registry, op["address"], {"format": "federated"}, via="mcp")
    op["inputSchema"]["properties"]["mode"] = {"type": "string", "x-apifit-key": "format"}
    result = route(registry, op["address"], {"mode": "federated"}, via="mcp")
    assert result["request"]["message"]["params"]["arguments"] == {"format": "federated"}
    with pytest.raises(Incompatible, match="conflicting_binding"):
        route(registry, op["address"], {"mode": "federated"}, via="cli")
    op["bindings"]["mcp"]["endpoint"] = "//untrusted.example.org"
    with pytest.raises(Incompatible, match="invalid_mcp_endpoint"):
        route(registry, op["address"], {}, via="mcp")


def test_cli_route_entry_point(registry, tmp_path):
    addr = tmp_path / "address.json"
    addr.write_text(json.dumps(registry["operations"][0]["address"]))
    args = [sys.executable, "-m", "apifit", "route", str(EXAMPLE), str(addr), "-", "--via", "cli"]
    p = subprocess.run(args, cwd=SOURCE, input="{}", text=True, capture_output=True, check=True)
    assert json.loads(p.stdout)["request"]["shell"] == "tellmesh-node llm-bridge models"
    args = [sys.executable, "-m", "apifit", "route", str(EXAMPLE), "-", "--via", "cli"]
    p = subprocess.run(args, cwd=SOURCE, input=addr.read_text(), text=True, capture_output=True, check=True)
    assert json.loads(p.stdout)["executed"] is False
