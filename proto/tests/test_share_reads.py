import json
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest
from apifit import Incompatible
from apifit.share_reads import bind_share_reads

SOURCE = Path(__file__).resolve().parents[1]
REGISTRY = SOURCE / "examples" / "scoped-discovery.json"


@pytest.fixture
def bundle():
    registry = json.loads(REGISTRY.read_bytes())
    addresses = [row["address"] for row in registry["operations"]]
    return registry, addresses[0]["scope"], [
        {"resource": address["urn"], "action": address["uri"], "effect": "read"}
        for address in addresses
    ]


def test_share_read_binding_preserves_order_and_origin(bundle):
    registry, scope, offers = bundle
    result = bind_share_reads(registry, scope, offers[::-1])
    assert result["addresses"] == [row["address"] for row in registry["operations"]][::-1]
    assert result["scope"] == scope
    assert result["executed"] is False
    assert len(result["registrySha256"]) == 64


def test_native_registry_rejects_an_ambiguous_binding(bundle):
    registry, scope, offers = bundle
    registry["operations"].append(deepcopy(registry["operations"][1]))
    with pytest.raises(Incompatible, match="duplicate_scoped_operation"):
        bind_share_reads(registry, scope, offers)


def test_share_read_binding_requires_this_scope_and_action(bundle):
    registry, scope, offers = bundle
    with pytest.raises(Incompatible, match="unknown_scoped_operation"):
        bind_share_reads(registry, scope + "/other", offers)
    mixed = [*offers[:2], {**offers[-1], "action": offers[0]["action"]}]
    with pytest.raises(Incompatible, match="unknown_scoped_operation"):
        bind_share_reads(registry, scope, mixed)


def test_share_offer_cannot_add_effects_credentials_or_duplicates(bundle):
    registry, scope, offers = bundle
    with pytest.raises(Incompatible, match="duplicate_read_offer"):
        bind_share_reads(registry, scope, [offers[0], offers[0]])
    with pytest.raises(Incompatible, match="invalid_read_offer"):
        bind_share_reads(registry, scope, [{**offers[0], "credential": "demo-value"}])
    with pytest.raises(Incompatible, match="read_only_required"):
        bind_share_reads(registry, scope, [{**offers[0], "effect": "write"}])
    registry["operations"][0]["effect"] = "write"
    with pytest.raises(Incompatible, match="read_only_required"):
        bind_share_reads(registry, scope, offers)


def test_registry_requires_a_declared_transport(bundle):
    registry, scope, offers = bundle
    registry["operations"][0]["bindings"] = {}
    with pytest.raises(Incompatible, match="unavailable_transport"):
        bind_share_reads(registry, scope, offers)


def test_share_read_module_accepts_offers_on_stdin_without_pythonpath(bundle):
    registry, scope, offers = bundle
    result = subprocess.run(
        [sys.executable, "-m", "apifit.share_reads", str(REGISTRY), scope, "-"],
        cwd=SOURCE, input=json.dumps(offers), text=True, capture_output=True, check=True,
    )
    assert json.loads(result.stdout) == bind_share_reads(registry, scope, offers)
