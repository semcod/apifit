"""OpenAPI 3.1 operation projection with local references and scalar parameters."""

import json
import re
from urllib.parse import quote, urlencode

from .contracts import _operation
from .mapping import require


def _pointer(node, stack):
    """Refuse remote references, cycles and unimplemented sibling keywords."""
    ref = node["$ref"]
    require(
        isinstance(ref, str)
        and ref.startswith("#/components/")
        and len(node) == 1
        and ref not in stack
        and len(stack) < 16,
        "unsupported_reference",
    )
    return ref


def _local(node, doc, stack=(), budget=None):
    """Expand only acyclic local JSON pointers into the supplied OpenAPI document."""
    if budget is None:
        budget = [50000]
    budget[0] -= 1
    require(budget[0] >= 0, "schema_too_large")
    if isinstance(node, list):
        return [_local(v, doc, stack, budget) for v in node]
    if not isinstance(node, dict):
        return node
    if "$ref" not in node:
        return {k: _local(v, doc, stack, budget) for k, v in node.items()}
    ref = _pointer(node, stack)
    found = doc
    for part in ref[2:].split("/"):
        found = found[part.replace("~1", "/").replace("~0", "~")]
    return _local(found, doc, (*stack, ref), budget)


def _parameters(params):
    """Support query form and simple path values without serialization guesses."""
    locations = {}
    props, required = {}, []
    for p in params:
        key, loc = p["name"], p["in"]
        style = "simple" if loc == "path" else "form"
        require(
            loc in ("path", "query") and key not in props and p.get("style", style) == style,
            "unsupported_parameter",
        )
        require(
            p["schema"].get("type") in ("integer", "number", "string", "boolean"), "unsupported_parameter"
        )
        locations[key], props[key] = loc, p["schema"]
        if loc == "path" or p.get("required"):
            required.append(key)
    return {
        "type": "object",
        "properties": props,
        "required": required,
        "additionalProperties": False,
    }, locations


def _output(spec):
    """Never infer a response body from multiple success variants."""
    responses = spec.get("responses", {})
    success = [v for k, v in responses.items() if re.fullmatch("2[0-9]{2}", str(k))]
    require(len(success) <= 1, "ambiguous_success")
    if not success or "content" not in success[0]:
        return None
    return success[0]["content"]["application/json"]["schema"]


def http_operation(path, method, raw, doc):
    """Compile the supported input, output and relative wire destination."""
    spec = _local(raw, doc)
    # Only a relative HTTP path is accepted. Query values are encoded separately.
    require(re.fullmatch(r"/(?!/)[A-Za-z0-9._~/{}:-]*", path) and ".." not in path, "invalid_path")
    params = _local(doc["paths"][path].get("parameters", []), doc) + spec.get("parameters", [])
    require(not (params and "requestBody" in spec), "unsupported_mixed_body")
    if "requestBody" in spec:
        require(method != "get", "unsupported_body")
        inputs = spec["requestBody"]["content"]["application/json"]["schema"]
        locations = {}
    else:
        inputs, locations = _parameters(params)
    _check_template(path, locations)
    output = _output(spec)
    read = spec.get("x-apifit-read-only", method == "get")
    require(not read or method in ("get", "post"), "conflicting_effect")
    require(type(read) is bool, "invalid_hint")
    binding = {
        "method": method.upper(),
        "path": path,
        "locations": locations,
        "body": "requestBody" in spec,
    }
    return _operation(spec["operationId"], spec, inputs, output, read, {"http": binding})


def _check_template(path, locations):
    pattern = r"{([^{}]+)}"
    require(
        set(re.findall(pattern, path)) == {k for k, v in locations.items() if v == "path"},
        "invalid_template",
    )
    rest = re.sub(pattern, "", path)
    require("{" not in rest and "}" not in rest, "invalid_template")


def _text(value):
    return json.dumps(value, allow_nan=False) if not isinstance(value, str) else value


def encode_http(binding, data):
    """Build a relative request using the declared operation profile."""
    path = binding["path"]
    message = {"method": binding["method"], "path": path}
    if "uri" in binding:
        message["json"] = {"uri": binding["uri"], "payload": data}
    elif binding["body"]:
        message["json"] = data
    else:
        query = {}
        for k, value in data.items():
            text = _text(value)
            if binding["locations"][k] == "path":
                require(text not in ("", ".", ".."), "invalid_path_value")
                path = path.replace("{" + k + "}", quote(text, safe=""))
            else:
                query[k] = text
        message["path"] = path + ("?" + urlencode(sorted(query.items())) if query else "")
    return message
