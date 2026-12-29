"""One JSON document per command. Use '-' to read standard input."""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import Incompatible, ask, fit, prepare
from .compat_gate import evaluate_compat_gate, render_compat_gate_markdown
from .scoped_route import TRANSPORTS, route
from .version_probe import probe


def _unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise Incompatible("duplicate_key")
    return result


def _load(name):
    if name == "-":
        return json.load(sys.stdin, object_pairs_hook=_unique)
    with Path(name).open(encoding="utf-8") as file:
        return json.load(file, object_pairs_hook=_unique)


def serve(commands=False, scoped_routing=False):
    """Expose the same offline operation via the optional MCP SDK."""
    from mcp.server.fastmcp import FastMCP
    from mcp.types import ToolAnnotations

    server = FastMCP("apifit")

    @server.tool(
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False),
        structured_output=True,
    )
    def apifit_match(
        source: dict,
        target: dict,
        operation: str,
        payload: dict,
        via: str | None = None,
        reply: dict | None = None,
        mode: str = "adapt",
    ) -> dict[str, Any]:
        """Validate one message and prepare a request without performing I/O."""
        return fit(source, target, operation, payload, via=via, reply=reply, mode=mode)

    if commands:

        @server.tool(
            annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False),
            structured_output=True,
        )
        def apifit_ask(prompt: str) -> dict[str, Any]:
            """Preview a built-in Polish or English command. Never execute it."""
            return ask(prompt)

    if scoped_routing:

        @server.tool(
            annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False),
            structured_output=True,
        )
        def apifit_route(registry: dict, address: dict, payload: dict, via: str) -> dict[str, Any]:
            """Prepare a scoped read request from a trusted local registry."""
            return route(registry, address, payload, via=via)

    server.run(transport="stdio")


def _ask_input(args):
    """Read one bounded line and at most one optional host profile."""
    if args.registry == "-" and args.prompt == "-":
        raise Incompatible("multiple_stdin")
    prompt = args.prompt
    if prompt == "-":
        line = sys.stdin.readline(514)
        if len(line) > 513 or sys.stdin.read(1):
            raise Incompatible("invalid_prompt")
        prompt = line.removesuffix("\n")
    registry = _load(args.registry) if args.registry is not None else None
    if args.registry is not None and not isinstance(registry, dict):
        raise Incompatible("invalid_contract")
    return prompt, registry


def _ask(args):
    """Keep shell output copyable and errors off the shell stream."""
    try:
        prompt, registry = _ask_input(args)
        result = ask(prompt, registry)
        print(json.dumps(result, ensure_ascii=False) if args.json else result["shell"])
        return 0
    except Incompatible as exc:
        code = exc.code
    except (OSError, ValueError, RecursionError):
        code = "invalid_document"
    if args.json:
        print(json.dumps({"schema": "apifit/error/v1", "executed": False, "error": {"code": code}}))
    else:
        print(f"apifit ask: {code}. See apifit ask --help", file=sys.stderr)
    return 2


def _arguments():
    """Keep command discovery independent of prompt parsing."""
    parser = argparse.ArgumentParser(prog="apifit", description=__doc__)
    facts = {"issues": []} if sys.argv[1:2] in (["ask"], ["prepare"]) else probe()
    if facts["issues"]:
        print("apifit warning", facts["issues"], file=sys.stderr)
    parser.add_argument("--version", action="version", version=json.dumps(facts))
    commands = parser.add_subparsers(dest="command", required=True)
    prepare.register(commands)
    mcp = commands.add_parser("mcp")
    mcp.add_argument(
        "--commands", action="store_true", help="Also expose the built-in apifit_ask preview tool"
    )
    mcp.add_argument("--scoped-routing", action="store_true", help="Also expose apifit_route")
    preview = commands.add_parser(
        "ask",
        help="Translate a prompt into a shell preview",
        description="Preview one POSIX command without running it. Examples: czy mam login do example.org? / show git status / pokaż ostatnie 5 commitów",
    )
    preview.add_argument("prompt", help="One Polish or English request, or - for stdin")
    preview.add_argument(
        "--registry",
        metavar="FILE",
        help="Use a trusted local NL-API registry or Koru snapshot instead of built-ins",
    )
    output = preview.add_mutually_exclusive_group()
    output.add_argument(
        "--json", action="store_true", help="Print the operation, argv, shell and executed=false"
    )
    output.add_argument("--shell", action="store_true", help="Print the POSIX command only (default)")
    command = commands.add_parser("fit")
    for arg in ("source", "target", "operation", "payload"):
        command.add_argument(arg)
    command.add_argument("--via", choices=["mcp", "uri", "http", "uribus"])
    command.add_argument("--mode", choices=["adapt", "pipe"], default="adapt")
    command.add_argument("--reply")
    routing = commands.add_parser("route", help="Prepare a scoped request from a trusted registry")
    routing.add_argument("registry", help="Local scoped registry JSON")
    routing.add_argument("address", help="URLNI address JSON or - for stdin")
    routing.add_argument("payload", nargs="?", help="Operation arguments JSON, defaults to an empty object")
    routing.add_argument("--via", choices=TRANSPORTS, required=True)
    gate = commands.add_parser(
        "compat-gate",
        help="Compare pinned producer and consumer contracts before merge (offline, fail-closed)",
    )
    gate.add_argument("producer", help="Pinned producer contract bundle JSON or - for stdin")
    gate.add_argument("consumer", help="Pinned consumer contract bundle JSON or - for stdin")
    gate.add_argument("--require-envelope", action="store_true", help="Require matching envelope metadata")
    gate_out = gate.add_mutually_exclusive_group()
    gate_out.add_argument("--json", action="store_true", help="Emit JSON report (default)")
    gate_out.add_argument("--markdown", action="store_true", help="Emit deterministic Markdown matrix")
    return parser, parser.parse_args()


def _request(args):
    if args.command == "route":
        if [args.registry, args.address, args.payload].count("-") > 1:
            raise Incompatible("multiple_stdin")
        payload = _load(args.payload) if args.payload is not None else {}
        return route(_load(args.registry), _load(args.address), payload, via=args.via)
    if [args.source, args.target, args.payload, args.reply].count("-") > 1:
        raise Incompatible("multiple_stdin")
    return fit(
        _load(args.source),
        _load(args.target),
        args.operation,
        _load(args.payload),
        mode=args.mode,
        via=args.via,
        reply=_load(args.reply) if args.reply else None,
    )


def main():
    """Adapt a document, translate a prompt or start the stdio MCP server."""
    parser, args = _arguments()
    if args.command == "prepare":
        return prepare.run(args)
    if args.command == "ask":
        return _ask(args)
    if args.command == "mcp":
        try:
            return serve(args.commands, args.scoped_routing)
        except ImportError:
            parser.error("Install apifit[mcp] to enable stdio")
    if args.command == "compat-gate":
        try:
            if [args.producer, args.consumer].count("-") > 1:
                raise Incompatible("multiple_stdin")
            report = evaluate_compat_gate(
                _load(args.producer),
                _load(args.consumer),
                require_envelope=args.require_envelope,
            )
            if args.markdown:
                print(render_compat_gate_markdown(report), end="")
            else:
                print(json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2))
            return 0 if report["gate_decision"] == "pass" else 1
        except Incompatible as exc:
            error = {"code": exc.code, "where": exc.where}
        except (OSError, ValueError, RecursionError):
            error = {"code": "invalid_document"}
        print(json.dumps({"schema": "apifit/error/v1", "executed": False, "error": error}))
        return 2
    try:
        result = _request(args)
        print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))
        return 0
    except Incompatible as exc:
        error = {"code": exc.code, "where": exc.where}
    except (OSError, ValueError, RecursionError):
        error = {"code": "invalid_document"}
    print(json.dumps({"schema": "apifit/error/v1", "executed": False, "error": error}))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
