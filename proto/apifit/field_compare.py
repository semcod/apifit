"""Contract comparison across fields, units, requiredness, errors, and effects with no-fit (AP-01)."""
from __future__ import annotations

import copy
import json
from decimal import Decimal
from typing import Any

from .mapping import Incompatible, _json_norm, require, token

SCHEMA = "semcod.apifit.contract-comparison/v1"
ENVELOPE_FIELDS: tuple[str, ...] = ("version", "transport", "scope", "privacy", "source")
_JSON_TYPES: frozenset[str] = frozenset(
    {"string", "integer", "number", "boolean", "object", "array", "null"}
)
_UNKNOWN_KINDS: frozenset[str] = frozenset(
    {"envelope_unknown", "field_unknown_type", "contract_fields_empty"}
)
_FORBIDDEN_REF_KEYS: frozenset[str] = frozenset({"$ref", "$dynamicRef", "$recursiveRef"})
_ANNOTATION_KEYS: frozenset[str] = frozenset({"title", "description", "$comment", "examples"})
_MAX_ONEOF_DEPTH = 4


def _same_enum(left: Any, right: Any) -> bool:
    """Compare unordered vocabularies with JSON Schema equality (true differs from 1)."""
    from jsonschema import Draft202012Validator

    if not isinstance(left, list) or not isinstance(right, list) or len(left) != len(right):
        return False
    vocabulary = Draft202012Validator({"minItems": 1, "uniqueItems": True})
    if not vocabulary.is_valid(left) or not vocabulary.is_valid(right):
        return False
    allowed = Draft202012Validator({"enum": right})
    return all(allowed.is_valid(value) for value in left)


def _same_const(left: Any, right: Any) -> bool:
    """Compare JSON Schema const values strictly (true differs from 1, nested-safe)."""
    from jsonschema import Draft202012Validator

    return Draft202012Validator({"const": right}).is_valid(left)


def _clean_unit(value: Any) -> Any:
    """Trim string units and normalize blanks to None; preserve non-strings fail-closed."""
    if value is None:
        return None
    if isinstance(value, str):
        return value.strip() or None
    return value


def _item_unit(meta: dict[str, Any]) -> Any:
    items = meta.get("items")
    if not isinstance(items, dict):
        return None
    raw = items["unit"] if "unit" in items else items.get("x-unit")
    return _clean_unit(raw)


def _effective_unit(meta: dict[str, Any]) -> Any:
    raw = meta["unit"] if "unit" in meta else meta.get("x-unit")
    unit = _clean_unit(raw)
    if unit is None and meta.get("type") == "array":
        return _item_unit(meta)
    return unit


def _same_value(left: Any, right: Any) -> bool:
    """Strict equality so bool True does not equal int 1."""
    return left is right or (type(left) is type(right) and left == right)


def _normalize_type(raw: Any) -> tuple[bool, Any]:
    """Validate and normalize JSON Schema type declaration without coercion."""
    if isinstance(raw, str):
        return (raw in _JSON_TYPES, raw)
    if (
        isinstance(raw, list)
        and raw
        and all(isinstance(item, str) and item in _JSON_TYPES for item in raw)
        and len(set(raw)) == len(raw)
    ):
        return (True, tuple(sorted(raw)))
    return (False, raw)


def _has_forbidden_ref(node: Any) -> bool:
    """Return True if any nested dict contains a JSON Schema reference keyword."""
    if isinstance(node, dict):
        if any(key in _FORBIDDEN_REF_KEYS for key in node):
            return True
        return any(_has_forbidden_ref(val) for val in node.values())
    if isinstance(node, list):
        return any(_has_forbidden_ref(item) for item in node)
    return False


def _strip_annotations(node: Any) -> Any:
    """Recursively drop non-semantic annotation keys from dicts and lists."""
    if isinstance(node, dict):
        return {k: _strip_annotations(v) for k, v in node.items() if k not in _ANNOTATION_KEYS}
    if isinstance(node, list):
        return [_strip_annotations(item) for item in node]
    return node


def _tagged_json(norm: Any) -> Any:
    """Convert _json_norm output to a JSON-serializable, type-tagged structure."""
    tag, payload = norm
    if tag is type(None):
        return ["null"]
    if tag is bool:
        return ["bool", payload]
    if tag is str:
        return ["str", payload]
    if tag == "number":
        dec = Decimal(0) if payload == 0 else payload.normalize()
        return ["num", str(dec)]
    if tag == "array":
        return ["arr", [_tagged_json(item) for item in payload]]
    if tag == "object":
        return ["obj", [[k, _tagged_json(payload[k])] for k in sorted(payload)]]
    raise Incompatible("invalid_json", "value")


def _canonical_branch(branch: Any, *, depth: int = 0) -> tuple[bool, str | None]:
    """Validate and canonicalize one self-contained oneOf branch fail-closed."""
    if depth > _MAX_ONEOF_DEPTH or not isinstance(branch, dict) or not branch:
        return (False, None)
    if _has_forbidden_ref(branch):
        return (False, None)
    nested_canon: tuple[str, ...] | None = None
    if "oneOf" in branch:
        if "type" in branch:
            return (False, None)
        ok, nested_canon = _normalize_oneof(branch["oneOf"], depth=depth + 1)
        if not ok or nested_canon is None:
            return (False, None)
    else:
        type_ok, _ = _normalize_type(branch.get("type"))
        if not type_ok:
            return (False, None)
    cleaned = _strip_annotations(branch)
    try:
        norm = _json_norm(cleaned)
    except Incompatible:
        return (False, None)
    tagged = _tagged_json(norm)
    if isinstance(cleaned.get("type"), list):
        for entry in tagged[1]:
            if entry[0] == "type":
                entry[1] = ["arr", sorted(entry[1][1], key=lambda item: item[1])]
    if nested_canon is not None:
        for entry in tagged[1]:
            if entry[0] == "oneOf":
                entry[1] = ["arr", [["str", item] for item in nested_canon]]
    return (True, json.dumps(tagged, sort_keys=True, separators=(",", ":")))


def _normalize_oneof(raw: Any, *, depth: int = 0) -> tuple[bool, tuple[str, ...] | None]:
    """Normalize a non-empty list of unique, valid, self-contained oneOf branches."""
    if depth > _MAX_ONEOF_DEPTH or not isinstance(raw, list) or not raw:
        return (False, None)
    canon: list[str] = []
    for branch in raw:
        ok, branch_key = _canonical_branch(branch, depth=depth)
        if not ok or branch_key is None:
            return (False, None)
        canon.append(branch_key)
    if len(set(canon)) != len(canon):
        return (False, None)
    return (True, tuple(sorted(canon)))


def _normalize_field_shape(meta: dict[str, Any]) -> tuple[bool, Any]:
    """Normalize a field's type or oneOf declaration strictly fail-closed."""
    if "oneOf" in meta:
        if "type" in meta:
            return (False, None)
        ok, branches = _normalize_oneof(meta["oneOf"])
        return (True, ("oneOf", branches)) if ok else (False, None)
    ok, norm = _normalize_type(meta.get("type"))
    return (ok, ("type", norm)) if ok else (False, norm)


def _flag_value(meta: dict[str, Any], attr: str) -> tuple[bool, Any]:
    """Read an optional boolean impact flag strictly, rejecting int/string coercion."""
    if attr not in meta:
        return (True, False)
    value = meta[attr]
    if type(value) is bool:
        return (True, value)
    return (False, value)


def _field_index(spec: dict[str, Any]) -> dict[str, tuple[str, dict[str, Any]]]:
    fields = spec.get("fields", {})
    require(isinstance(fields, dict), "invalid_contract", "fields")
    index: dict[str, tuple[str, dict[str, Any]]] = {}
    for name, meta in fields.items():
        require(isinstance(meta, dict), "invalid_contract", f"fields/{name}")
        key = token(meta.get("x-apifit-key", name))
        require(key not in index, "ambiguous_field", f"fields/{name}")
        index[key] = (name, meta)
    return index


def _error_list(spec: dict[str, Any]) -> list[str]:
    raw = spec.get("errors", [])
    require(
        isinstance(raw, list) and all(isinstance(item, str) and bool(item.strip()) for item in raw),
        "invalid_contract",
        "errors",
    )
    return sorted(set(raw))


def _effects_dict(spec: dict[str, Any]) -> dict[str, Any]:
    raw = spec.get("effects", {})
    require(isinstance(raw, dict), "invalid_contract", "effects")
    return raw


def compare_contracts(
    source: dict[str, Any],
    target: dict[str, Any],
    *,
    justifications: dict[str, str] | None = None,
    require_envelope: bool = False,
) -> dict[str, Any]:
    """Compare two normalized contract specs and return mapped, review_required, unknown, or no_fit."""
    require(isinstance(source, dict) and isinstance(target, dict), "object_required")
    src = copy.deepcopy(source)
    dst = copy.deepcopy(target)
    reasons = dict(justifications or {})

    src_fields = _field_index(src)
    dst_fields = _field_index(dst)
    all_keys = sorted(set(src_fields) | set(dst_fields))

    mappings: list[dict[str, Any]] = []
    differences: list[dict[str, Any]] = []

    if not all_keys:
        aspect = "contract:fields"
        justification = reasons.get(aspect)
        differences.append(
            {
                "aspect": aspect,
                "kind": "contract_fields_empty",
                "material": True,
                "justified": bool(justification.strip()) if isinstance(justification, str) else False,
                "justification": justification,
            }
        )

    for key in all_keys:
        if key not in src_fields or key not in dst_fields:
            present = src_fields.get(key) or dst_fields.get(key)
            assert present is not None
            name, meta = present
            side = "source_only" if key in src_fields else "target_only"
            material = False
            for attr in ("required", "price_impact", "effect_impact"):
                flag_ok, flag_val = _flag_value(meta, attr)
                if not flag_ok or flag_val is True:
                    material = True
            differences.append(
                {
                    "aspect": f"field:{name}",
                    "kind": side,
                    "material": material,
                    "justified": bool(reasons.get(f"field:{name}", "").strip()),
                    "justification": reasons.get(f"field:{name}"),
                }
            )
            shape_ok, _ = _normalize_field_shape(meta)
            if not shape_ok:
                has_only_oneof = "oneOf" in meta and "type" not in meta
                attr_name = "oneOf" if "oneOf" in meta else "type"
                payload = {"oneOf": meta.get("oneOf")} if has_only_oneof else {"type": meta.get("type")}
                differences.append(
                    {
                        "aspect": f"field:{name}",
                        "kind": "field_unknown_type",
                        "attributes": [attr_name],
                        "source": payload if side == "source_only" else None,
                        "target": payload if side == "target_only" else None,
                        "material": True,
                        "justified": bool(reasons.get(f"field:{name}", "").strip()),
                        "justification": reasons.get(f"field:{name}"),
                    }
                )
            continue

        src_name, src_meta = src_fields[key]
        dst_name, dst_meta = dst_fields[key]
        aspect = f"field:{src_name}"
        mismatches: list[str] = []
        src_shape_ok, src_shape_norm = _normalize_field_shape(src_meta)
        dst_shape_ok, dst_shape_norm = _normalize_field_shape(dst_meta)
        if not src_shape_ok or not dst_shape_ok:
            either_oneof = "oneOf" in src_meta or "oneOf" in dst_meta
            neither_type = "type" not in src_meta and "type" not in dst_meta
            attrs = ["oneOf"] if either_oneof and neither_type else ["type"]
            src_payload = (
                {"oneOf": src_meta.get("oneOf")}
                if "oneOf" in src_meta and "type" not in src_meta
                else {"type": src_meta.get("type")}
            )
            dst_payload = (
                {"oneOf": dst_meta.get("oneOf")}
                if "oneOf" in dst_meta and "type" not in dst_meta
                else {"type": dst_meta.get("type")}
            )
            differences.append(
                {
                    "aspect": aspect,
                    "kind": "field_unknown_type",
                    "attributes": attrs,
                    "source": src_payload,
                    "target": dst_payload,
                    "material": True,
                    "justified": bool(reasons.get(aspect, "").strip()),
                    "justification": reasons.get(aspect),
                }
            )
        elif src_shape_norm != dst_shape_norm:
            if "oneOf" in src_meta and "oneOf" in dst_meta:
                mismatches.append("oneOf")
            elif "oneOf" in src_meta or "oneOf" in dst_meta:
                mismatches.extend(["type", "oneOf"])
            else:
                mismatches.append("type")
        for attr in ("required", "format", "x-apifit-message", "nullable"):
            if (attr in src_meta) != (attr in dst_meta) or not _same_value(
                src_meta.get(attr), dst_meta.get(attr)
            ):
                mismatches.append(attr)
        src_unit = _effective_unit(src_meta)
        dst_unit = _effective_unit(dst_meta)
        if not _same_value(src_unit, dst_unit):
            mismatches.append("unit")
        src_iu = _item_unit(src_meta)
        dst_iu = _item_unit(dst_meta)
        if "unit" not in mismatches and (
            src_meta.get("type") == "array" or dst_meta.get("type") == "array"
        ):
            if not _same_value(src_iu, dst_iu):
                mismatches.append("items.unit")
        if "enum" in src_meta or "enum" in dst_meta:
            if not _same_enum(src_meta.get("enum"), dst_meta.get("enum")):
                mismatches.append("enum")
        if "const" in src_meta or "const" in dst_meta:
            if ("const" in src_meta) != ("const" in dst_meta) or not _same_const(
                src_meta.get("const"), dst_meta.get("const")
            ):
                mismatches.append("const")
        for attr in ("price_impact", "effect_impact"):
            src_ok, src_val = _flag_value(src_meta, attr)
            dst_ok, dst_val = _flag_value(dst_meta, attr)
            if not src_ok or not dst_ok or not _same_value(src_val, dst_val):
                mismatches.append(attr)
        if mismatches:
            resolved_src = {"unit": src_unit, "items.unit": src_iu}
            resolved_dst = {"unit": dst_unit, "items.unit": dst_iu}
            differences.append(
                {
                    "aspect": aspect,
                    "kind": "field_mismatch",
                    "attributes": mismatches,
                    "source": {
                        a: resolved_src[a] if a in resolved_src else src_meta.get(a)
                        for a in mismatches
                    },
                    "target": {
                        a: resolved_dst[a] if a in resolved_dst else dst_meta.get(a)
                        for a in mismatches
                    },
                    "material": True,
                    "justified": bool(reasons.get(aspect, "").strip()),
                    "justification": reasons.get(aspect),
                }
            )
        else:
            mappings.append({"from": src_name, "to": dst_name, "key": key})

    src_errors = _error_list(src)
    dst_errors = _error_list(dst)
    if src_errors != dst_errors:
        differences.append(
            {
                "aspect": "errors",
                "kind": "error_set_mismatch",
                "source": src_errors,
                "target": dst_errors,
                "material": True,
                "justified": bool(reasons.get("errors", "").strip()),
                "justification": reasons.get("errors"),
            }
        )

    src_effects = _effects_dict(src)
    dst_effects = _effects_dict(dst)
    if not _same_const(src_effects, dst_effects):
        differences.append(
            {
                "aspect": "effects",
                "kind": "effect_mismatch",
                "source": src_effects,
                "target": dst_effects,
                "material": True,
                "justified": bool(reasons.get("effects", "").strip()),
                "justification": reasons.get("effects"),
            }
        )

    for env_key in ENVELOPE_FIELDS:
        if not require_envelope and env_key not in src and env_key not in dst:
            continue
        src_val = src.get(env_key)
        dst_val = dst.get(env_key)
        src_ok = isinstance(src_val, str) and bool(src_val.strip())
        dst_ok = isinstance(dst_val, str) and bool(dst_val.strip())
        aspect = f"envelope:{env_key}"
        if not src_ok or not dst_ok:
            differences.append(
                {
                    "aspect": aspect,
                    "kind": "envelope_unknown",
                    "source": src_val,
                    "target": dst_val,
                    "material": True,
                    "justified": bool(reasons.get(aspect, "").strip()),
                    "justification": reasons.get(aspect),
                }
            )
        elif src_val.strip() != dst_val.strip():
            differences.append(
                {
                    "aspect": aspect,
                    "kind": "envelope_mismatch",
                    "source": src_val,
                    "target": dst_val,
                    "material": True,
                    "justified": bool(reasons.get(aspect, "").strip()),
                    "justification": reasons.get(aspect),
                }
            )

    material_diffs = [d for d in differences if d["material"]]
    unjustified = [d for d in material_diffs if not d["justified"]]
    unjustified_conflicts = [d for d in unjustified if d["kind"] not in _UNKNOWN_KINDS]
    unjustified_unknowns = [d for d in unjustified if d["kind"] in _UNKNOWN_KINDS]
    if unjustified_conflicts:
        decision = "no_fit"
    elif unjustified_unknowns:
        decision = "unknown"
    elif material_diffs:
        decision = "review_required"
    else:
        decision = "mapped"

    return {
        "schema": SCHEMA,
        "decision": decision,
        "mappings": mappings,
        "differences": differences,
        "unjustified_material_count": len(unjustified),
        "auto_apply_allowed": False,
    }
