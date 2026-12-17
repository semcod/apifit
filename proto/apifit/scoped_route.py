"""Prepare read requests selected by an exact Scope and URLNI address."""

import ipaddress
import re
import shlex
from urllib.parse import unquote, urlsplit

from .cli_commands import compile_cli
from .contracts import catalog
from .engine import _digest, _encode
from .mapping import Incompatible, require, schema, translate

REGISTRY_SCHEMA = "apifit/scoped-registry/v1"
ADDRESS_SCHEMA = "wellmanifest.urlni/address/v1"
TRANSPORTS = ("http", "mcp", "uri", "cli")
_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
_SCOPE = rf"scope://{_LABEL}(?:\.{_LABEL})*(?:/{_LABEL}){{2,4}}"
_URN_ATOM = r"(?:[A-Za-z0-9._~!$&'()*+,;=:@-]|%[0-9A-F]{2})"
_URN = rf"urn:[a-z0-9][a-z0-9-]{{0,30}}[a-z0-9]:{_URN_ATOM}(?:{_URN_ATOM}|/)*"
_PROC = r"proc://[A-Za-z0-9][A-Za-z0-9._-]*(?:/[A-Za-z0-9._~+:-]+)+"
_PATH = r"/(?!/)[A-Za-z0-9._~/-]*"
_CREDENTIAL_MARKER = r"(?:pa_at_|pa_sess_|lk_svc_|lk_sess_|lk_exec_|tmrcpt1\.|sk-)"
_CREDENTIAL_COMPONENT = re.compile(rf"(?:^|[/@:]){_CREDENTIAL_MARKER}")
_CREDENTIAL_HOST_LABEL = re.compile(rf"(?:^|\.){_CREDENTIAL_MARKER}")


def _origin(value):
    """Return the host of a validated origin."""
    require(
        re.fullmatch(r"https?://(?:[A-Za-z0-9.-]+|\[[0-9A-Fa-f:.]+\])(?::[0-9]{1,5})?", value),
        "invalid_origin",
    )
    parts = urlsplit(value)
    host = parts.hostname
    require(parts.port != 0, "invalid_origin")
    if ":" in host or all(c in "0123456789." for c in host):
        ipaddress.ip_address(host)
    else:
        require(all(re.fullmatch(_LABEL, label) for label in host.split(".")), "invalid_origin")
    return host


def _address(value):
    require(
        isinstance(value, dict)
        and value.keys() == {"schema", "scope", "url", "urn", "uri"}
        and value["schema"] == ADDRESS_SCHEMA,
        "invalid_address",
    )
    for field, limit in (("scope", 327), ("url", 261), ("urn", 1024), ("uri", 1024)):
        require(isinstance(value[field], str) and len(value[field]) <= limit, "invalid_address", field)
    scope_domain = value["scope"].removeprefix("scope://").partition("/")[0]
    uri_parts = value["uri"].split("/")
    require(re.fullmatch(_SCOPE, value["scope"]) and len(scope_domain) <= 63, "invalid_scope")
    require(re.fullmatch(_URN, value["urn"]), "invalid_urn")
    require(
        re.fullmatch(_PROC, value["uri"]) and not {".", ".."}.intersection(uri_parts),
        "invalid_action",
    )
    origin_host = _origin(value["url"])
    require(
        not any(_CREDENTIAL_HOST_LABEL.search(host) for host in (scope_domain, origin_host))
        and not any(
            _CREDENTIAL_COMPONENT.search(component)
            for component in (value["scope"], unquote(value["urn"]), value["uri"])
        ),
        "credential_in_address",
    )
    return value


def _lookup(registry, address):
    require(
        registry.keys() == {"schema", "operations"}
        and registry["schema"] == REGISTRY_SCHEMA
        and isinstance(registry["operations"], list)
        and 0 < len(registry["operations"]) <= 256,
        "invalid_registry",
    )
    routes = {}
    for operation in registry["operations"]:
        require(operation.keys() == {"address", "effect", "inputSchema", "bindings"}, "invalid_operation")
        known = _address(operation["address"])
        key = (known["scope"], known["urn"], known["uri"])
        require(key not in routes, "duplicate_scoped_operation")
        routes[key] = operation
    route = routes.get((address["scope"], address["urn"], address["uri"]))
    require(route is not None, "unknown_scoped_operation")
    require(route["address"]["url"] == address["url"], "origin_mismatch")
    require(route["effect"] == "read", "read_only_required")
    return route


def _cli(row, source, payload):
    require(row.keys() <= {"cli", "parameters"} and "cli" in row, "invalid_cli_binding")
    data, changes = translate(payload, source, source, "request")
    scalar = {"string": str, "integer": int, "boolean": bool}
    for spec in row.get("parameters", []):
        require(type(data.get(spec["name"])) is scalar.get(spec["type"]), "invalid_argument")
    argv = compile_cli(
        {**row, "protocol": "cli", "readOnly": True},
        {name: value if isinstance(value, str) else str(value).lower() for name, value in data.items()},
    )
    return {"argv": argv, "shell": shlex.join(argv)}, changes


def _native(via, binding, address, source, payload):
    fields = {"contract", "operation"}
    allowed = (fields | {"endpoint"}, fields | {"stdio"}) if via == "mcp" else (fields,)
    require(
        binding.keys() in allowed,
        "invalid_native_binding",
    )
    matches = [
        op for op in catalog(binding["contract"])
        if op.name == binding["operation"] and via in op.bindings
    ]
    require(len(matches) == 1, "unavailable_transport")
    target = matches[0]
    require(target.read, "read_only_required")
    data, changes = translate(payload, source, target.inputs, "request")
    message = _encode(target, via, data)
    if via == "http":
        return {"origin": address["url"], **message}, changes
    if "stdio" in binding:
        launcher = compile_cli({"cli": binding["stdio"], "protocol": "cli", "readOnly": True}, {})
        return {"stdio": launcher, "message": message}, changes
    endpoint = binding["endpoint"]
    require(isinstance(endpoint, str) and re.fullmatch(_PATH, endpoint), "invalid_mcp_endpoint")
    require(not {".", ".."}.intersection(endpoint.split("/")), "invalid_mcp_endpoint")
    return {"endpoint": address["url"] + endpoint, "message": message}, changes


def route(registry, address, payload, *, via):
    """Return one typed request using a host-owned registry. Do not dispatch it."""
    try:
        address = _address(address)
        operation = _lookup(registry, address)
        bindings = operation["bindings"]
        require(bindings.keys() <= set(TRANSPORTS), "invalid_binding")
        require(via in TRANSPORTS and via in bindings, "unavailable_transport")
        source = schema(operation["inputSchema"])
        binding = bindings[via]
        if via == "uri":
            require(binding is True, "invalid_uri_binding")
            data, changes = translate(payload, source, source, "request")
            request = {"uri": address["uri"], "payload": data}
        elif via == "cli":
            request, changes = _cli(binding, source, payload)
        else:
            request, changes = _native(via, binding, address, source, payload)
        return {
            "schema": "apifit/scoped-route/v1",
            "executed": False,
            "address": address,
            "via": via,
            "request": request,
            "fields": changes,
            "registrySha256": _digest(registry),
        }
    except Incompatible:
        raise
    except (AttributeError, KeyError, TypeError, RecursionError, ValueError):
        raise Incompatible("invalid_scoped_route") from None
