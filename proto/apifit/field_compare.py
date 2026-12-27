"""Contract comparison across fields, units, requiredness, errors, and effects with no-fit (AP-01)."""
from __future__ import annotations

import copy
from typing import Any

from .mapping import require, token

SCHEMA = "semcod.apifit.contract-comparison/v1"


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


def compare_contracts(
    source: dict[str, Any],
    target: dict[str, Any],
    *,
    justifications: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Compare two normalized contract specs and return mapped, review_required, or no_fit."""
    require(isinstance(source, dict) and isinstance(target, dict), "object_required")
    src = copy.deepcopy(source)
    dst = copy.deepcopy(target)
    reasons = dict(justifications or {})

    src_fields = _field_index(src)
    dst_fields = _field_index(dst)
    all_keys = sorted(set(src_fields) | set(dst_fields))

    mappings: list[dict[str, Any]] = []
    differences: list[dict[str, Any]] = []

    for key in all_keys:
        if key not in src_fields or key not in dst_fields:
            present = src_fields.get(key) or dst_fields.get(key)
            assert present is not None
            name, meta = present
            side = "source_only" if key in src_fields else "target_only"
            material = bool(meta.get("required") or meta.get("price_impact") or meta.get("effect_impact"))
            differences.append(
                {
                    "aspect": f"field:{name}",
                    "kind": side,
                    "material": material,
                    "justified": bool(reasons.get(f"field:{name}", "").strip()),
                    "justification": reasons.get(f"field:{name}"),
                }
            )
            continue

        src_name, src_meta = src_fields[key]
        dst_name, dst_meta = dst_fields[key]
        aspect = f"field:{src_name}"
        mismatches: list[str] = []
        for attr in ("type", "unit", "required", "format", "x-apifit-message"):
            if src_meta.get(attr) != dst_meta.get(attr):
                mismatches.append(attr)
        if "enum" in src_meta or "enum" in dst_meta:
            if not _same_enum(src_meta.get("enum"), dst_meta.get("enum")):
                mismatches.append("enum")
        for attr in ("price_impact", "effect_impact"):
            if bool(src_meta.get(attr)) != bool(dst_meta.get(attr)):
                mismatches.append(attr)
        if mismatches:
            differences.append(
                {
                    "aspect": aspect,
                    "kind": "field_mismatch",
                    "attributes": mismatches,
                    "source": {a: src_meta.get(a) for a in mismatches},
                    "target": {a: dst_meta.get(a) for a in mismatches},
                    "material": True,
                    "justified": bool(reasons.get(aspect, "").strip()),
                    "justification": reasons.get(aspect),
                }
            )
        else:
            mappings.append({"from": src_name, "to": dst_name, "key": key})

    src_errors = sorted(set(src.get("errors", [])))
    dst_errors = sorted(set(dst.get("errors", [])))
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

    src_effects = src.get("effects", {})
    dst_effects = dst.get("effects", {})
    if src_effects != dst_effects:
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

    material_diffs = [d for d in differences if d["material"]]
    unjustified = [d for d in material_diffs if not d["justified"]]
    if unjustified:
        decision = "no_fit"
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
