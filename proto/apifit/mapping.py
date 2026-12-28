"""Lossless value mapping with validation on both sides."""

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


def _convert(value, left, right, path, changes):
    require(isinstance(left, dict) and isinstance(right, dict), "unsupported_shape", path)
    for attr in ("x-apifit-unit", "unit", "x-unit", "format", "x-apifit-message"):
        require(_same_attr(left, right, attr), "incompatible_semantics", path)
    if isinstance(value, list):
        return [
            _convert(v, left.get("items", {}), right.get("items", {}), f"{path}/{i}", changes)
            for i, v in enumerate(value)
        ]
    if not isinstance(value, dict):
        return value
    return _object(value, left, right, path, changes)


def _object(value, left, right, path, changes):
    """Every supplied property must have a unique destination."""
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
