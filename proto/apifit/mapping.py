"""Lossless value mapping with validation on both sides."""

import copy
import math
import re
from decimal import Decimal
from typing import Any


class Incompatible(ValueError):
    """Stable reason and structural location, without payload values."""

    def __init__(self, code: str, where: str = ""):
        self.code, self.where = code, where
        super().__init__(f"{code} {where}".strip())


def require(condition, code="invalid_contract", where=""):
    """Fail closed on an invalid declaration."""
    if not condition:
        raise Incompatible(code, where)


def token(value):
    """Ignore separator and case differences only."""
    require(isinstance(value, str) and value.strip())
    result = re.sub(r"[._ -]", "", value).casefold()
    require(result)
    return result


def _inspect(node):
    if isinstance(node, dict):
        for key, child in node.items():
            require(key not in {"$ref", "$dynamicRef", "$recursiveRef"}, "unsupported_reference")
            _inspect(child)
    elif isinstance(node, list):
        for item in node:
            _inspect(item)


def schema(value):
    """Accept self-contained object contracts without resolver access."""
    require(isinstance(value, dict) and value.get("type") == "object", "object_schema_required")
    _inspect(value)
    from jsonschema import Draft202012Validator
    from jsonschema.exceptions import SchemaError

    try:
        Draft202012Validator.check_schema(value)
    except SchemaError:
        raise Incompatible("invalid_schema") from None
    return value


def _validate(schema, value, phase):
    from jsonschema import Draft202012Validator, FormatChecker

    try:
        error = next(Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(value), None)
    except (ValueError, TypeError, ArithmeticError, RecursionError):
        raise Incompatible("invalid_schema") from None
    if error:
        raise Incompatible(phase, "/".join(map(str, [*error.absolute_path, error.validator])))


def _identity(key, prop):
    return token(prop.get("x-apifit-key", key))


def _same_attr(left: dict[str, Any], right: dict[str, Any], attr: str) -> bool:
    """Compare semantic attribute presence and exact typed value (no bool/int or None/missing drift)."""
    if (attr in left) != (attr in right):
        return False
    if attr not in left:
        return True
    lv, rv = left[attr], right[attr]
    return lv is rv or (type(lv) is type(rv) and lv == rv)


def _matches_schema(node: dict[str, Any], value: Any) -> bool:
    """Return True iff value satisfies a self-contained JSON Schema branch."""
    from jsonschema import Draft202012Validator, FormatChecker
    from jsonschema.exceptions import SchemaError

    try:
        Draft202012Validator.check_schema(node)
        return Draft202012Validator(node, format_checker=FormatChecker()).is_valid(value)
    except (SchemaError, ValueError, TypeError, ArithmeticError, RecursionError):
        raise Incompatible("invalid_schema") from None


def _json_type_name(value: Any) -> str:
    if value is None:
        return "null"
    if type(value) is bool:
        return "boolean"
    if type(value) is int:
        return "integer"
    if type(value) in (float, Decimal):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return "unknown"


def _json_type_compatible(node: dict[str, Any], value: Any) -> bool:
    """Check exact JSON type compatibility when the schema branch declares 'type'."""
    declared = node.get("type")
    if declared is None:
        return True
    allowed = [declared] if isinstance(declared, str) else list(declared)
    actual = _json_type_name(value)
    if actual in allowed:
        return True
    return actual == "integer" and "number" in allowed


def _validate_oneof_node(node: dict[str, Any], path: str) -> list[dict[str, Any]]:
    """Require a non-empty list of dict branches with no competing structural siblings."""
    require("properties" not in node and "items" not in node, "unsupported_shape", path)
    branches = node.get("oneOf")
    require(
        isinstance(branches, list)
        and bool(branches)
        and all(isinstance(branch, dict) for branch in branches),
        "unsupported_shape",
        path,
    )
    return branches


def _select_source_branch(value: Any, left: dict[str, Any], path: str) -> dict[str, Any]:
    """Select the unique source oneOf branch satisfied by value."""
    branches = _validate_oneof_node(left, path)
    matches = [branch for branch in branches if _matches_schema(branch, value)]
    require(matches, "unsupported_shape", path)
    require(len(matches) == 1, "ambiguous_oneof", path)
    return matches[0]


def _convert(value, left, right, path, changes):
    require(isinstance(left, dict) and isinstance(right, dict), "unsupported_shape", path)
    for attr in ("x-apifit-unit", "unit", "x-unit", "format", "x-apifit-message"):
        require(_same_attr(left, right, attr), "incompatible_semantics", path)
    if "oneOf" in left:
        left_resolved = _select_source_branch(value, left, path)
    else:
        left_resolved = left
    if "oneOf" in right:
        right_branches = _validate_oneof_node(right, path)
        typed_branches = [b for b in right_branches if _json_type_compatible(b, value)]
        require(typed_branches, "incompatible_oneof", path)
        valid_outcomes: list[tuple[Any, list[dict[str, str]]]] = []
        errors: list[Incompatible] = []
        for r_branch in typed_branches:
            scratch_changes: list[dict[str, str]] = []
            try:
                candidate = _convert(value, left_resolved, r_branch, path, scratch_changes)
            except Incompatible as exc:
                errors.append(exc)
                continue
            if _matches_schema(r_branch, candidate):
                valid_outcomes.append((candidate, scratch_changes))
            else:
                errors.append(Incompatible("incompatible_oneof", path))
        if len(valid_outcomes) == 1:
            changes.extend(valid_outcomes[0][1])
            return valid_outcomes[0][0]
        if len(valid_outcomes) > 1:
            raise Incompatible("ambiguous_oneof", path)
        if len(typed_branches) == 1 and len(errors) == 1:
            raise errors[0]
        if len(errors) == 1 or (errors and len({e.code for e in errors}) == 1):
            raise errors[0]
        raise Incompatible("incompatible_oneof", path)
    if left_resolved is not left:
        return _convert(value, left_resolved, right, path, changes)
    if isinstance(value, list):
        return [
            _convert(v, left.get("items", {}), right.get("items", {}), f"{path}/{i}", changes)
            for i, v in enumerate(value)
        ]
    if not isinstance(value, dict):
        return value
    return _object(value, left, right, path, changes)


_ANNOTATION_KEYS = frozenset({"title", "description", "$comment", "examples"})
_DISALLOWED_OPAQUE_KEYS = frozenset(
    {
        "properties",
        "patternProperties",
        "required",
        "allOf",
        "anyOf",
        "oneOf",
        "not",
        "if",
        "then",
        "else",
        "dependentSchemas",
        "dependentRequired",
        "dependencies",
        "unevaluatedProperties",
    }
)


def _schema_constraints(node: dict[str, Any]) -> dict[str, Any]:
    """Return all non-annotation JSON Schema keywords for strict equality checks."""
    return {k: v for k, v in node.items() if k not in _ANNOTATION_KEYS}


def _is_identical_opaque_object(left: dict[str, Any], right: dict[str, Any]) -> bool:
    """True iff both schemas declare an identical property-less open object contract."""
    if any(k in left or k in right for k in _DISALLOWED_OPAQUE_KEYS):
        return False
    left_type, right_type = left.get("type"), right.get("type")
    if left_type is None or not strict_json_equal(left_type, right_type):
        return False
    allowed = [left_type] if isinstance(left_type, str) else list(left_type)
    if "object" not in allowed:
        return False
    if left.get("additionalProperties") is False or right.get("additionalProperties") is False:
        return False
    return strict_json_equal(_schema_constraints(left), _schema_constraints(right))


def _object(value, left, right, path, changes):
    """Every supplied property must have a unique destination."""
    if _is_identical_opaque_object(left, right):
        _json_norm(value)
        return copy.deepcopy(value)
    source, target = left.get("properties", {}), right.get("properties", {})
    output = {}
    for key, item in value.items():
        src = source.get(key)
        require(isinstance(src, dict), "undeclared_field", path)
        options = [
            k
            for k, prop in target.items()
            if isinstance(prop, dict) and _identity(k, prop) == _identity(key, src)
        ]
        require(options, "unmapped_field", path + "/" + key)
        require(len(options) == 1 and options[0] not in output, "ambiguous_field", path + "/" + key)
        dest = options[0]
        if dest != key:
            changes.append({"from": path + "/" + key, "to": dest})
        output[dest] = _convert(item, src, target[dest], path + "/" + key, changes)
    for key in right.get("required", []):
        require(key in output, "missing_field", path + "/" + key)
    return output


def _json_norm(value: Any) -> Any:
    """Normalize a JSON value for exact JSON Schema Core 4.2.2 equality without type conflation."""
    if value is None or type(value) in (bool, str):
        return (type(value), value)
    if type(value) is int:
        return ("number", Decimal(value))
    if type(value) is Decimal:
        require(value.is_finite(), "invalid_json", "number")
        return ("number", value)
    if type(value) is float:
        require(math.isfinite(value), "invalid_json", "number")
        return ("number", Decimal(str(value)))
    if isinstance(value, list):
        return ("array", [_json_norm(item) for item in value])
    if isinstance(value, dict):
        return ("object", {k: _json_norm(v) for k, v in value.items()})
    raise Incompatible("invalid_json", "value")


def strict_json_equal(left: Any, right: Any) -> bool:
    """Exact JSON Schema Core 4.2.2 equality: bool != number, missing key != null, finite Decimal."""
    return _json_norm(left) == _json_norm(right)


def translate(data, source, target, phase):
    """Check a decoded message and return its projection and rename trace."""
    require(isinstance(data, dict), "object_required")
    _validate(source, data, phase + "_source")
    changes = []
    mapped = _convert(data, source, target, phase, changes)
    _validate(target, mapped, phase + "_target")
    return mapped, changes


def verify_round_trip(
    data: dict[str, Any],
    source: dict[str, Any],
    target: dict[str, Any],
    phase: str = "request",
) -> dict[str, Any]:
    """Translate source -> target -> source and fail closed on any round-trip data loss."""
    mapped, forward_changes = translate(data, source, target, phase)
    restored, reverse_changes = translate(mapped, target, source, phase + "_roundtrip")
    require(strict_json_equal(data, restored), "roundtrip_data_loss", phase)
    return {
        "mapped": mapped,
        "restored": restored,
        "forwardFields": forward_changes,
        "reverseFields": reverse_changes,
        "lossless": True,
    }
