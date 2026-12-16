"""One local D1 choice from an application-approved catalog of read operations."""

import re
from collections.abc import Mapping

from .decision import MODEL, _request, _verify
from .mapping import require

MAX_READ_CHOICES = 8
_READ_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9:/.~_-]{0,383}")


def choose_read_operation(prompt: str, options: Mapping[str, str]) -> str:
    """Return one admitted operation ID or raise Incompatible.

    Callers provide a redacted prompt and trusted labels for read IDs already
    allowed by application policy. Arguments and execution stay with the caller.
    """
    require(isinstance(prompt, str) and 0 < len(prompt) <= 256, "invalid_prompt")
    require(prompt.isprintable() and bool(prompt.strip()), "invalid_prompt")
    require(isinstance(options, Mapping) and 0 < len(options) <= MAX_READ_CHOICES, "invalid_read_catalog")
    criteria = dict(options)
    require("reject" not in criteria, "invalid_read_catalog")
    for identity, label in criteria.items():
        require(isinstance(identity, str) and _READ_ID.fullmatch(identity), "invalid_read_catalog")
        require(isinstance(label, str) and 0 < len(label) <= 256, "invalid_read_catalog")
        require(label.isprintable() and bool(label.strip()), "invalid_read_catalog")
    criteria["reject"] = "Unrelated or ambiguous request"
    question = {
        "type": "choice",
        "instructions": "Select one requested read operation. Reject unclear or non-read requests.",
        "criteria": criteria,
    }
    reply = _request({"model": MODEL, "state": prompt, "questions": {"operation": question}})
    return _verify(reply, criteria)
