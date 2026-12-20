"""Bind trusted host context to an already matched read-only CLI preview.

Declare additional arguments using an endpoint's ``x-apifit-context`` list.
Each declaration supplies a name, long flag, scalar type and required boolean.
The host supplies typed values separately from the natural-language prompt.
The returned argv is inert, just like :func:`apifit.ask`.
"""

import re
import shlex

from .ask import ask
from .cli_commands import _value
from .mapping import require


_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]*", re.ASCII)
_FLAG = re.compile(r"--[A-Za-z][A-Za-z0-9-]*", re.ASCII)
_TYPES = {"string": str, "integer": int, "boolean": bool}


def _arguments(row, argv, context):
    declarations = row.get("x-apifit-context", [])
    require(isinstance(declarations, list), "invalid_context_contract")
    names = {param["name"] for param in row.get("parameters", [])}
    flags = {part.split("=", 1)[0] for part in argv if part.startswith("-")}
    allowed = set()
    args = []
    for spec in declarations:
        require(isinstance(spec, dict) and {"name", "flag", "type", "required"} <= spec.keys()
                and spec.keys() <= {"name", "flag", "type", "required", "enum"}, "invalid_context_contract")
        name, flag, kind = spec["name"], spec["flag"], spec["type"]
        require(isinstance(name, str) and _NAME.fullmatch(name) and isinstance(flag, str) and _FLAG.fullmatch(flag)
                and isinstance(kind, str) and kind in _TYPES and type(spec["required"]) is bool, "invalid_context_contract")
        require(name not in names and name not in allowed and flag not in flags, "conflicting_context_binding")
        allowed.add(name)
        flags.add(flag)
        if name not in context:
            require(not spec["required"], "missing_context")
            continue
        value = context[name]
        require(type(value) is _TYPES[kind], "invalid_context_argument")
        if kind == "string":
            require(bool(value) and value.isprintable(), "invalid_context_argument")
            rendered = value
        elif kind == "integer":
            rendered = str(value)
        else:
            rendered = "true" if value else "false"
        args.extend([flag, _value(rendered, spec)])
    require(context.keys() <= allowed, "unknown_context")
    require(not args or "--" not in argv, "conflicting_context_binding")
    return args


def ask_context(prompt: str, registry: dict, context: dict) -> dict:
    """Return a validated read/prepare argv without allowing context to alter the intent."""
    require(isinstance(registry, dict) and registry.get("schema") == "wellmanifest.api-registry/v1"
            and isinstance(registry.get("endpoints"), list), "invalid_context_contract")
    require(isinstance(context, dict) and all(isinstance(name, str) for name in context), "invalid_context")
    result = ask(prompt, registry)
    row, = [item for item in registry["endpoints"] if item["id"] == result["operation"]]
    argv = result["argv"] + _arguments(row, result["argv"], context)
    return {**result, "argv": argv, "shell": shlex.join(argv)}
