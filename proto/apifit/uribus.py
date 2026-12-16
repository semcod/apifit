"""Verify an offline URTLog discovery snapshot before using its bindings."""

import hashlib
import json
import re
from datetime import UTC, datetime, timedelta

from .mapping import Incompatible, require, schema

CATALOG_SCHEMA = "urtlog.apifit-catalog/v1"
ENVELOPE_SCHEMA = "uritime.uribus/v1"
DISCOVERY_URI = "proc://uribus/registry/poa"
_DIGEST = re.compile(r"sha256:[a-f0-9]{64}")
_URI = re.compile(
    r"(?:(?:proc|task|subllm)://[A-Za-z0-9._~/-]+|urn:[A-Za-z0-9._~-]+:[A-Za-z0-9._~:/-]+)"
)
_READ_EFFECTS = {"pure", "read", "fs:read", "docker:read", "view:render"}
_FIELDS = {"schema", "revision", "expiresAt", "ttlSeconds", "operations", "executionAllowed", "catalogDigest"}
_OPERATION_FIELDS = {
    "id", "uri", "owner", "version", "effects", "requiredPermissions", "executorState", "inputSchema", "outputSchema",
}


def _expiry(value):
    try:
        expiry = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        raise Incompatible("invalid_catalog_expiry") from None
    require(expiry.tzinfo is not None, "invalid_catalog_expiry")
    return expiry


def _name(value):
    return isinstance(value, str) and 0 < len(value) <= 128 and value.strip() == value


def _names(values):
    return isinstance(values, list) and all(map(_name, values)) and len(set(values)) == len(values)


def _operation(row):
    require(isinstance(row, dict) and set(row) == _OPERATION_FIELDS, "invalid_catalog_operation")
    uri = row["uri"]
    require(
        isinstance(uri, str) and _URI.fullmatch(uri) and ".." not in uri.split("/"),
        "invalid_uri",
    )
    identity = row["id"]
    require(_name(row["owner"]) and _name(row["version"]), "invalid_catalog_operation")
    require(
        isinstance(identity, str) and identity.endswith(":" + uri) and _name(identity.removesuffix(":" + uri)),
        "invalid_catalog_operation",
    )
    effects = row["effects"]
    require(_names(effects) and effects and _READ_EFFECTS.issuperset(effects), "read_only_required")
    require(_names(row["requiredPermissions"]), "invalid_catalog_operation")
    require(row["executorState"] == "available", "unavailable_executor")
    schema(row["inputSchema"])
    require(isinstance(row["outputSchema"], dict), "invalid_catalog_operation")
    # Replies can be declared as JSON scalars even when field adaptation needs an object.
    schema({"type": "object", "properties": {"result": row["outputSchema"]}})


def catalog_snapshot(doc):
    """Return bounded read metadata from an already authenticated publisher."""
    if doc.get("schema") == ENVELOPE_SCHEMA:
        require(
            doc.get("ok") is True and doc.get("status") == "succeeded"
            and doc.get("uri") == DISCOVERY_URI and doc.get("replayed") is False,
            "invalid_catalog_envelope",
        )
        doc = doc.get("result")
    require(
        isinstance(doc, dict) and set(doc) == _FIELDS and doc["schema"] == CATALOG_SCHEMA
        and doc["executionAllowed"] is False,
        "invalid_catalog",
    )
    body = {key: value for key, value in doc.items() if key != "catalogDigest"}
    encoded = json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    require(len(encoded) <= 1024 * 1024, "invalid_catalog")
    require(doc["catalogDigest"] == "sha256:" + hashlib.sha256(encoded).hexdigest(), "catalog_digest_mismatch")
    rows = doc["operations"]
    require(isinstance(rows, list) and len(rows) <= 64, "invalid_catalog")
    revision, expires, ttl = doc["revision"], doc["expiresAt"], doc["ttlSeconds"]
    if not rows and revision is None and expires is None and type(ttl) is int and ttl == 0:
        return doc
    require(isinstance(revision, str) and _DIGEST.fullmatch(revision), "invalid_catalog_revision")
    require(type(ttl) is int and 0 <= ttl <= 300, "invalid_catalog_expiry")
    expiry, now = _expiry(expires), datetime.now(UTC)
    require(expiry > now, "expired_catalog")
    require(expiry <= now + timedelta(seconds=ttl + 1), "invalid_catalog_expiry")
    for row in rows:
        _operation(row)
    return doc
