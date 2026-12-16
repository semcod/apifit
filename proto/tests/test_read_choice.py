"""Constrain the shared D1 read chooser to admitted operation IDs."""
from unittest.mock import Mock

import pytest

from apifit import Incompatible
from apifit.read_choice import choose_read_operation

REPO = "proc://diagit/query/repo/v1"
FINDINGS = "proc://diagit/query/findings/v1"
OPTIONS = {REPO: "Pokaż repozytorium / show repository", FINDINGS: "Show audit findings"}


def _reply(choice=REPO, scores=None):
    if scores is None:
        scores = {REPO: 0.8, FINDINGS: 0.15, "reject": 0.05}
    return {
        "model": "d1:2b",
        "answers": {"operation": {
            "type": "choice", "choice": choice, "confidence": scores.get(choice, 0.8), "probabilities": scores,
        }},
    }


@pytest.mark.parametrize("prompt", ["Pokaż repozytorium", "Show the repository"])
def test_choice_sends_only_read_candidates_to_d1(monkeypatch, prompt):
    request = Mock(return_value=_reply())
    monkeypatch.setattr("apifit.read_choice._request", request)
    assert choose_read_operation(prompt, OPTIONS) == REPO
    payload, = request.call_args.args
    assert set(payload) == {"model", "state", "questions"}
    assert payload["model"] == "d1:2b" and payload["state"] == prompt
    assert list(payload["questions"]) == ["operation"]
    assert payload["questions"]["operation"]["criteria"] == {
        **OPTIONS, "reject": "Unrelated or ambiguous request",
    }
    assert "reject" not in OPTIONS


@pytest.mark.parametrize("reply", [
    _reply("proc://diagit/query/admin/v1"),
    _reply("reject", {REPO: 0.05, FINDINGS: 0.05, "reject": 0.9}),
    _reply(REPO, {REPO: 0.5, FINDINGS: 0.5, "reject": 0.0}),
    _reply(REPO, {REPO: 0.55, FINDINGS: 0.30, "reject": 0.15}),
    {**_reply(), "model": "other-model"},
    {**_reply(), "answers": {**_reply()["answers"], "execute": True}},
])
def test_untrusted_or_uncertain_model_replies_fail(monkeypatch, reply):
    monkeypatch.setattr("apifit.read_choice._request", Mock(return_value=reply))
    with pytest.raises(Incompatible):
        choose_read_operation("Show repository", OPTIONS)


@pytest.mark.parametrize("options", [
    {}, {"reject": "Hide the refusal"}, {"id\nexecute": "Read"},
    {str(i): "Read" for i in range(9)}, {"valid": ""}, {"valid": "a" * 257},
])
def test_invalid_catalog_never_calls_model(monkeypatch, options):
    request = Mock()
    monkeypatch.setattr("apifit.read_choice._request", request)
    with pytest.raises(Incompatible, match="invalid_read_catalog"):
        choose_read_operation("Show repository", options)
    request.assert_not_called()


@pytest.mark.parametrize("prompt", ["", " ", "two\nlines", "a" * 257])
def test_invalid_prompt_never_calls_model(monkeypatch, prompt):
    request = Mock()
    monkeypatch.setattr("apifit.read_choice._request", request)
    with pytest.raises(Incompatible, match="invalid_prompt"):
        choose_read_operation(prompt, OPTIONS)
    request.assert_not_called()


def test_unavailable_model_keeps_refusal(monkeypatch):
    monkeypatch.setattr("apifit.read_choice._request", Mock(side_effect=Incompatible("model_unavailable")))
    with pytest.raises(Incompatible, match="model_unavailable"):
        choose_read_operation("Show repository", OPTIONS)
