import hashlib
import json
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from apifit import Incompatible, fit
from apifit.contracts import catalog

URI = "proc://heyasa/status/inspect/v1"
OTHER_URI = "proc://heyasa/status/in_spect/v1"
IDENTITY = "oqllm/proxy:" + URI
INPUT = {"type": "object", "properties": {"scope": {"type": "string"}}, "required": ["scope"]}
OUTPUT = {"type": "string"}


def _seal(snapshot):
    fields = {k: v for k, v in snapshot.items() if k != "catalogDigest"}
    encoded = json.dumps(fields, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    snapshot["catalogDigest"] = "sha256:" + hashlib.sha256(encoded).hexdigest()
    return snapshot


def _catalog(uri=URI):
    return _seal({
        "schema": "urtlog.apifit-catalog/v1",
        "revision": "sha256:" + "a" * 64,
        "expiresAt": (datetime.now(UTC) + timedelta(seconds=60)).isoformat(),
        "ttlSeconds": 60,
        "executionAllowed": False,
        "operations": [{
            "id": "oqllm/proxy:" + uri, "uri": uri, "owner": "oqllm/proxy", "version": "1.0",
            "effects": ["read"], "requiredPermissions": ["status:read"], "executorState": "available",
            "inputSchema": INPUT, "outputSchema": OUTPUT,
        }],
    })


def _envelope(snapshot):
    return {
        "schema": "uritime.uribus/v1", "ok": True, "status": "succeeded", "replayed": False,
        "uri": "proc://uribus/registry/poa", "result": snapshot,
    }


def test_uribus_snapshot_fits_the_exact_route_and_binds_its_observation():
    snapshot = _catalog()
    source = {"tools": [{
        "name": "status", "x-apifit-id": IDENTITY, "inputSchema": INPUT,
        "annotations": {"readOnlyHint": True},
    }]}
    payload = {"scope": "repo"}
    result = fit(source, _envelope(snapshot), "status", payload, via="uribus")
    assert result["executed"] is False
    assert result["request"] == {"uri": URI, "arguments": payload, "plan_only": True}
    assert result["targetObservation"] == {
        "catalogDigest": snapshot["catalogDigest"], "revision": snapshot["revision"],
        "expiresAt": snapshot["expiresAt"], "version": "1.0", "requiredPermissions": ["status:read"],
    }
    replay = fit(snapshot, snapshot, "@wire", result["request"])
    assert replay["via"] == "uribus" and replay["request"] == result["request"]
    assert catalog(snapshot)[0].outputs == OUTPUT
    with pytest.raises(Incompatible, match="no_operation"):
        fit(snapshot, _catalog(OTHER_URI), IDENTITY, payload)


@pytest.mark.parametrize(
    ("field", "value", "code"),
    [
        ("effects", ["write"], "read_only_required"),
        ("executorState", "unavailable", "unavailable_executor"),
        ("inputSchema", {"type": "object", "properties": {"p": {"$ref": "https://example.test/arg"}}},
         "unsupported_reference"),
        ("outputSchema", {"$ref": "https://example.test/out"}, "unsupported_reference"),
    ],
)
def test_contract_refuses_unqualified_rows(field, value, code):
    snapshot = _catalog()
    snapshot["operations"][0][field] = value
    with pytest.raises(Incompatible, match=code):
        catalog(_seal(snapshot))


def test_catalog_never_accepts_digest_drift_expiry_replay_or_duplicates():
    snapshot = _catalog()
    snapshot["operations"][0]["version"] = "2.0"
    with pytest.raises(Incompatible, match="catalog_digest_mismatch"):
        catalog(snapshot)
    snapshot["expiresAt"] = (datetime.now(UTC) - timedelta(seconds=1)).isoformat()
    with pytest.raises(Incompatible, match="expired_catalog"):
        catalog(_seal(snapshot))
    snapshot = _catalog()
    with pytest.raises(Incompatible, match="invalid_catalog_envelope"):
        catalog({**_envelope(snapshot), "replayed": True})
    snapshot["operations"].append(snapshot["operations"][0].copy())
    with pytest.raises(Incompatible, match="duplicate_operation"):
        catalog(_seal(snapshot))


def test_uribus_fit_cli_uses_existing_json_entry_point(tmp_path):
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(json.dumps(_catalog()), encoding="utf-8")
    proto = str(Path(__file__).resolve().parents[1])
    command = [sys.executable, "-m", "apifit", "fit", str(snapshot), str(snapshot), IDENTITY, "-", "--via", "uribus"]
    result = subprocess.run(
        command, input='{"scope":"repo"}', capture_output=True, text=True, check=True,
        env={**os.environ, "PYTHONPATH": proto},
    )
    assert json.loads(result.stdout)["request"]["plan_only"] is True
