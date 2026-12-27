"""Declarative dual-transport adapter parity check without sending production data to SLM (AP-02)."""
from __future__ import annotations

import json
import urllib.parse
from typing import Any

from .field_compare import compare_contracts
from .mapping import Incompatible, _validate, schema as validate_schema, translate

SCHEMA = "semcod.apifit.declarative-adapter/v1"
ALLOWED_CLASSIFICATIONS = frozenset({"synthetic_neutral", "synthetic", "synthetic_fixture"})


# The flat contract dialect must not silently discard validation keywords.
FIELD_KEYWORDS = ("type", "enum", "format", "x-apifit-key", "x-apifit-message")
SUPPORTED_FIELDS = frozenset(FIELD_KEYWORDS) | {"unit", "required", "price_impact", "effect_impact"}


def _require_format(name: str, field: str) -> None:
    """Require a registered format checker before relying on JSON Schema validation."""
    from jsonschema import FormatChecker

    checker = FormatChecker()
    if not isinstance(name, str) or name not in checker.checkers:
        raise Incompatible("unsupported_format", f"fields/{field}/format")
    # Exercise both acceptance and rejection because registration alone can be ineffective.
    if name == "date-time" and (
        not checker.conforms("2024-02-29T12:00:00Z", name)
        or checker.conforms("2026-02-30T12:00:00Z", name)
        or checker.conforms("2026-02-28T12:00:00", name)
    ):
        raise Incompatible("unsupported_format", f"fields/{field}/format")


def _contract_to_schema(spec: dict[str, Any]) -> dict[str, Any]:
    fields = spec.get("fields", {})
    if not isinstance(fields, dict):
        raise Incompatible("invalid_contract", "fields")
    properties: dict[str, Any] = {}
    required: list[str] = []
    for name, meta in fields.items():
        if not isinstance(meta, dict):
            raise Incompatible("invalid_contract", f"fields/{name}")
        if meta.keys() - SUPPORTED_FIELDS:
            raise Incompatible("unsupported_keyword", f"fields/{name}")
        prop = {key: meta[key] for key in FIELD_KEYWORDS if key in meta}
        if "x-apifit-message" in meta:
            message = meta["x-apifit-message"]
            if not isinstance(message, str) or not message.strip():
                raise Incompatible("invalid_contract", f"fields/{name}/x-apifit-message")
        if "unit" in meta:
            prop["x-apifit-unit"] = meta["unit"]
        if "format" in meta:
            if meta.get("type") != "string":
                raise Incompatible("invalid_contract", f"fields/{name}/format")
            _require_format(meta["format"], name)
        properties[name] = prop
        if meta.get("required"):
            required.append(name)
    doc: dict[str, Any] = {
        "type": "object",
        "properties": properties,
        "additionalProperties": False,
    }
    if required:
        doc["required"] = required
    return validate_schema(doc)


def _roundtrip_http_json(payload: dict[str, Any], target_schema: dict[str, Any]) -> dict[str, Any]:
    wire = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    decoded = json.loads(wire.decode("utf-8"))
    if not isinstance(decoded, dict):
        raise Incompatible("object_required", "http")
    _validate(target_schema, decoded, "http_target")
    return decoded


def _roundtrip_uri_query(payload: dict[str, Any], target_schema: dict[str, Any]) -> dict[str, Any]:
    pairs = [
        (key, json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False))
        for key, value in sorted(payload.items())
    ]
    wire = urllib.parse.urlencode(pairs, safe="")
    if not wire:
        decoded: dict[str, Any] = {}
    else:
        parsed = urllib.parse.parse_qs(wire, keep_blank_values=True, strict_parsing=True)
        decoded = {}
        for key, values in parsed.items():
            if len(values) != 1:
                raise Incompatible("ambiguous_field", f"uri/{key}")
            decoded[key] = json.loads(values[0])
    _validate(target_schema, decoded, "uri_target")
    return decoded


def evaluate_dual_transport_adapter(
    source_spec: dict[str, Any],
    target_spec: dict[str, Any],
    neutral_fixture: dict[str, Any],
    *,
    data_classification: str = "synthetic_neutral",
    justifications: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Compare mapped outputs across independent http and uri codecs without invoking SLM."""
    if not isinstance(data_classification, str) or data_classification not in ALLOWED_CLASSIFICATIONS:
        raise PermissionError(
            "only allowlisted synthetic data classifications may enter the declarative fixture adapter"
        )
    comparison = compare_contracts(source_spec, target_spec, justifications=justifications)
    if comparison["decision"] != "mapped":
        return {
            "schema": SCHEMA,
            "status": comparison["decision"],
            "parity": False,
            "sent_to_slm": False,
            "refactoring_triggered": False,
            "comparison": comparison,
            "transports": {},
        }
    try:
        source_schema = _contract_to_schema(source_spec)
        target_schema = _contract_to_schema(target_spec)
        mapped, _changes = translate(neutral_fixture, source_schema, target_schema, "fixture")
        http_decoded = _roundtrip_http_json(mapped, target_schema)
        uri_decoded = _roundtrip_uri_query(mapped, target_schema)
    except Incompatible as exc:
        return {
            "schema": SCHEMA,
            "status": "invalid_fixture",
            "reason": exc.code,
            "where": exc.where,
            "parity": False,
            "sent_to_slm": False,
            "refactoring_triggered": False,
            "comparison": comparison,
            "transports": {},
        }
    return {
        "schema": SCHEMA,
        "status": "parity_verified" if http_decoded == uri_decoded else "transport_mismatch",
        "parity": http_decoded == uri_decoded,
        "sent_to_slm": False,
        "refactoring_triggered": False,
        "comparison": comparison,
        "transports": {"http": http_decoded, "uri": uri_decoded},
    }
