"""Normalize operation identities, effect declarations and transport bindings."""

import re
from dataclasses import dataclass

from .mapping import Incompatible, require, schema, token


@dataclass(frozen=True)
class Operation:
    """One named capability. Transport bindings never imply permission."""

    name: str
    identity: str
    inputs: dict
    outputs: dict | None
    read: bool
    bindings: dict


def _operation(name, spec, inputs, outputs, read, bindings):
    require(isinstance(name, str) and name.strip() and bindings)
    identity = spec.get("x-apifit-id", name)
    require(isinstance(identity, str) and token(identity))
    return Operation(
        name, identity, schema(inputs), None if outputs is None else schema(outputs), read, bindings
    )


def _registry_bindings(row, tool_name):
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
        if (rest.get("method"), rest.get("path")) == ("POST", "/api/v1/dsl"):
            result["http"] = {"path": "/api/v1/dsl", "method": "POST", "uri": uri}
    return result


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


def _mcp(tool, row=None):
    """Require explicit read intent before allowing a tool to participate."""
    name = _tool_name(tool)
    annotations = _hints(tool)
    bindings = {"mcp": name}
    read = annotations.get("readOnlyHint") is True
    if row is not None:
        require(type(row.get("readOnly")) is bool, "invalid_hint")
        read = row["readOnly"] and annotations.get("readOnlyHint", True)
        name = row["id"]
        bindings.update(_registry_bindings(row, bindings["mcp"]))
    require(not (read and annotations.get("destructiveHint")), "conflicting_effect")
    return _operation(
        name,
        row if row is not None else tool,
        tool["inputSchema"],
        tool.get("outputSchema"),
        read,
        bindings,
    )


def _parse(doc):
    from .openapi import http_operation

    if doc.get("schema") == "wellmanifest.api-registry/v1":
        for row in doc["endpoints"]:
            if "mcp" in row:
                yield _mcp(row["mcp"], row)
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
    """Read an OpenAPI 3.1 document, MCP tools/list result or NL-API registry."""
    try:
        ops = list(_parse(doc))
        require(ops, "empty_catalog")
        require(len({o.name for o in ops}) == len(ops), "duplicate_operation")
        for key in ("mcp", "uri"):
            names = [o.bindings[key] for o in ops if key in o.bindings]
            require(len(set(names)) == len(names), "duplicate_binding")
        return ops
    except (AttributeError, KeyError, TypeError, RecursionError, IndexError):
        raise Incompatible("invalid_contract") from None
