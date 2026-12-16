"""Regression and trust boundary tests. No model or network required."""

import hashlib
import io
import json
import sys
from unittest.mock import Mock

import pytest
from apifit import Incompatible, decision
from apifit.__main__ import main
from apifit.operations import LIMIT, catalog
from apifit.prepare import prepare

CSV = b'name,code\r\n"PRIVATE, NAME",001\r\n'
ROW = '{"name":"PRIVATE, NAME","code":"001"}'


@pytest.fixture(autouse=True)
def transport(monkeypatch):
    client = Mock(side_effect=AssertionError("unexpected network access"))
    monkeypatch.setattr(decision.http.client, "HTTPConnection", client)
    return client


def answer(choice="json", scores=None):
    if scores is None:
        scores = {op: 0.91 if choice == op else 0.03 for op in ("json", "jsonl", "describe", "reject")}
    return {
        "model": "d1:2b",
        "answers": {
            "operation": {
                "type": "choice",
                "choice": choice,
                "confidence": scores.get(choice, 1),
                "probabilities": scores,
            }
        },
    }


def test_default_d1_excludes_data_and_uses_loopback(transport, monkeypatch):
    monkeypatch.delenv("APIFIT_D1_PORT", raising=False)
    transport.side_effect = None
    client = transport.return_value
    response = client.getresponse.return_value
    response.status = 200
    response.read.return_value = json.dumps(answer()).encode()
    prompt = "Zamień CSV na JSON"
    assert prepare(CSV, "csv", prompt=prompt) == f"[{ROW}]\n"
    transport.assert_called_once_with("127.0.0.1", 11434, timeout=12)
    method, path, body, _ = client.request.call_args.args
    assert (method, path) == ("POST", "/v1/systemone")
    p = json.loads(body)
    assert p["model"] == "d1:2b" and p["state"] == prompt
    assert set(p["questions"]["operation"]["criteria"]) == {"json", "jsonl", "describe", "reject"}
    assert b"PRIVATE" not in body and b"001" not in body and b'"code"' not in body
    client.close.assert_called_once()


def test_indirect_request(monkeypatch):
    monkeypatch.setattr(decision, "_request", lambda _: answer("describe"))
    assert json.loads(prepare(CSV, "csv", prompt="Pokaż nazwy pól"))["fields"] == {
        "name": ["string"],
        "code": ["string"],
    }


@pytest.mark.parametrize(
    "reply",
    [
        None,
        {},
        {"model": "wrong", "answers": answer()["answers"]},
        answer("reject"),
        answer("rm -rf"),
        answer("jsonl"),
        answer("json", {"json": 1}),
        answer("json", {"json": 0.55, "jsonl": 0.25, "reject": 0.1, "describe": 0.1}),
        answer("json", {"json": True, "jsonl": 0, "reject": 0, "describe": 0}),
        answer("json", {"json": 0.9, "jsonl": 0.9, "reject": 0, "describe": 0}),
        answer("json", {"json": float("nan"), "jsonl": 0, "reject": 0, "describe": 0}),
        {
            "model": "d1:2b",
            "answers": {"operation": {**answer()["answers"]["operation"], "confidence": 0.96}},
        },
    ],
)
def test_bad_untrusted_or_conflicting_decision(monkeypatch, reply):
    monkeypatch.setattr(decision, "_request", lambda _: reply)
    with pytest.raises(Incompatible):
        prepare(CSV, "csv", prompt="convert CSV to JSON")


@pytest.mark.parametrize(
    ("status", "body"),
    [(302, b"{}"), (500, b""), (200, b"{"), (200, b"x" * 16385), (200, b'{"model":"x","model":"d1:2b"}')],
)
def test_no_redirect_or_fallback(transport, status, body):
    transport.side_effect = None
    response = transport.return_value.getresponse.return_value
    response.status = status
    response.read.return_value = body
    with pytest.raises(Incompatible):
        prepare(CSV, "csv", prompt="convert to JSON")
    assert transport.call_count == 1


def test_timeout(transport):
    transport.side_effect = TimeoutError
    with pytest.raises(Incompatible, match="model_unavailable"):
        prepare(CSV, "csv", prompt="convert to JSON")


@pytest.mark.parametrize(
    "prompt",
    [
        "",
        "x" * 257,
        "run bash",
        "json lub jsonl",
        "wykonaj policy-dsl",
        "yaml",
        "json;ls",
        "json\nsecret",
        "convert csv to xml",
    ],
)
def test_prompt_rejected_before_connection(prompt):
    with pytest.raises(Incompatible):
        prepare(CSV, "csv", prompt=prompt)


def test_deterministic_catalog_and_roundtrip():
    assert {e["id"] for e in catalog()} == {"json", "csv", "jsonl", "wrap", "flatten", "describe"}
    lines = prepare(CSV, "csv", operation="jsonl")
    assert lines == ROW + "\n"
    rows = prepare(lines.encode(), "jsonl", operation="json")
    assert rows == prepare(ROW.encode(), "json", operation="wrap")
    assert prepare(rows.encode(), "json", operation="csv").encode() == CSV
    assert prepare(b'{"a":{"b":[1]},"c":{}}', "json", operation="flatten") == '[{"a.b":[1],"c":{}}]\n'
    assert json.loads(prepare(b'{"a":1}\n{"a":true}\n{"a":null}', "jsonl", operation="describe")) == {
        "fields": {"a": ["boolean", "integer", "null"]},
        "rows": 3,
    }


@pytest.mark.parametrize(
    ("data", "fmt"),
    [
        (b'{"a":1,"a":2}', "json"),
        (b"{}", "json"),
        (b'{"n":1e999}', "json"),
        (b'{"n":NaN}', "json"),
        (b'{"n":1.1234567890123456789}', "json"),
        (b'{"n":"\\ud800"}', "json"),
        (b'{"a":[]}', "yaml"),
        (b'{"a":1}\n\n', "jsonl"),
        (b"[]", "jsonl"),
        (b"a,a\nx,y", "csv"),
        (b"a,b\nx", "csv"),
        (b"a\n\xff", "csv"),
        (b"x" * (LIMIT + 1), "json"),
        (b'{"a":' + b"[" * 40 + b"]" * 40 + b"}", "json"),
    ],
)
def test_invalid_input_never_reaches_model(data, fmt):
    with pytest.raises(Incompatible):
        prepare(data, fmt, prompt="show fields")


@pytest.mark.parametrize(
    ("data", "op"),
    [
        (b'{"a":1}', "csv"),
        (b'{"=a":"1"}', "csv"),
        (b'{"a":"  +1"}', "csv"),
        (b'[{"a":"x"},{"b":"y"}]', "csv"),
        (b'{"a":{"b":1},"a.b":3}', "flatten"),
        (b'[{"a":1}]', "wrap"),
        (b'{"x":"x"}', "run"),
    ],
)
def test_refuse_loss_or_unsafe_render(data, op):
    with pytest.raises(Incompatible):
        prepare(data, "json", operation=op)


def test_cli_and_chain(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["apifit", "prepare", "--list"])
    assert main() == 0 and json.loads(capsys.readouterr().out) == catalog()
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(CSV)))
    monkeypatch.setattr(sys, "argv", ["apifit", "prepare", "--from", "csv", "--operation", "json", "--log"])
    assert main() == 0
    out, err = capsys.readouterr()
    assert out == f"[{ROW}]\n" and "PRIVATE" not in err
    start, finish = map(json.loads, err.splitlines())
    assert finish["previousHash"] == start["eventHash"]
    assert finish["causationId"] == start["eventId"]
    assert finish["subjectRef"] == "operation:apifit/json"
    for event in (start, finish):
        expected = event.pop("eventHash")
        assert (
            hashlib.sha256(json.dumps(event, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            == expected
        )


def test_rejected_log(monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(CSV)))
    monkeypatch.setattr(sys, "argv", ["apifit", "prepare", "--from", "csv", "json or jsonl", "--log"])
    assert main() == 2
    out, err = capsys.readouterr()
    assert not out and "PRIVATE" not in err and "json or jsonl" not in err
    assert json.loads(err.splitlines()[1])["outcome"] == "REJECTED"


def test_header_expansion_is_bounded():
    data = b"a" * 100000 + b"\n" + b"x\n" * 50
    with pytest.raises(Incompatible, match="output_too_large"):
        prepare(data, "csv", prompt="convert to json")


def test_flatten_with_fields_is_one_request(monkeypatch):
    def select(request):
        choices = request["questions"]["operation"]["criteria"]
        assert "flatten" in choices and "csv" not in choices
        return answer("flatten", {k: float(k == "flatten") for k in choices})

    monkeypatch.setattr(decision, "_request", select)
    log = io.StringIO()
    result = prepare(b'{"name":{"x":1}}', "json", prompt="Spłaszcz zagnieżdżone pola", log=log)
    assert json.loads(result) == [{"name.x": 1}]
    assert json.loads(log.getvalue().splitlines()[1])["source"] == "apifit.prepare.d1_2b"


def test_provider_error_overrides_apparent_decision(monkeypatch):
    monkeypatch.setattr(decision, "_request", lambda _: {**answer(), "error": {"message": "failed"}})
    with pytest.raises(Incompatible, match="invalid_decision"):
        prepare(CSV, "csv", prompt="convert to JSON")
