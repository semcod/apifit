"""Lossless value mapping with validation on both sides."""

import re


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


def _convert(value, left, right, path, changes):
    require(isinstance(left, dict) and isinstance(right, dict), "unsupported_shape", path)
    for attr in ("x-apifit-unit", "format", "x-apifit-message"):
        require(left.get(attr) == right.get(attr), "incompatible_semantics", path)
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


def translate(data, source, target, phase):
    """Check a decoded message and return its projection and rename trace."""
    require(isinstance(data, dict), "object_required")
    _validate(source, data, phase + "_source")
    changes = []
    mapped = _convert(data, source, target, phase, changes)
    _validate(target, mapped, phase + "_target")
    return mapped, changes
