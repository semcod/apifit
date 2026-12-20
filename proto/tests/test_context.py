import copy
import shlex
import subprocess

import pytest

from apifit import Incompatible, ask
from apifit.context import ask_context


def registry():
    return {"schema": "wellmanifest.api-registry/v1", "version": "1.0.0",
            "services": [{"id": "gitev", "name": "GitEv", "protocol": "cli"}],
            "endpoints": [{"id": "gitev.status", "service": "gitev", "protocol": "cli", "title": "status",
                           "readOnly": True, "effects": ["read"], "requiresConfirmation": False,
                           "cli": {"binary": "gitev", "commandTemplate": "gitev status"},
                           "parameters": [], "nlIntents": [{"lang": "pl", "phrases": ["pokaż sesje"]},
                                                          {"lang": "en", "phrases": ["show sessions"]}],
                           "x-apifit-context": [{"name": "config", "flag": "--config", "type": "string", "required": True},
                                                {"name": "limit", "flag": "--limit", "type": "integer", "required": False, "enum": [1, 2]},
                                                {"name": "detail", "flag": "--detail", "type": "boolean", "required": False}]}]}


def test_context_preserves_argument_boundaries_and_original_contract(monkeypatch):
    monkeypatch.setattr(subprocess, "Popen", lambda *_a, **_kw: pytest.fail("preview must never execute"))
    doc = registry()
    before = copy.deepcopy(doc)
    result = ask_context("pokaż sesje", doc, {"config": "a path/O'Brien.json", "limit": 2, "detail": False})
    assert result["argv"] == ["gitev", "status", "--config", "a path/O'Brien.json", "--limit", "2", "--detail", "false"]
    assert result["argv"] == shlex.split(result["shell"])
    assert result["executed"] is False and doc == before
    assert ask("show sessions", doc)["argv"] == ["gitev", "status"]


@pytest.mark.parametrize("context,reason", [
    ({}, "missing_context"),
    ({"config": "x", "unknown": "y"}, "unknown_context"),
    ({"config": "--submit"}, "invalid_argument"),
    ({"config": "@file"}, "invalid_argument"),
    ({"config": "line\nbreak"}, "invalid_context_argument"),
    ({"config": ""}, "invalid_context_argument"),
    ({"config": 1}, "invalid_context_argument"),
    ({"config": "x", "limit": True}, "invalid_context_argument"),
    ({"config": "x", "limit": 3}, "invalid_argument"),
    ({"config": "x", "detail": "false"}, "invalid_context_argument"),
])
def test_context_fail_closed(context, reason):
    with pytest.raises(Incompatible, match=reason):
        ask_context("show sessions", registry(), context)


def test_context_never_overrides_model_or_native_arguments():
    doc = registry()
    row = doc["endpoints"][0]
    row["parameters"] = [{"name": "config", "location": "arg", "type": "string", "required": True}]
    row["cli"]["commandTemplate"] = "gitev status --config {config}"
    row["nlIntents"] = [{"lang": "en", "phrases": ["show sessions for {config}"]}]
    with pytest.raises(Incompatible, match="conflicting_context_binding"):
        ask_context("show sessions for original", doc, {"config": "override"})


@pytest.mark.parametrize("template", ["gitev status --config=original", "gitev status --"])
def test_context_cannot_override_fixed_flag_or_follow_end_of_options(template):
    doc = registry()
    doc["endpoints"][0]["cli"]["commandTemplate"] = template
    with pytest.raises(Incompatible, match="conflicting_context_binding"):
        ask_context("show sessions", doc, {"config": "override"})


def test_context_does_not_authorize_mutations():
    doc = registry()
    doc["endpoints"][0]["readOnly"] = False
    with pytest.raises(Incompatible, match="read_only_required"):
        ask_context("show sessions", doc, {"config": "x"})
