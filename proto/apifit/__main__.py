"""One JSON document per command. Use '-' to read standard input."""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import Incompatible, fit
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


def serve():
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

    server.run(transport="stdio")


def main():
    """Handle a file-based fit or start the stdio MCP server."""
    parser = argparse.ArgumentParser(prog="apifit", description=__doc__)
    facts = probe()
    if facts["issues"]:
        print("apifit warning", facts["issues"], file=sys.stderr)
    parser.add_argument("--version", action="version", version=json.dumps(facts))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("mcp")
    command = commands.add_parser("fit")
    for arg in ("source", "target", "operation", "payload"):
        command.add_argument(arg)
    command.add_argument("--via", choices=["mcp", "uri", "http"])
    command.add_argument("--mode", choices=["adapt", "pipe"], default="adapt")
    command.add_argument("--reply")
    args = parser.parse_args()
    if args.command == "mcp":
        try:
            return serve()
        except ImportError:
            parser.error("Install apifit[mcp] to enable stdio")
    try:
        if [args.source, args.target, args.payload, args.reply].count("-") > 1:
            raise Incompatible("multiple_stdin")
        result = fit(
            _load(args.source),
            _load(args.target),
            args.operation,
            _load(args.payload),
            mode=args.mode,
            via=args.via,
            reply=_load(args.reply) if args.reply else None,
        )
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
