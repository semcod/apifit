"""The prompt chooses a reviewed operation. It is never a program."""

import asyncio
import json
import os
import shlex
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest
from apifit import Incompatible, ask

ROOT = Path(__file__).parents[1]
EXAMPLE = ROOT / "examples" / "commands.json"


def registry():
    return json.loads(EXAMPLE.read_text())


@pytest.mark.parametrize(
    "prompt,argv",
    [
        ("Czy mam login do https://Example.ORG/?", ["lockerless", "find", "example.org", "--vault-only"]),
        ("proszę znajdz konto dla A.example.org", ["lockerless", "find", "a.example.org", "--vault-only"]),
        ("Find login for test.example", ["lockerless", "find", "test.example", "--vault-only"]),
        ("sprawdź lockerless", ["lockerless", "doctor"]),
        ("Pokaż ostatnie 5 commitów", ["git", "log", "-n", "5", "--oneline"]),
        ("please show git status", ["git", "status", "--short", "--branch"]),
        ("list files", ["ls", "-la"]),
        ("gdzie jestem?", ["pwd"]),
        ("show koru schema", ["koru", "api", "invoke", "semcod", "--method", "schema"]),
    ],
)
def test_previews(prompt, argv, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("unexpected process launch")

    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(os, "system", forbidden)
    result = ask(prompt)
    assert result["argv"] == shlex.split(result["shell"]) == argv
    assert result["executed"] is False
    assert result["schema"] == "apifit/ask/v1"


@pytest.mark.parametrize(
    "prompt",
    [
        "",
        " " * 12,
        "a" * 513,
        None,
        "ls -la",
        "usuń plik",
        "pokaż ostatnie 101 commitów",
        "find example.org; echo x",
        "find $(pwd)",
        "find example.org\n",
        "find https://name@site.test",
        "find --version",
        "find example.org/path",
        "find example.org --json",
        "find example..org",
        "find https://éxample.org",
        "find example.org:443",
        "show git status | cat",
        "please",
    ],
)
def test_fail_closed(prompt):
    with pytest.raises(Incompatible):
        ask(prompt)


def test_one_posix_argument_for_a_file_name():
    doc = registry()
    before = deepcopy(doc)
    path = "O'Brien i Łódź.txt"
    result = ask("Pokaż historię pliku " + path, doc)
    assert result["argv"] == shlex.split(result["shell"]) == ["git", "log", "--oneline", "--", path]
    assert doc == before
    with pytest.raises(Incompatible, match="unknown_intent"):
        ask("show git status", doc)


@pytest.mark.parametrize("suffix", ["-other", "@file", "x && pwd", "x\ny", "x > y", "x `date`"])
def test_option_and_operator_rejection(suffix):
    with pytest.raises(Incompatible):
        ask("show history for " + suffix, registry())


@pytest.mark.parametrize(
    "change,reason",
    [
        ({"readOnly": False}, "read_only_required"),
        ({"readOnly": "true"}, "read_only_required"),
        ({"cli": {"commandTemplate": "git log -- {other}"}}, "conflicting_binding"),
        ({"cli": {"commandTemplate": "git log -- {file} | cat"}}, "invalid_template"),
        ({"cli": {"commandTemplate": "git log -- {file}", "binary": "other"}}, "conflicting_binding"),
        ({"parameters": []}, "conflicting_binding"),
    ],
)
def test_bad_definition(change, reason):
    doc = registry()
    doc["endpoints"][0].update(change)
    with pytest.raises(Incompatible, match=reason):
        ask("show history for text.md", doc)


def test_ambiguous_intent_with_write():
    doc = registry()
    doc["endpoints"].append({**doc["endpoints"][0], "id": "other", "readOnly": False})
    with pytest.raises(Incompatible, match="ambiguous_intent"):
        ask("show history for file", doc)


def test_multiple_typed_values():
    doc = registry()
    row = doc["endpoints"][0]
    row["cli"]["commandTemplate"] = "git log -n {count} -- {file}"
    row["nlIntents"] = [{"lang": "en", "phrases": ["show {count} commits for {file}"]}]
    row["parameters"].append(
        {"name": "count", "type": "integer", "location": "flag", "required": True, "enum": [1, 2]}
    )
    assert ask("show 2 commits for f", doc)["argv"] == ["git", "log", "-n", "2", "--", "f"]
    for bad in ["three", "3", "0", "true"]:
        with pytest.raises(Incompatible, match="invalid_argument"):
            ask(f"show {bad} commits for f", doc)


def command(*args, text=""):
    return subprocess.run(
        [sys.executable, "-m", "apifit", "ask", *args],
        capture_output=True,
        text=True,
        input=text,
        env={**os.environ, "PYTHONPATH": str(ROOT)},
        check=False,
        timeout=20,
    )


def test_cli_streams():
    res = command("czy mam login do example.org?")
    assert res.returncode == 0 and res.stdout == "lockerless find example.org --vault-only\n"
    res = command("-", "--json", text="gdzie jestem?\n")
    assert res.returncode == 0 and json.loads(res.stdout) == ask("gdzie jestem?")
    res = command("show history for a b", "--registry", str(EXAMPLE))
    assert res.returncode == 0 and res.stdout == "git log --oneline -- 'a b'\n"
    res = command("private-value")
    assert res.returncode == 2 and not res.stdout and "private-value" not in res.stderr
    res = command("gdzie jestem", "--registry", "-", "--json", text="null")
    assert res.returncode == 2 and json.loads(res.stdout)["executed"] is False


def test_opt_in_mcp():
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def verify():
        server = StdioServerParameters(
            command=sys.executable,
            args=["-m", "apifit", "mcp", "--commands"],
            env={"PYTHONPATH": str(ROOT), "PATH": os.environ["PATH"], "PYTHONDONTWRITEBYTECODE": "1"},
        )
        async with stdio_client(server) as (r, w), ClientSession(r, w) as session:
            await session.initialize()
            tools = {t.name: t for t in (await session.list_tools()).tools}
            assert set(tools) == {"apifit_ask", "apifit_match"}
            assert tools["apifit_ask"].annotations.readOnlyHint
            prompt = "czy mam login do example.org?"
            result = await session.call_tool("apifit_ask", {"prompt": prompt})
            assert not result.isError and result.structuredContent == ask(prompt)
            assert (await session.call_tool("apifit_ask", {"prompt": "ls -la"})).isError

    asyncio.run(asyncio.wait_for(verify(), timeout=30))


def _koru_profile():
    """Build the same read projection as a fresh Koru schema response."""
    import hashlib

    from test_koru import snapshot

    doc = snapshot()
    rows = doc["api"]["endpoints"]
    for row in rows:
        key = row["id"].split(".")[1]
        row["nlIntents"] = [{"lang": "pl", "phrases": ["opisz " + key, "sprawdź " + key]}]
        row["cli"] = {"binary": "koru", "commandTemplate": "koru api invoke " + row["id"]}
    revision = hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()
    doc["registry"]["revision"] = revision
    for op in doc["registry"]["operations"]:
        op["deploymentRevision"] = revision
    return doc


def test_koru_describe_only():
    doc = _koru_profile()
    result = ask("opisz regix", doc)
    assert shlex.split(result["shell"]) == [
        "koru",
        "api",
        "invoke",
        "semcod.regix",
        "--body",
        '{"action":"describe"}',
    ]
    with pytest.raises(Incompatible, match="unsupported_intent"):
        ask("sprawdź regix", doc)
    doc["api"]["endpoints"][0]["cli"]["commandTemplate"] = "other"
    with pytest.raises(Incompatible, match="revision_mismatch"):
        ask("opisz regix", doc)


def test_dont_treat_partial_snapshots_as_local_commands():
    with pytest.raises(Incompatible, match="invalid_snapshot"):
        ask("show history for f", {"api": registry()})
    with pytest.raises(Incompatible):
        ask("show history for f", {"schema": "wellmanifest.api-registry/v1", "endpoints": [None]})


def test_embedded_ask_does_not_load_jsonschema():
    code = (
        "import sys, json; from apifit import ask; "
        "ask('show history for f', json.loads(sys.stdin.read())); "
        "assert 'jsonschema' not in sys.modules"
    )
    subprocess.run(
        [sys.executable, "-c", code],
        input=json.dumps(registry()),
        env={**os.environ, "PYTHONPATH": str(ROOT)},
        text=True,
        check=True,
    )


@pytest.mark.parametrize("effects", [["write"], ["read", "process"], ["network"], ["future"], None, "read"])
def test_conflicting_effects(effects):
    doc = registry()
    doc["endpoints"][0]["effects"] = effects
    with pytest.raises(Incompatible, match="read_only_required"):
        ask("show history for f", doc)


def test_confirmable_actions_are_not_implicitly_read_only():
    doc = registry()
    doc["endpoints"][0]["requiresConfirmation"] = True
    with pytest.raises(Incompatible, match="confirmation_required"):
        ask("show history for f", doc)


def test_question_mark_on_a_registered_phrase():
    doc = registry()
    row = doc["endpoints"][0]
    row["nlIntents"] = [{"lang": "pl", "phrases": ["co potrafisz?"]}]
    row["parameters"] = []
    row["effects"] = ["read"]
    row["cli"]["commandTemplate"] = "git help"
    assert ask("Co potrafisz?", doc) == ask("co potrafisz", doc)
