"""One loopback-only System One decision. Model text is never executable."""

import http.client
import json
import math
import os
import re

from .mapping import Incompatible, require
from .operations import decode

MODEL = "d1:2b"
MIN_CONFIDENCE = 0.60
MAX_REPLY = 16384


def _request(payload):
    """Send one choice request to loopback without environment proxies or redirects."""
    try:
        port = int(os.environ.get("APIFIT_D1_PORT", "11434"))
        require(1 <= port <= 65535, "invalid_port")
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=12)
        try:
            connection.request(
                "POST",
                "/v1/systemone",
                json.dumps(payload, ensure_ascii=False).encode(),
                {"Content-Type": "application/json"},
            )
            response = connection.getresponse()
            require(response.status == 200, "model_unavailable")
            body = response.read(MAX_REPLY + 1)
        finally:
            connection.close()
    except Incompatible:
        raise
    except (OSError, ValueError, http.client.HTTPException) as exc:
        raise Incompatible("model_unavailable") from exc
    require(len(body) <= MAX_REPLY, "invalid_decision")
    try:
        return decode(body.decode("utf-8"))
    except (ValueError, RecursionError) as exc:
        raise Incompatible("invalid_decision") from exc


def _probability(p):
    """Exclude booleans and non-finite numeric scores."""
    return type(p) in (float, int) and 0 <= p <= 1


def _verify(reply, criteria):
    """Check model identity and the single requested answer."""
    error = "invalid_decision"
    require(isinstance(reply, dict) and reply.get("model") == MODEL, error)
    require(reply.get("error") is None, error)
    answers = reply.get("answers")
    require(isinstance(answers, dict) and set(answers) == {"operation"}, error)
    answer = answers["operation"]
    require(isinstance(answer, dict) and answer.get("type") == "choice", error)
    return _winner(answer, criteria)


def _winner(answer, criteria):
    """Require a complete normalized distribution and one confident maximum."""
    error = "invalid_decision"
    choice = answer.get("choice")
    scores = answer.get("probabilities")
    confidence = answer.get("confidence")
    require(isinstance(choice, str) and choice in criteria, error)
    require(isinstance(scores, dict) and scores.keys() == criteria.keys(), error)
    require(
        all(_probability(p) for p in scores.values())
        and math.isclose(sum(scores.values()), 1, abs_tol=1e-5),
        error,
    )
    require(_probability(confidence) and math.isclose(confidence, scores[choice], abs_tol=1e-6), error)
    require(all(scores[choice] > p for k, p in scores.items() if k != choice), error)
    require(choice != "reject" and scores[choice] >= MIN_CONFIDENCE, "uncertain_decision")
    return choice


def _intent(prompt, fmt):
    """Check explicit format and action constraints before asking the model."""
    require(isinstance(prompt, str) and 0 < len(prompt) <= 256 and prompt.isprintable(), "invalid_prompt")
    text = prompt.casefold()
    require(
        not re.search(
            r"[^\w ?.,!\-]|\b(?:or|lub|albo|nie|not|delete|execute|usuń|wykonaj|shell|sql|yaml|xml|dsl)\b",
            text,
        ),
        "unsupported_request",
    )
    text = re.sub(r"\b(?:ndjson|json lines)\b", "jsonl", text)
    formats = re.findall(r"\b(?:jsonl?|csv)\b", text)
    if formats and formats[0] == fmt:
        formats.pop(0)
    actions = [
        op
        for op, pattern in (
            (
                "describe",
                r"\b(?:typ\w*|struktur\w*|structure|describe|opisz|schema\w*)\b",
            ),
            ("wrap", r"\b(?:wrap|opakuj|zawiń|zawin|umieść)\b"),
            ("flatten", r"\b(?:flatten|spłaszcz|splaszcz)\b"),
        )
        if re.search(pattern, text)
    ]
    hints = actions + formats
    require(len(hints) <= 1, "unsupported_request")
    if hints:
        return hints[0]
    # Indirect requests leave the choice entirely to D1, including refusal.
    require(
        re.search(
            r"\b(?:pól|pola|pol|fields?|columns?|kolumn\w*|spreadsheet|arkusz\w*|wiersz\w*|rows?|lines?|record\w*|rekord\w*|list\w*|tablic\w*)\b",
            text,
        ),
        "unsupported_request",
    )
    return None


def choose(prompt, fmt, options):
    """Accept a compatible catalog ID selected by D1 or refuse the request."""
    expected = _intent(prompt, fmt)
    require(expected is None or expected in options, "incompatible_operation")
    criteria = {**options, "reject": "unclear or other task"}
    question = {
        "type": "choice",
        "instructions": f"Input {fmt.upper()}. Select the requested output. Reject unrelated or ambiguous requests.",
        "criteria": criteria,
    }
    reply = _request({"model": MODEL, "state": prompt, "questions": {"operation": question}})
    choice = _verify(reply, criteria)
    require(expected is None or choice == expected, "conflicting_decision")
    return choice
