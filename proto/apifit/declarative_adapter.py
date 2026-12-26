"""Declarative dual-transport adapter parity check without sending production data to SLM (AP-02)."""
from __future__ import annotations

import json
import urllib.parse
from typing import Any

from .field_compare import compare_contracts
from .mapping import Incompatible, _validate, schema as validate_schema, translate

SCHEMA = "semcod.apifit.declarative-adapter/v1"
ALLOWED_CLASSIFICATIONS = frozenset({"synthetic_neutral", "synthetic", "synthetic_fixture"})


def _contract_to_schema(spec: dict[str, Any]) -> dict[str, Any]:
    fields = spec.get("fields", {})
    if not isinstance(fields, dict):
        raise Incompatible("invalid_contract", "fields")
    properties: dict[str, Any] = {}
    required: list[str] = []
    for name, meta in fields.items():
        if not isinstance(meta, dict):
            raise Incompatible("invalid_contract", f"fields/{name}")
        prop: dict[str, Any] = {}
        if "type" in meta:
            prop["type"] = meta["type"]
        if "format" in meta:
            prop["format"] = meta["format"]
        if "unit" in meta:
            prop["x-apifit-unit"] = meta["unit"]
        if "x-apifit-key" in meta:
            prop["x-apifit-key"] = meta["x-apifit-key"]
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
