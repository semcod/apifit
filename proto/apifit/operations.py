"""Finite, local transformations of UTF-8 records."""

import csv
import io
import json
import math
from decimal import Decimal, InvalidOperation

from .mapping import Incompatible, require

LIMIT = 1_048_576
FORMATS = ("json", "jsonl", "csv")
# id -> (accepted input formats, output format, instruction for System One)
OPERATIONS = {
    "json": (("csv", "jsonl"), "json", "JSON array of rows / tablica JSON"),
    "jsonl": (("csv", "json"), "jsonl", "JSONL or NDJSON / osobny JSON na linię"),
    "csv": (("json", "jsonl"), "csv", "CSV table / tabela CSV"),
    "describe": (FORMATS, "json", "show field names and types / pokaż pola i typy"),
    "flatten": (("json", "jsonl"), "json", "flatten nested fields / spłaszcz zagnieżdżone pola"),
    "wrap": (("json",), "json", "wrap one object in a list / opakuj obiekt w listę"),
}


def catalog():
    """Describe supported conversions independently of any input records."""
    return [
        {"id": k, "inputs": list(i), "output": o, "description": d} for k, (i, o, d) in OPERATIONS.items()
    ]


def _unique(items):
    """Reject duplicate JSON object keys at every level."""
    result = dict(items)
    require(len(result) == len(items), "duplicate_key")
    return result


def _number(text):
    """Reject numeric values that would silently change on a JSON round trip."""
    number = float(text)
    require(math.isfinite(number) and Decimal(str(number)) == Decimal(text), "unsafe_number")
    return number


def decode(text):
    """Apply strict parsing to records and model responses alike."""
    return json.loads(text, object_pairs_hook=_unique, parse_float=_number, parse_constant=_number)


def _depth(value, depth=0):
    """Bound recursion and reject blank keys before any transformation."""
    require(depth <= 32, "too_deep")
    if isinstance(value, dict):
        for key, child in value.items():
            require(key.strip(), "empty_key")
            _depth(child, depth + 1)
    if isinstance(value, list):
        for child in value:
            _depth(child, depth + 1)


def _records(text, fmt):
    """Read records without inferring numeric types from CSV cells."""
    if fmt == "json":
        return decode(text)
    if fmt == "jsonl":
        return [decode(line) for line in io.StringIO(text)]
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    keys = next(reader, [])
    require(keys and len(keys) == len(set(keys)) and all(key.strip() for key in keys), "invalid_header")
    # When rendering JSON, even a single long column name repeats in every record.
    header_size = len(json.dumps(keys, ensure_ascii=False).encode())
    rows = []
    for row in reader:
        require((len(rows) + 1) * header_size <= 4 * LIMIT, "output_too_large")
        require(len(rows) < 10000, "invalid_rows")
        rows.append(dict(zip(keys, row, strict=True)))
    return rows


def parse(data, fmt):
    """Validate the entire input locally and remember single-object shape."""
    require(fmt in FORMATS and isinstance(data, bytes) and 0 < len(data) <= LIMIT, "invalid_input")
    try:
        value = _records(data.decode("utf-8-sig"), fmt)
        single = isinstance(value, dict)
        rows = [value] if single else value
        require(isinstance(rows, list) and 0 < len(rows) <= 10000, "invalid_rows")
        for row in rows:
            require(isinstance(row, dict) and row, "invalid_record")
            _depth(row)
        json.dumps(rows, ensure_ascii=False).encode("utf-8")
        return rows, single
    except Incompatible:
        raise
    except (ValueError, RecursionError, csv.Error, InvalidOperation) as exc:
        raise Incompatible("invalid_input") from exc


def _tabular(rows):
    """Check that CSV can represent all fields as text without missing cells."""
    keys = rows[0].keys()
    return all(row.keys() == keys and all(isinstance(v, str) for v in row.values()) for row in rows)


def options(rows, single, fmt):
    """Offer only structurally applicable choices to D1."""
    result = {k: d for k, (i, _, d) in OPERATIONS.items() if fmt in i}
    if not single:
        result.pop("wrap", None)
    if not any(isinstance(v, dict) for row in rows for v in row.values()):
        result.pop("flatten", None)
    if "csv" in result and not _tabular(rows):
        del result["csv"]
    return result


def _csv(rows):
    """Keep the first record’s column order and reject formula-like cells."""
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    keys = rows[0].keys()

    def write(cells):
        """Check column names and data cells with the same spreadsheet guard."""
        for cell in cells:
            require(
                not cell.lstrip().startswith(("=", "+", "-", "@"))
                and not any(c in cell for c in "\t\r\n\0"),
                "unsafe_csv",
            )
        writer.writerow(cells)

    write(keys)
    for row in rows:
        write([row[k] for k in keys])
    return buffer.getvalue()


def _flatten(row, budget):
    """Expand object paths while limiting repeated prefix growth across rows."""
    fields = {}

    def visit(obj, prefix):
        """Reject ambiguous separators before joining the next path segment."""
        for key, value in obj.items():
            require("." not in key, "ambiguous_path")
            name = prefix + key
            if isinstance(value, dict) and value:
                visit(value, name + ".")
            else:
                budget[0] -= len(name)
                require(budget[0] >= 0, "output_too_large")
                fields[name] = value

    visit(row, "")
    return fields


def _describe(rows):
    """Collect the observed top-level types without sample values."""
    types = {
        str: "string",
        bool: "boolean",
        int: "integer",
        float: "number",
        type(None): "null",
        dict: "object",
        list: "array",
    }
    fields = {}
    for row in rows:
        for key, value in row.items():
            fields.setdefault(key, set()).add(types[type(value)])
    return {"rows": len(rows), "fields": {k: sorted(v) for k, v in fields.items()}}


def render(operation, rows):
    """Serialize an already validated selection for stdout."""
    if operation == "csv":
        return _csv(rows)

    def line(obj):
        """Terminate each compact JSON document with one line feed."""
        return json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n"

    if operation == "jsonl":
        return "".join(line(r) for r in rows)
    if operation == "describe":
        return line(_describe(rows))
    if operation == "flatten":
        budget = [4 * LIMIT]
        return line([_flatten(r, budget) for r in rows])
    require(operation in ("wrap", "json"), "unsupported_operation")
    return line(rows)
