import json
import subprocess
import sys
from pathlib import Path

import pytest
from apifit import Incompatible
from apifit.scoped_route import route
from apifit.share_reads import bind_share_reads

SOURCE = Path(__file__).resolve().parents[1]
REGISTRY = SOURCE / "examples" / "scoped-discovery.json"


@pytest.fixture
def registry():
    return json.loads(REGISTRY.read_bytes())


def _offer(address):
    return {"resource": address["urn"], "action": address["uri"], "effect": "read"}


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("scope", "scope://example.org/acme/inference/sk-example"),
        ("scope", "scope://lab.sk-example.example.org/acme/inference"),
        ("url", "https://discovery.sk-example.example.org"),
        ("urn", "urn:example:device:pa_at_example"),
        ("urn", "urn:example:device%3A%70a_sess_example"),
        ("uri", "proc://fixture/lk_svc_example"),
        ("uri", "proc://fixture/lk_sess_example"),
        ("uri", "proc://fixture/lk_exec_example"),
        ("uri", "proc://fixture/tmrcpt1.example"),
    ],
)
def test_routing_and_share_binding_refuse_credential_markers(registry, field, value):
    address = registry["operations"][0]["address"]
    address[field] = value

    with pytest.raises(Incompatible, match="^credential_in_address$"):
        route(registry, address, {}, via="uri")
    with pytest.raises(Incompatible, match="^credential_in_address$"):
        bind_share_reads(registry, address["scope"], [_offer(address)])


def test_routing_validates_other_registry_addresses_before_preparing(registry):
    registry["operations"][1]["address"]["uri"] = "proc://fixture/lk_svc_example"
    address = registry["operations"][0]["address"]

    with pytest.raises(Incompatible, match="^credential_in_address$"):
        route(registry, address, {}, via="uri")


def test_encoded_resource_name_is_preserved(registry):
    address = registry["operations"][0]["address"]
    address["urn"] = "urn:example:device:machine%20room%2Fdisk"

    assert route(registry, address, {}, via="uri")["address"] == address
    assert bind_share_reads(registry, address["scope"], [_offer(address)])["addresses"] == [address]


def test_route_cli_returns_only_an_error_code(registry):
    address = {**registry["operations"][0]["address"], "uri": "proc://fixture/lk_svc_example"}
    result = subprocess.run(
        [sys.executable, "-B", "-m", "apifit", "route", str(REGISTRY), "-", "--via", "uri"],
        cwd=SOURCE, input=json.dumps(address), text=True, capture_output=True, check=False,
    )

    assert result.returncode == 2
    assert "lk_svc_example" not in result.stderr
    assert json.loads(result.stdout) == {
        "schema": "apifit/error/v1",
        "executed": False,
        "error": {"code": "credential_in_address", "where": ""},
    }
