"""Translate bounded natural-language requests locally, without executing commands."""

import re
import shlex

from .cli_commands import compile_cli, fold, match_phrase, template
from .contracts import catalog
from .mapping import Incompatible, require

_FIXED = {
    "git.status": (
        ("git", "status", "--short", "--branch"),
        ("status git", "git status", "pokaz status git", "pokaz zmiany w git", "show git status"),
    ),
    "shell.pwd": (("pwd",), ("gdzie jestem", "pokaz aktualny katalog", "where am i", "current directory")),
    "shell.list": (("ls", "-la"), ("pokaz pliki", "wypisz pliki", "list files", "show files")),
    "lockerless.doctor": (
        ("lockerless", "doctor"),
        ("sprawdz lockerless", "diagnostyka lockerless", "check lockerless"),
    ),
    "koru.list": (("koru", "api", "list"), ("pokaz integracje koru", "list koru integrations")),
    "koru.schema": (
        ("koru", "api", "invoke", "semcod", "--method", "schema"),
        ("pokaz schemat koru", "pokaz schemat semcod", "show koru schema"),
    ),
}
_LOOKUP = re.compile(
    r"(?:(?:czy (?:mam|mamy|jest)|znajdz|szukaj|sprawdz)(?: (?:login|wpis|konto|logowanie))?"
    r"(?: (?:dla|do|na|w))?|(?:do i have a login|find login|find|status)(?: for)?)"
)
_DOMAIN = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", re.ASCII)


def _domain(raw):
    """Limit a metadata lookup to one ASCII host, never a URL path or userinfo."""
    require(raw.isascii(), "invalid_domain")
    value = raw.lower().removeprefix("https://").removesuffix("/")
    require(len(value) <= 159 and _DOMAIN.fullmatch(value), "invalid_domain")
    return value


def _builtin(words):
    """Select a built-in read-only command from a complete utterance."""
    phrase = fold(" ".join(words))
    for name, (argv, aliases) in _FIXED.items():
        if phrase in aliases:
            return name, list(argv)
    if _LOOKUP.fullmatch(fold(" ".join(words[:-1]))):
        return "lockerless.find", ["lockerless", "find", _domain(words[-1]), "--vault-only"]
    match = re.fullmatch(
        r"(?:pokaz ostatni(?:e|ch)|show last) ([0-9]{1,3}) (?:commity|commitow|commits)", phrase
    )
    if match:
        count = int(match[1])
        require(1 <= count <= 100, "invalid_argument")
        return "git.log", ["git", "log", "-n", str(count), "--oneline"]
    raise Incompatible("unknown_intent")


def koru_command(row, words, values):
    """Bind the Koru description intent to its registered, read-only CLI entry."""
    from jsonschema import Draft202012Validator

    name = row["id"]
    tool = name.removeprefix("semcod.")
    require(
        not values
        and len(words) == 2
        and fold(words[0]) in ("show", "describe", "pokaz", "opisz")
        and words[1].casefold() == tool.casefold(),
        "unsupported_intent",
    )
    require(row["readOnly"] is True, "read_only_required")
    expected = ["koru", "api", "invoke", name]
    require(template(row["cli"]) == expected, "conflicting_binding")
    require(
        Draft202012Validator(row["mcp"]["inputSchema"]).is_valid({"action": "describe"}),
        "conflicting_binding",
    )
    return expected + ["--body", '{"action":"describe"}']


def _registry_command(doc, words):
    """Require a complete Koru snapshot or a generic CLI registry."""
    require(isinstance(doc, dict), "invalid_contract")
    if "api" in doc:
        require(set(doc) == {"api", "mcp", "rest", "registry"}, "invalid_snapshot")
        require(all(o.read for o in catalog(doc)), "read_only_required")
        row, values = match_phrase(doc["api"], words)
        return row["id"], koru_command(row, words, values)
    row, values = match_phrase(doc, words)
    return row["id"], compile_cli(row, values)


def ask(prompt: str, registry: dict | None = None) -> dict:
    """Return one inert argv and its POSIX rendering. Only load trusted local profiles."""
    require(isinstance(prompt, str) and 0 < len(prompt) <= 512 and prompt.isprintable(), "invalid_prompt")
    require(not any(c in prompt for c in ";&|$`<>\\"), "invalid_prompt")
    words = prompt.strip().removesuffix("?").strip().split()
    require(words, "invalid_prompt")
    if fold(words[0]) in ("prosze", "please"):
        words = words[1:]
    require(words, "invalid_prompt")
    try:
        operation, argv = _builtin(words) if registry is None else _registry_command(registry, words)
    except (KeyError, AttributeError, IndexError, TypeError, RecursionError):
        raise Incompatible("invalid_contract") from None
    return {
        "schema": "apifit/ask/v1",
        "operation": operation,
        "argv": argv,
        "shell": shlex.join(argv),
        "executed": False,
    }
