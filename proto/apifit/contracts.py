"""Normalize operation identities, effect declarations and transport bindings."""

import json
import re
from dataclasses import dataclass

from .koru import registry_bindings, snapshot_api
from .mapping import Incompatible, require, schema, token
from .uribus import CATALOG_SCHEMA, ENVELOPE_SCHEMA, catalog_snapshot


@dataclass(frozen=True)
class Operation:
    """One named capability. Transport bindings never imply permission."""

    name: str
    identity: str
    inputs: dict
    outputs: dict | None
    read: bool
    bindings: dict
    observation: dict | None = None


def _operation(name, spec, inputs, outputs, read, bindings, validate=schema):
    """Normalize identifiers and check input and optional output schemas."""
    require(isinstance(name, str) and name.strip() and bindings)
    identity = spec.get("x-apifit-id", name)
    require(isinstance(identity, str) and token(identity))
    return Operation(
        name, identity, validate(inputs), None if outputs is None else validate(outputs), read, bindings
    )


def _tool_name(tool):
    """Reconcile both spellings in existing WellManifest registries."""
    require(isinstance(tool, dict))
    names = [tool[k] for k in ("name", "tool") if k in tool]
    require(names and all(isinstance(n, str) and n.strip() for n in names))
    require(len(set(names)) == 1, "conflicting_tool")
    require(re.fullmatch(r"[A-Za-z0-9._-]{1,128}", names[0]), "invalid_tool")
    return names[0]


def _hints(tool):
    """Validate native annotations and the flat NL-API dialect together."""
    annotations = tool.get("annotations", {})
    require(isinstance(annotations, dict))
    out = {}
    for key in ("readOnlyHint", "destructiveHint"):
        values = [obj[key] for obj in (tool, annotations) if key in obj]
        require(all(type(v) is bool for v in values), "invalid_hint")
        require(len(set(values)) <= 1, "conflicting_effect")
        if values:
            out[key] = values[0]
    return out


def _mcp(tool, row=None, validate=schema):
    """Require explicit read intent before allowing a tool to participate."""
    name = _tool_name(tool)
    annotations = _hints(tool)
    bindings = {"mcp": name}
    read = annotations.get("readOnlyHint") is True
    if row is not None:
        require(type(row.get("readOnly")) is bool, "invalid_hint")
        read = row["readOnly"] and annotations.get("readOnlyHint", True)
        name = row["id"]
        bindings.update(registry_bindings(row, bindings["mcp"]))
    require(not (read and annotations.get("destructiveHint")), "conflicting_effect")
    return _operation(
        name,
        row if row is not None else tool,
        tool["inputSchema"],
        tool.get("outputSchema"),
        read,
        bindings,
        validate,
    )


def _registry(rows):
    """Check each distinct schema once per registry, retaining the original objects."""
    checked = set()

    def validate(value):
        """Retain the schema instance, including its original property order."""
        key = json.dumps(value, sort_keys=True, allow_nan=False)
        if key not in checked:
            schema(value)
            checked.add(key)
        return value

    for row in rows:
        if "mcp" in row:
            yield _mcp(row["mcp"], row, validate)


def _uribus(doc):
    observed = catalog_snapshot(doc)
    for row in observed["operations"]:
        yield Operation(
            row["id"], row["id"], row["inputSchema"], row["outputSchema"], True, {"uribus": row["uri"]},
            {
                "catalogDigest": observed["catalogDigest"],
                "revision": observed["revision"],
                "expiresAt": observed["expiresAt"],
                "version": row["version"],
                "requiredPermissions": row["requiredPermissions"],
            },
        )


def _parse(doc):
    """Extract operations from one supported catalog representation."""
    from .openapi import http_operation

    doc = snapshot_api(doc)
    if doc.get("schema") in (CATALOG_SCHEMA, ENVELOPE_SCHEMA):
        yield from _uribus(doc)
    elif doc.get("schema") == "wellmanifest.api-registry/v1":
        yield from _registry(doc["endpoints"])
    elif "openapi" in doc:
        require(doc["openapi"].startswith("3.1."), "unsupported_openapi")
        for path, group in doc["paths"].items():
            for method in ("get", "post", "put", "patch", "delete"):
                if method in group:
                    yield http_operation(path, method, group[method], doc)
    else:
        for tool in doc.get("result", doc)["tools"]:
            yield _mcp(tool)


def catalog(doc):
    """Read OpenAPI 3.1, MCP, NL-API or UriBus discovery metadata."""
    try:
        ops = list(_parse(doc))
        require(ops, "empty_catalog")
        require(len({o.name for o in ops}) == len(ops), "duplicate_operation")
        for key in ("mcp", "uri", "uribus"):
            names = [o.bindings[key] for o in ops if key in o.bindings]
            require(len(set(names)) == len(names), "duplicate_binding")
        return ops
    except Incompatible:
        raise
    except (AttributeError, KeyError, TypeError, RecursionError, IndexError, ValueError):
        raise Incompatible("invalid_contract") from None
