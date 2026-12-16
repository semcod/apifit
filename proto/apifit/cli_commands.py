"""Compile trusted WellManifest CLI definitions into argument vectors."""

import json
import re
import shlex
import unicodedata

from .mapping import require


def fold(text):
    """Match Polish prompts with or without diacritics, preserving argument spelling."""
    plain = unicodedata.normalize("NFD", text.casefold().replace("ł", "l"))
    return "".join(ch for ch in plain if not unicodedata.combining(ch))


def _slot(word):
    """Return a parameter identifier only for an entire argument."""
    match = re.fullmatch(r"\{([A-Za-z][A-Za-z0-9_]*)\}", word)
    return match[1] if match else None


def _capture(phrase, words):
    """Only whole-word slots bind, with a final slot allowed to span several words."""
    require(isinstance(phrase, str) and phrase.strip(), "invalid_phrase")
    parts = phrase.strip().removesuffix("?").split()
    require(parts, "invalid_phrase")
    require(_slot(parts[0]) is None, "invalid_phrase")
    if len(words) < len(parts) or (len(words) > len(parts) and not _slot(parts[-1])):
        return None
    values = {}
    for i, part in enumerate(parts):
        name = _slot(part)
        if name:
            require(name not in values, "invalid_phrase")
            values[name] = " ".join(words[i:]) if i == len(parts) - 1 else words[i]
        elif fold(part) != fold(words[i]):
            return None
    return values


def _value(value, spec):
    """Parse scalar values without introducing additional options or file arguments."""
    require(not value.startswith(("-", "@")) and len(value) <= 256, "invalid_argument")
    kind = spec["type"]
    if kind == "integer":
        require(re.fullmatch(r"0|[1-9][0-9]{0,17}", value), "invalid_argument")
        value = int(value)
    elif kind == "boolean":
        require(value in ("true", "false"), "invalid_argument")
        value = value == "true"
    else:
        require(kind == "string", "unsupported_parameter")
    if "enum" in spec:
        require(
            isinstance(spec["enum"], list)
            and any(type(item) is type(value) and item == value for item in spec["enum"]),
            "invalid_argument",
        )
    return value if isinstance(value, str) else json.dumps(value)


def template(cli):
    """Treat the command as data. The executable and fixed options come from the host."""
    raw = cli["commandTemplate"]
    require(isinstance(raw, str) and raw.isprintable(), "invalid_template")
    try:
        parts = shlex.split(raw)
    except ValueError:
        parts = []
    require(parts and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.+-]*", parts[0]), "invalid_template")
    require(cli.get("binary", parts[0]) == parts[0], "conflicting_binding")
    require(all(_slot(p) or re.fullmatch(r"[\w./:+,=~-]+", p) for p in parts), "invalid_template")
    return parts


def compile_cli(row, values):
    """Require a one-to-one mapping between parameters, slots and values."""
    require(row.get("readOnly") is True, "read_only_required")
    effects = row.get("effects", [])
    require(isinstance(effects, list) and all(e in ("pure", "read") for e in effects), "read_only_required")
    require(row.get("requiresConfirmation", False) is False, "confirmation_required")
    require(row.get("protocol") == "cli", "unsupported_binding")
    parts = template(row["cli"])
    specs = row.get("parameters", [])
    by_name = {s["name"]: s for s in specs}
    require(len(by_name) == len(specs), "duplicate_parameter")
    slots = [_slot(word) for word in parts if _slot(word)]
    require(
        len(slots) == len(set(slots)) and set(slots) == values.keys() == by_name.keys(),
        "conflicting_binding",
    )
    require(all(s["location"] in ("arg", "flag") for s in specs), "unsupported_parameter")
    args = {k: _value(v, by_name[k]) for k, v in values.items()}
    return [args.get(_slot(part), part) for part in parts]


def match_phrase(doc, words):
    """Resolve one explicit phrase before checking its effect or rendering it."""
    require(doc["schema"] == "wellmanifest.api-registry/v1", "invalid_contract")
    matches = []
    seen = set()
    for row in doc["endpoints"]:
        name = row["id"]
        require(isinstance(name, str) and name and name not in seen, "duplicate_operation")
        seen.add(name)
        for intent in row.get("nlIntents", []):
            phrases = intent["phrases"]
            require(isinstance(phrases, list) and intent["lang"] in ("pl", "en"), "invalid_phrase")
            for phrase in phrases:
                values = _capture(phrase, words)
                if values is not None and (row, values) not in matches:
                    matches.append((row, values))
    require(matches, "unknown_intent")
    require(len(matches) == 1, "ambiguous_intent")
    return matches[0]
