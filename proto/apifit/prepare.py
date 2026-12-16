"""Prepare records on stdout. Only the bounded instruction goes to local D1."""

import json
import sys

from . import decision
from .events import Events
from .mapping import Incompatible, require
from .operations import FORMATS, LIMIT, OPERATIONS, catalog, options, parse, render


def prepare(data: bytes, fmt: str, *, prompt=None, operation=None, log=None) -> str:
    """Return UTF-8 text. Supply either a D1 instruction or an explicit offline operation."""
    require(isinstance(data, bytes), "invalid_input")
    events = Events(log, data, operation is None)
    events.emit("started")
    try:
        require((operation is None) != (prompt is None), "choose_one_mode")
        rows, single = parse(data, fmt)
        available = options(rows, single, fmt)
        if operation is None:
            operation = decision.choose(prompt, fmt, available)
        require(isinstance(operation, str) and operation in available, "incompatible_operation")
        result = render(operation, rows)
        require(len(result.encode()) <= 4 * LIMIT, "output_too_large")
    except Incompatible as exc:
        events.emit("rejected", reason=exc.code)
        raise
    events.emit("completed", operation)
    return result


def register(commands):
    """Expose the preparation modes on the existing parser."""
    cmd = commands.add_parser("prepare", help="Choose one data conversion with local d1:2b or --operation")
    cmd.add_argument(
        "prompt", nargs="?", help="Short PL/EN instruction sent to local D1. Never include secrets."
    )
    cmd.add_argument("--input", default="-", help="UTF-8 file or - for stdin")
    cmd.add_argument("--from", dest="fmt", choices=FORMATS, default="json")
    cmd.add_argument("--list", action="store_true", help="List the fixed offline catalog")
    cmd.add_argument("--operation", choices=tuple(OPERATIONS), help="Choose manually without D1")
    cmd.add_argument("--log", action="store_true", help="Write WellManifest JSONL events on stderr")


def run(args):
    """Read a bounded input and emit a result only after complete validation."""
    try:
        if args.list:
            require(args.prompt is None and args.operation is None, "choose_one_mode")
            print(json.dumps(catalog(), ensure_ascii=False, indent=2))
            return 0
        require((args.prompt is None) != (args.operation is None), "choose_one_mode")
        if args.input == "-":
            data = sys.stdin.buffer.read(LIMIT + 1)
        else:
            with open(args.input, "rb") as stream:
                data = stream.read(LIMIT + 1)
        result = prepare(
            data,
            args.fmt,
            prompt=args.prompt,
            operation=args.operation,
            log=sys.stderr if args.log else None,
        )
        sys.stdout.buffer.write(result.encode())
        return 0
    except Incompatible as exc:
        code = exc.code
    except OSError:
        code = "io_error"
    if not args.log or code in ("io_error", "choose_one_mode"):
        print("apifit prepare: " + code, file=sys.stderr)
    return 2
