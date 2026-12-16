"""Deterministic, value-specific adaptation, independent of the delivery channel."""

import hashlib
import json

from .contracts import catalog
from .koru import DSL
from .mapping import Incompatible, require, token, translate
from .openapi import encode_http


def _encode(op, via, data):
    binding = op.bindings[via]
    if via == "uri":
        return {"uri": binding, "payload": data}
    if via == "uribus":
        return {"uri": binding, "arguments": data, "plan_only": True}
    if via == "http":
        return encode_http(binding, data)
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": binding, "arguments": data},
    }


def _same_operation(origin, target):
    if "uribus" in origin.bindings or "uribus" in target.bindings:
        left = origin.bindings.get("uribus") or origin.bindings.get("uri")
        right = target.bindings.get("uribus") or target.bindings.get("uri")
        return left == right if left is not None and right is not None else origin.identity == target.identity
    return token(origin.identity) == token(target.identity)


def _match(origin, options, via):
    """Match identities before comparing values. Never infer intent from shape alone."""
    names = [o for o in options if _same_operation(origin, o)]
    if not names:
        names = [
            o
            for o in options
            if o.bindings.get("mcp") is not None
            and o.bindings["mcp"] == origin.bindings.get("mcp")
            and (origin.identity == origin.name and o.identity == o.name)
        ]
    return _unique_target(origin, names, via)


def _unique_target(origin, names, via):
    require(names, "no_operation")
    if via:
        names = [o for o in names if via in o.bindings]
        require(names, "unavailable_transport")
    require(len(names) == 1, "ambiguous_operation")
    require(origin.read and names[0].read, "read_only_required")
    return names[0]


def _digest(obj):
    raw = json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def _pipe(origin, options, via):
    """Connect different operations only through an explicit shared message type."""
    require(origin.outputs, "missing_output_schema")
    message = origin.outputs.get("x-apifit-message")
    require(isinstance(message, str) and message.strip(), "missing_message_id")
    candidates = [o for o in options if o.inputs.get("x-apifit-message") == message]
    return _unique_target(origin, candidates, via)


def _incoming(payload):
    """Recognize only complete, unambiguous calls. No headers or transport metadata."""
    require(isinstance(payload, dict), "invalid_envelope")
    if set(payload) == {"method", "path", "json"}:
        require(all(payload[k] == v for k, v in DSL.items()), "invalid_envelope")
        body = payload["json"]
        require(isinstance(body, dict) and set(body) == {"uri", "payload"}, "invalid_envelope")
        return "http", body["uri"], body["payload"]
    if set(payload) == {"uri", "payload"}:
        return "uri", payload["uri"], payload["payload"]
    if set(payload) in ({"uri", "arguments"}, {"uri", "arguments", "plan_only"}):
        require(payload.get("plan_only", True) is True, "invalid_envelope")
        return "uribus", payload["uri"], payload["arguments"]
    require(
        set(payload) == {"jsonrpc", "id", "method", "params"}
        and payload["jsonrpc"] == "2.0"
        and payload["method"] == "tools/call"
        and type(payload["id"]) in (str, int),
        "invalid_envelope",
    )
    params = payload["params"]
    require(isinstance(params, dict) and set(params) == {"name", "arguments"}, "invalid_envelope")
    return "mcp", params["name"], params["arguments"]


def _source(ops, operation, payload, mode):
    """Resolve the actual wire identifier, preserving the user's input object."""
    if operation == "@wire":
        require(mode == "adapt", "unexpected_envelope")
        transport, identifier, payload = _incoming(payload)
        require(isinstance(identifier, str) and identifier, "invalid_envelope")
        binding = {**DSL, "uri": identifier} if transport == "http" else identifier
        origin = next((o for o in ops if o.bindings.get(transport) == binding), None)
    else:
        origin = next((o for o in ops if o.name == operation), None)
    require(origin is not None, "unknown_operation")
    return origin, payload


def _route(source, target, operation, mode, via, payload):
    require(via in (None, "mcp", "http", "uri", "uribus"), "unavailable_transport")
    ops = catalog(source)
    origin, payload = _source(ops, operation, payload, mode)
    require(mode in ("adapt", "pipe"), "unknown_mode")
    match = _match if mode == "adapt" else _pipe
    dest = match(origin, ops if source is target else catalog(target), via)
    via = via or next(k for k in ("mcp", "uri", "http", "uribus") if k in dest.bindings)
    return origin, dest, via, payload


def fit(source, target, operation, payload, *, via=None, reply=None, mode="adapt"):
    """Translate a validated request and optionally a decoded successful reply."""
    try:
        fingerprint = _digest([source, target])
        _digest([payload, reply])
    except (ValueError, TypeError, RecursionError):
        raise Incompatible("invalid_json") from None
    require(mode == "adapt" or reply is None, "unexpected_reply")
    origin, dest, via, payload = _route(source, target, operation, mode, via, payload)
    data, changes = translate(
        payload, origin.inputs if mode == "adapt" else origin.outputs, dest.inputs, "request"
    )
    result = {
        "schema": "apifit/fit/v1",
        "contractsSha256": fingerprint,
        "mode": mode,
        "source": origin.name,
        "target": dest.name,
        "via": via,
        "executed": False,
        "request": _encode(dest, via, data),
        "fields": changes,
        "responseStatus": "unchecked",
    }
    if dest.observation is not None:
        result["targetObservation"] = dest.observation
    if reply is not None:
        require(dest.outputs and origin.outputs, "missing_output_schema")
        result["response"], result["responseFields"] = translate(
            reply, dest.outputs, origin.outputs, "response"
        )
        result["responseStatus"] = "validated"
    return result
