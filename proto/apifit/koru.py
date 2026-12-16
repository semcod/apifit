"""Offline agreement checks for the four views returned by Koru's schema route."""

import hashlib
import json
import re
from datetime import UTC, datetime

from .mapping import Incompatible, require

DSL = {"method": "POST", "path": "/api/v1/dsl"}


def registry_bindings(row, tool_name):
    """Recognize the Koru path only when operation, URI and tool agree."""
    uri = row.get("uri", {}).get("uri")
    if not uri:
        return {}
    require(
        isinstance(uri, str) and re.fullmatch(r"proc://[A-Za-z0-9._/-]+", uri) and ".." not in uri,
        "invalid_uri",
    )
    result = {"uri": uri}
    if row.get("service") == "koru" and row["id"].startswith("semcod."):
        suffix = row["id"][7:]
        require(
            uri == "proc://semcod/" + suffix and tool_name == "koru_semcod_" + suffix, "conflicting_binding"
        )
        rest = row.get("rest", {})
        if all(rest.get(k) == v for k, v in DSL.items()):
            result["http"] = {**DSL, "uri": uri}
    return result


def _canonical(value):
    # Use Koru's revision encoding, including spaces, and distinguish true from 1.
    return json.dumps(value, sort_keys=True, allow_nan=False).encode()


def _index(rows, key):
    require(isinstance(rows, list), "invalid_snapshot")
    index = {row[key]: row for row in rows}
    require(len(index) == len(rows), "duplicate_binding")
    return index


def _check_entry(row, operation, revision):
    """Verify that each API row describes the same operation as the registry."""
    _check_route(row)
    require(
        row["service"] == "koru"
        and row["protocol"] == "mcp"
        and row["id"].startswith("semcod.")
        and operation["owner"] == "semcod/koru"
        and operation["uri"] == row["uri"]["uri"]
        and operation["deploymentRevision"] == revision
        and _canonical(operation["inputSchema"]) == _canonical(row["mcp"]["inputSchema"]),
        "conflicting_binding",
    )
    require(
        row["readOnly"] is True and operation["effect"] == "read",
        "conflicting_effect",
    )


def _check_route(row):
    """Require the documented local JSON endpoint and a process URI."""
    require(
        bool(row["uri"]["uri"])
        and all(row["rest"][k] == v for k, v in DSL.items())
        and row["rest"]["contentType"] == "application/json",
        "conflicting_binding",
    )


def snapshot_api(doc):
    """Use only the local API projection. Dockuri availability confers no rights."""
    if not isinstance(doc, dict) or not {"api", "mcp", "rest", "registry"} <= doc.keys():
        return doc
    require(set(doc) == {"api", "mcp", "rest", "registry"}, "invalid_snapshot")
    api, mcp, registry = doc["api"], doc["mcp"], doc["registry"]
    require(
        api["schema"] == "wellmanifest.api-registry/v1"
        and mcp["serverName"] == "koru"
        and registry["schema"] == "wellmanifest.mcp/registry/v1",
        "invalid_snapshot",
    )
    require(doc["rest"]["endpoints"]["dsl"] == DSL, "conflicting_binding")
    try:
        expiry = datetime.fromisoformat(registry["expiresAt"])
    except (ValueError, TypeError):
        raise Incompatible("invalid_snapshot") from None
    require(expiry.tzinfo is not None, "invalid_snapshot")
    require(expiry > datetime.now(UTC), "expired_snapshot")
    rows = api["endpoints"]
    require(isinstance(rows, list), "invalid_snapshot")
    revision = hashlib.sha256(_canonical(rows)).hexdigest()
    require(registry["revision"] == revision, "revision_mismatch")
    definitions = _index([row["mcp"] for row in rows], "name")
    tools = _index(mcp["tools"], "name")
    ops = _index(registry["operations"], "id")
    require(
        _canonical(definitions) == _canonical(tools) and definitions.keys() == ops.keys(),
        "conflicting_binding",
    )
    for row in rows:
        _check_entry(row, ops[row["mcp"]["name"]], revision)
    return api
