"""B2 strict contract checks & B3 Python <-> Node.js cross-runtime parity tests (Atlas r6.39 O01)."""

from __future__ import annotations

import copy
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

PROTO_ROOT = Path(__file__).resolve().parents[1]
if str(PROTO_ROOT) not in sys.path:
    sys.path.insert(0, str(PROTO_ROOT))

from apifit import Incompatible, fit
from apifit.mapping import strict_json_equal, verify_round_trip

_PRODUCT_CATALOG_PY = {
    "tools": [
        {
            "name": "quoteProducts",
            "annotations": {"readOnlyHint": True},
            "inputSchema": {
                "type": "object",
                "x-apifit-message": "product-quote/v1",
                "additionalProperties": False,
                "required": ["items", "min_price_grosze"],
                "properties": {
                    "items": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["sku", "quantity", "unit_price_grosze"],
                            "properties": {
                                "sku": {"type": "string", "minLength": 1},
                                "quantity": {"type": "integer", "minimum": 1},
                                "unit_price_grosze": {
                                    "type": "integer",
                                    "minimum": 0,
                                    "x-apifit-unit": "PLN_grosz",
                                },
                                "note": {"type": ["string", "null"]},
                            },
                        },
                    },
                    "min_price_grosze": {
                        "type": "integer",
                        "minimum": 0,
                        "x-apifit-unit": "PLN_grosz",
                    },
                    "include_zero": {"type": "boolean"},
                },
            },
            "outputSchema": {
                "type": "object",
                "x-apifit-message": "product-quote-result/v1",
                "additionalProperties": False,
                "required": ["matched_skus", "total_grosze", "unit"],
                "properties": {
                    "matched_skus": {"type": "array", "items": {"type": "string"}},
                    "total_grosze": {
                        "type": "integer",
                        "minimum": 0,
                        "x-apifit-unit": "PLN_grosz",
                    },
                    "unit": {"type": "string", "const": "PLN_grosz"},
                },
            },
        }
    ]
}

_PRODUCT_CATALOG_NODE = {
    "tools": [
        {
            "name": "quoteProducts",
            "annotations": {"readOnlyHint": True},
            "inputSchema": {
                "type": "object",
                "x-apifit-message": "product-quote/v1",
                "additionalProperties": False,
                "required": ["items", "minPriceGrosze"],
                "properties": {
                    "items": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["sku", "quantity", "unitPriceGrosze"],
                            "properties": {
                                "sku": {"type": "string", "minLength": 1},
                                "quantity": {"type": "integer", "minimum": 1},
                                "unitPriceGrosze": {
                                    "type": "integer",
                                    "minimum": 0,
                                    "x-apifit-unit": "PLN_grosz",
                                },
                                "note": {"type": ["string", "null"]},
                            },
                        },
                    },
                    "minPriceGrosze": {
                        "type": "integer",
                        "minimum": 0,
                        "x-apifit-unit": "PLN_grosz",
                    },
                    "includeZero": {"type": "boolean"},
                },
            },
            "outputSchema": {
                "type": "object",
                "x-apifit-message": "product-quote-result/v1",
                "additionalProperties": False,
                "required": ["matchedSkus", "totalGrosze", "unit"],
                "properties": {
                    "matchedSkus": {"type": "array", "items": {"type": "string"}},
                    "totalGrosze": {
                        "type": "integer",
                        "minimum": 0,
                        "x-apifit-unit": "PLN_grosz",
                    },
                    "unit": {"type": "string", "const": "PLN_grosz"},
                },
            },
        }
    ]
}

_SYNTHETIC_REQUEST: dict[str, Any] = {
    "items": [
        {"sku": "FAB-A1", "quantity": 2, "unit_price_grosze": 1250, "note": "matte"},
        {"sku": "FAB-B2", "quantity": 3, "unit_price_grosze": 400, "note": None},
        {"sku": "FAB-C3", "quantity": 1, "unit_price_grosze": 0},
    ],
    "min_price_grosze": 500,
    "include_zero": False,
}

_NODE_EVAL_SCRIPT = r"""
const fs = require("fs");
const input = JSON.parse(fs.readFileSync(0, "utf8"));
if (!input || typeof input !== "object" || Array.isArray(input)) {
  console.error("invalid_root");
  process.exit(2);
}
if (!Number.isSafeInteger(input.minPriceGrosze) || input.minPriceGrosze < 0) {
  console.error("invalid_min_price");
  process.exit(2);
}
if (!Array.isArray(input.items)) {
  console.error("invalid_items");
  process.exit(2);
}
const includeZero = input.includeZero === undefined ? false : input.includeZero;
if (typeof includeZero !== "boolean") {
  console.error("invalid_include_zero");
  process.exit(2);
}
const matchedSkus = [];
let totalGrosze = 0;
for (const item of input.items) {
  if (!item || typeof item !== "object" || Array.isArray(item)) {
    process.exit(2);
  }
  if (typeof item.sku !== "string" || item.sku.length === 0) {
    process.exit(2);
  }
  if (!Number.isSafeInteger(item.quantity) || item.quantity < 1) {
    process.exit(2);
  }
  if (!Number.isSafeInteger(item.unitPriceGrosze) || item.unitPriceGrosze < 0) {
    process.exit(2);
  }
  if (Object.prototype.hasOwnProperty.call(item, "note")) {
    if (item.note !== null && typeof item.note !== "string") {
      process.exit(2);
    }
  }
  const keep = item.unitPriceGrosze >= input.minPriceGrosze || (includeZero && item.unitPriceGrosze === 0);
  if (keep) {
    matchedSkus.push(item.sku);
    totalGrosze += item.quantity * item.unitPriceGrosze;
  }
}
process.stdout.write(JSON.stringify({ matchedSkus, totalGrosze, unit: "PLN_grosz" }));
"""


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _eval_python(payload: dict[str, Any]) -> dict[str, Any]:
    include_zero = payload.get("include_zero", False)
    min_price = payload["min_price_grosze"]
    matched: list[str] = []
    total = 0
    for item in payload["items"]:
        price = item["unit_price_grosze"]
        if price >= min_price or (include_zero and price == 0):
            matched.append(item["sku"])
            total += item["quantity"] * price
    return {"matched_skus": matched, "total_grosze": total, "unit": "PLN_grosz"}


def _run_node(payload: dict[str, Any]) -> subprocess.CompletedProcess[str]:
    node_bin = shutil.which("node")
    assert node_bin is not None, "node binary is required for B3 cross-runtime parity"
    return subprocess.run(
        [node_bin, "-e", _NODE_EVAL_SCRIPT],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )


def test_b2_missing_required_bool_vs_number_and_null_vs_missing() -> None:
    py_schema = _PRODUCT_CATALOG_PY["tools"][0]["inputSchema"]
    node_schema = _PRODUCT_CATALOG_NODE["tools"][0]["inputSchema"]

    # Missing required field rejected
    missing_sku = copy.deepcopy(_SYNTHETIC_REQUEST)
    del missing_sku["items"][0]["sku"]
    with pytest.raises(Incompatible) as exc:
        fit(_PRODUCT_CATALOG_PY, _PRODUCT_CATALOG_NODE, "quoteProducts", missing_sku)
    assert exc.value.code == "request_source"

    # Boolean rejected where integer is required
    bool_qty = copy.deepcopy(_SYNTHETIC_REQUEST)
    bool_qty["items"][0]["quantity"] = True
    with pytest.raises(Incompatible) as exc:
        fit(_PRODUCT_CATALOG_PY, _PRODUCT_CATALOG_NODE, "quoteProducts", bool_qty)
    assert exc.value.code == "request_source"

    # Integer rejected where boolean is required
    int_flag = copy.deepcopy(_SYNTHETIC_REQUEST)
    int_flag["include_zero"] = 1
    with pytest.raises(Incompatible) as exc:
        fit(_PRODUCT_CATALOG_PY, _PRODUCT_CATALOG_NODE, "quoteProducts", int_flag)
    assert exc.value.code == "request_source"

    # Nullable field preserves explicit null vs omitted key through round-trip
    rt = verify_round_trip(_SYNTHETIC_REQUEST, py_schema, node_schema)
    assert rt["lossless"] is True
    assert rt["restored"]["items"][0]["note"] == "matte"
    assert "note" in rt["restored"]["items"][1] and rt["restored"]["items"][1]["note"] is None
    assert "note" not in rt["restored"]["items"][2]
    assert strict_json_equal(rt["restored"], _SYNTHETIC_REQUEST)

    # Non-nullable field rejects explicit null
    null_qty = copy.deepcopy(_SYNTHETIC_REQUEST)
    null_qty["items"][0]["quantity"] = None
    with pytest.raises(Incompatible) as exc:
        fit(_PRODUCT_CATALOG_PY, _PRODUCT_CATALOG_NODE, "quoteProducts", null_qty)
    assert exc.value.code == "request_source"

    # Non-nullable schema rejects null on note
    strict_note_schema = copy.deepcopy(py_schema)
    strict_note_schema["properties"]["items"]["items"]["properties"]["note"]["type"] = "string"
    strict_py = copy.deepcopy(_PRODUCT_CATALOG_PY)
    strict_py["tools"][0]["inputSchema"] = strict_note_schema
    with pytest.raises(Incompatible) as exc:
        fit(strict_py, _PRODUCT_CATALOG_NODE, "quoteProducts", _SYNTHETIC_REQUEST)
    assert exc.value.code == "request_source"


def test_b2_strict_json_equal_and_round_trip_rejects_loss_unit_and_version_conflict() -> None:
    assert strict_json_equal(10, 10.0) is True
    assert strict_json_equal(True, 1) is False
    assert strict_json_equal(False, 0) is False
    assert strict_json_equal({}, {"note": None}) is False
    with pytest.raises(Incompatible) as exc:
        strict_json_equal(float("nan"), float("nan"))
    assert exc.value.code == "invalid_json"

    # Narrowing float -> integer rejected (lossy conversion)
    src_num = {
        "type": "object",
        "additionalProperties": False,
        "required": ["amount"],
        "properties": {"amount": {"type": "number", "x-apifit-unit": "PLN_grosz"}},
    }
    dst_int = {
        "type": "object",
        "additionalProperties": False,
        "required": ["amount"],
        "properties": {"amount": {"type": "integer", "x-apifit-unit": "PLN_grosz"}},
    }
    with pytest.raises(Incompatible) as exc:
        verify_round_trip({"amount": 12.5}, src_num, dst_int)
    assert exc.value.code == "request_target"

    # Unit mismatch rejected
    py_schema = _PRODUCT_CATALOG_PY["tools"][0]["inputSchema"]
    eur_node = copy.deepcopy(_PRODUCT_CATALOG_NODE["tools"][0]["inputSchema"])
    eur_node["properties"]["minPriceGrosze"]["x-apifit-unit"] = "EUR_cent"
    with pytest.raises(Incompatible) as exc:
        verify_round_trip(_SYNTHETIC_REQUEST, py_schema, eur_node)
    assert exc.value.code == "incompatible_semantics"

    # Version / message conflict rejected
    v2_node = copy.deepcopy(_PRODUCT_CATALOG_NODE["tools"][0]["inputSchema"])
    v2_node["x-apifit-message"] = "product-quote/v2"
    with pytest.raises(Incompatible) as exc:
        verify_round_trip(_SYNTHETIC_REQUEST, py_schema, v2_node)
    assert exc.value.code == "incompatible_semantics"


def test_b3_python_node_synthetic_product_parity_and_fail_closed() -> None:
    if shutil.which("node") is None:
        pytest.skip("node binary unavailable")

    py_schema = _PRODUCT_CATALOG_PY["tools"][0]["inputSchema"]
    node_schema = _PRODUCT_CATALOG_NODE["tools"][0]["inputSchema"]

    rt = verify_round_trip(_SYNTHETIC_REQUEST, py_schema, node_schema)
    assert rt["lossless"] is True

    adapted = fit(_PRODUCT_CATALOG_PY, _PRODUCT_CATALOG_NODE, "quoteProducts", _SYNTHETIC_REQUEST)
    assert adapted["executed"] is False
    node_args = adapted["request"]["params"]["arguments"]

    proc = _run_node(node_args)
    assert proc.returncode == 0, proc.stderr
    node_reply = json.loads(proc.stdout)

    full = fit(
        _PRODUCT_CATALOG_PY,
        _PRODUCT_CATALOG_NODE,
        "quoteProducts",
        _SYNTHETIC_REQUEST,
        reply=node_reply,
    )
    assert full["executed"] is False
    assert full["responseStatus"] == "validated"

    expected_py = _eval_python(_SYNTHETIC_REQUEST)
    assert _canonical_json(full["response"]) == _canonical_json(expected_py)
    assert full["response"]["matched_skus"] == ["FAB-A1"]
    assert full["response"]["total_grosze"] == 2500
    assert full["response"]["unit"] == "PLN_grosz"

    # Invalid payloads rejected by BOTH Python ApiFit and Node evaluator
    invalid_cases = [
        ("bool_quantity", {"items": [{"sku": "X", "quantity": True, "unit_price_grosze": 10}], "min_price_grosze": 0}),
        ("float_price", {"items": [{"sku": "X", "quantity": 1, "unit_price_grosze": 10.5}], "min_price_grosze": 0}),
        ("null_quantity", {"items": [{"sku": "X", "quantity": None, "unit_price_grosze": 10}], "min_price_grosze": 0}),
        ("missing_sku", {"items": [{"quantity": 1, "unit_price_grosze": 10}], "min_price_grosze": 0}),
    ]
    for label, bad_py in invalid_cases:
        with pytest.raises(Incompatible, match="request_source"):
            fit(_PRODUCT_CATALOG_PY, _PRODUCT_CATALOG_NODE, "quoteProducts", bad_py)
        bad_node = {
            "items": [
                {
                    k.replace("unit_price_grosze", "unitPriceGrosze"): v
                    for k, v in item.items()
                }
                for item in bad_py["items"]
            ],
            "minPriceGrosze": bad_py["min_price_grosze"],
        }
        res = _run_node(bad_node)
        assert res.returncode != 0, f"Node unexpectedly accepted {label}"
