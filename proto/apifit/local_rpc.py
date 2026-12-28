"""Versioned local RPC contract with correlation across allowlisted transports (API-010).

All adapters (`rest`, `web_serial`, `ble_gatt`) are pure framing/encoding codecs with zero
network, serial, or Bluetooth I/O. Every boundary fails closed via `apifit.mapping.Incompatible`.
"""

from __future__ import annotations

import hashlib
import json
import re
import struct
import time
from collections import OrderedDict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from .mapping import Incompatible, require

REQUEST_SCHEMA = "apifit/local-rpc-request/v1"
RESPONSE_SCHEMA = "apifit/local-rpc-response/v1"
ALLOWED_TRANSPORTS = ("rest", "web_serial", "ble_gatt")
ALLOWED_STATUSES = frozenset({"ok", "error", "denied", "cancelled", "timeout"})

DEFAULT_MAX_FRAME_BYTES = 4096
MIN_FRAME_BYTES = 64
MAX_FRAME_BYTES_LIMIT = 65536

DEFAULT_GATT_MTU = 20
MIN_GATT_MTU = 8
MAX_GATT_MTU = 512

DEFAULT_TIMEOUT_MS = 5000
MIN_TIMEOUT_MS = 1
MAX_TIMEOUT_MS = 300_000

_REQUEST_KEYS = frozenset({"schema", "id", "op", "target", "revision", "args", "grant"})
_RESPONSE_KEYS = frozenset({"schema", "id", "status", "receipt", "readback"})
_GRANT_REQUIRED_KEYS = ("actor", "scope", "tokenRef")

_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_OP_RE = re.compile(r"^[a-z0-9][a-z0-9._:-]{0,127}$")
_TARGET_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,255}$")
_PEM_HEADER = "-" * 5 + "BEGIN "
_SECRET_RE = re.compile(
    rf"(?:pa_at_|pa_sess_|lk_svc_|lk_sess_|lk_exec_|tmrcpt1\.|sk-|{re.escape(_PEM_HEADER)})"
)

_GATT_MAGIC = 0xA1
_GATT_FLAG_START = 0x01
_GATT_FLAG_END = 0x02
_GATT_BASE_HEADER = struct.Struct(">BBH")  # magic, flags, seq
_GATT_START_LEN = struct.Struct(">H")  # total_len on START packet


def _check_frame_limit(max_frame_bytes: int) -> int:
    require(
        type(max_frame_bytes) is int and MIN_FRAME_BYTES <= max_frame_bytes <= MAX_FRAME_BYTES_LIMIT,
        "invalid_frame_limit",
        "max_frame_bytes",
    )
    return max_frame_bytes


def _check_gatt_mtu(mtu: int) -> int:
    require(type(mtu) is int and MIN_GATT_MTU <= mtu <= MAX_GATT_MTU, "invalid_mtu", "mtu")
    return mtu


def _check_timeout_ms(timeout_ms: int) -> int:
    require(
        type(timeout_ms) is int and MIN_TIMEOUT_MS <= timeout_ms <= MAX_TIMEOUT_MS,
        "invalid_timeout",
        "timeout_ms",
    )
    return timeout_ms


def _check_no_secrets(value: Any, where: str) -> None:
    if isinstance(value, str):
        require(not _SECRET_RE.search(value), "secret_in_grant", where)
    elif isinstance(value, dict):
        for key, child in value.items():
            _check_no_secrets(key, where)
            _check_no_secrets(child, f"{where}/{key}")
    elif isinstance(value, list):
        for idx, item in enumerate(value):
            _check_no_secrets(item, f"{where}/{idx}")


def canonical_json_bytes(payload: dict[str, Any]) -> bytes:
    """Encode a dict as canonical UTF-8 JSON, rejecting NaN/Infinity and non-dict inputs."""
    require(isinstance(payload, dict), "object_required", "payload")
    try:
        return json.dumps(
            payload, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode("utf-8")
    except (TypeError, ValueError):
        raise Incompatible("invalid_json_value", "payload") from None


def payload_digest(payload: dict[str, Any]) -> str:
    """Return a deterministic sha256 digest of a canonical JSON object."""
    return "sha256:" + hashlib.sha256(canonical_json_bytes(payload)).hexdigest()


def _validate_id(value: Any, where: str = "id") -> str:
    require(isinstance(value, str) and bool(_ID_RE.fullmatch(value)), "invalid_id", where)
    return value


def _validate_revision(value: Any) -> str | int:
    if type(value) is int:
        require(value >= 0, "invalid_revision", "revision")
        return value
    require(
        isinstance(value, str)
        and 0 < len(value) <= 128
        and all(ord(ch) >= 32 and ord(ch) != 127 for ch in value),
        "invalid_revision",
        "revision",
    )
    return value


def _validate_grant(grant: Any) -> dict[str, Any]:
    require(isinstance(grant, dict) and bool(grant), "invalid_grant", "grant")
    for field in _GRANT_REQUIRED_KEYS:
        val = grant.get(field)
        require(isinstance(val, str) and bool(val.strip()), "invalid_grant", f"grant/{field}")
    _check_no_secrets(grant, "grant")
    canonical_json_bytes(grant)
    return dict(grant)


def make_request(
    *,
    id: str,
    op: str,
    target: str,
    revision: str | int,
    args: dict[str, Any],
    grant: dict[str, Any],
) -> dict[str, Any]:
    """Construct and validate a versioned local RPC request."""
    req = {
        "schema": REQUEST_SCHEMA,
        "id": id,
        "op": op,
        "target": target,
        "revision": revision,
        "args": args,
        "grant": grant,
    }
    return validate_request(req)


def make_response(
    *,
    id: str,
    status: str,
    receipt: dict[str, Any],
    readback: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Construct and validate a versioned local RPC response."""
    resp = {
        "schema": RESPONSE_SCHEMA,
        "id": id,
        "status": status,
        "receipt": receipt,
        "readback": readback,
    }
    return validate_response(resp)


def validate_request(
    request: Any,
    *,
    allowed_ops: Iterable[str] | None = None,
    allowed_targets: Iterable[str] | None = None,
    grant_verifier: Callable[[dict[str, Any]], bool] | None = None,
    max_frame_bytes: int = DEFAULT_MAX_FRAME_BYTES,
) -> dict[str, Any]:
    """Validate a local RPC request envelope, allowlists, grant policy, and wire size."""
    limit = _check_frame_limit(max_frame_bytes)
    require(isinstance(request, dict), "invalid_request_schema", "request")
    require(request.keys() == _REQUEST_KEYS, "invalid_request_schema", "request")
    require(request["schema"] == REQUEST_SCHEMA, "invalid_schema_version", "schema")
    req_id = _validate_id(request["id"], "id")
    op = request["op"]
    require(isinstance(op, str) and bool(_OP_RE.fullmatch(op)), "invalid_operation", "op")
    target = request["target"]
    require(
        isinstance(target, str) and bool(_TARGET_RE.fullmatch(target)),
        "invalid_target",
        "target",
    )
    revision = _validate_revision(request["revision"])
    args = request["args"]
    require(isinstance(args, dict), "invalid_args", "args")
    canonical_json_bytes(args)
    grant = _validate_grant(request["grant"])

    normalized = {
        "schema": REQUEST_SCHEMA,
        "id": req_id,
        "op": op,
        "target": target,
        "revision": revision,
        "args": dict(args),
        "grant": grant,
    }
    if allowed_ops is not None:
        require(op in set(allowed_ops), "disallowed_operation", "op")
    if allowed_targets is not None:
        require(target in set(allowed_targets), "wrong_receiver", "target")
    if grant_verifier is not None:
        require(grant_verifier(normalized) is True, "permission_denied", "grant")
    require(len(canonical_json_bytes(normalized)) <= limit, "frame_too_large", "request")
    return normalized


def validate_response(
    response: Any,
    *,
    expected_id: str | None = None,
    expected_target: str | None = None,
    max_frame_bytes: int = DEFAULT_MAX_FRAME_BYTES,
) -> dict[str, Any]:
    """Validate a local RPC response envelope, correlation ID, receiver target, and size."""
    limit = _check_frame_limit(max_frame_bytes)
    require(isinstance(response, dict), "invalid_response_schema", "response")
    require(response.keys() == _RESPONSE_KEYS, "invalid_response_schema", "response")
    require(response["schema"] == RESPONSE_SCHEMA, "invalid_schema_version", "schema")
    resp_id = _validate_id(response["id"], "id")
    status = response["status"]
    require(isinstance(status, str) and status in ALLOWED_STATUSES, "invalid_status", "status")
    receipt = response["receipt"]
    require(isinstance(receipt, dict), "invalid_receipt", "receipt")
    canonical_json_bytes(receipt)
    if status == "ok":
        for field in ("target", "digest"):
            val = receipt.get(field)
            require(
                isinstance(val, str) and bool(val.strip()),
                "invalid_receipt",
                f"receipt/{field}",
            )
    readback = response["readback"]
    if readback is not None:
        require(isinstance(readback, dict), "invalid_readback", "readback")
        canonical_json_bytes(readback)
    if expected_id is not None:
        require(resp_id == expected_id, "correlation_mismatch", "id")
    if expected_target is not None:
        require(receipt.get("target") == expected_target, "wrong_receiver", "receipt/target")

    normalized = {
        "schema": RESPONSE_SCHEMA,
        "id": resp_id,
        "status": status,
        "receipt": dict(receipt),
        "readback": dict(readback) if readback is not None else None,
    }
    require(len(canonical_json_bytes(normalized)) <= limit, "frame_too_large", "response")
    return normalized


def _decode_json_object(raw: bytes, where: str) -> dict[str, Any]:
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Incompatible("invalid_utf8", where) from None
    try:
        decoded = json.loads(
            text, parse_constant=lambda _c: (_ for _ in ()).throw(ValueError("bad_const"))
        )
    except ValueError:
        raise Incompatible("invalid_json", where) from None
    require(isinstance(decoded, dict), "object_required", where)
    return decoded


def _header_value(headers: dict[str, Any], name: str) -> str | None:
    needle = name.casefold()
    for key, val in headers.items():
        if isinstance(key, str) and key.casefold() == needle:
            return str(val)
    return None


class RestRpcAdapter:
    """In-memory REST envelope codec enforcing correlation headers and byte limits."""

    name = "rest"

    def __init__(self, *, max_frame_bytes: int = DEFAULT_MAX_FRAME_BYTES) -> None:
        self.max_frame_bytes = _check_frame_limit(max_frame_bytes)

    def encode_request(self, request: dict[str, Any]) -> dict[str, Any]:
        req = validate_request(request, max_frame_bytes=self.max_frame_bytes)
        body = canonical_json_bytes(req)
        return {
            "transport": self.name,
            "method": "POST",
            "path": f"/rpc/v1/{req['target']}/{req['op']}",
            "headers": {
                "Content-Type": "application/json",
                "X-Correlation-Id": req["id"],
                "X-Target-Revision": str(req["revision"]),
            },
            "body": body,
        }

    def decode_request(self, envelope: dict[str, Any]) -> dict[str, Any]:
        require(isinstance(envelope, dict), "invalid_envelope", "rest")
        body = envelope.get("body")
        require(isinstance(body, (bytes, bytearray)), "invalid_body", "rest/body")
        raw = bytes(body)
        require(len(raw) <= self.max_frame_bytes, "frame_too_large", "rest/body")
        headers = envelope.get("headers")
        require(isinstance(headers, dict), "invalid_headers", "rest/headers")
        decoded = _decode_json_object(raw, "rest/body")
        req = validate_request(decoded, max_frame_bytes=self.max_frame_bytes)
        header_id = _header_value(headers, "X-Correlation-Id")
        if header_id is not None:
            require(header_id == req["id"], "correlation_mismatch", "headers/X-Correlation-Id")
        return req

    def encode_response(
        self, response: dict[str, Any], *, http_status: int = 200
    ) -> dict[str, Any]:
        resp = validate_response(response, max_frame_bytes=self.max_frame_bytes)
        body = canonical_json_bytes(resp)
        return {
            "transport": self.name,
            "statusCode": http_status,
            "headers": {
                "Content-Type": "application/json",
                "X-Correlation-Id": resp["id"],
            },
            "body": body,
        }

    def decode_response(
        self,
        envelope: dict[str, Any],
        *,
        expected_id: str | None = None,
        expected_target: str | None = None,
    ) -> dict[str, Any]:
        require(isinstance(envelope, dict), "invalid_envelope", "rest")
        body = envelope.get("body")
        require(isinstance(body, (bytes, bytearray)), "invalid_body", "rest/body")
        raw = bytes(body)
        require(len(raw) <= self.max_frame_bytes, "frame_too_large", "rest/body")
        headers = envelope.get("headers")
        require(isinstance(headers, dict), "invalid_headers", "rest/headers")
        decoded = _decode_json_object(raw, "rest/body")
        header_id = _header_value(headers, "X-Correlation-Id")
        resp = validate_response(
            decoded,
            expected_id=expected_id,
            expected_target=expected_target,
            max_frame_bytes=self.max_frame_bytes,
        )
        if header_id is not None:
            require(header_id == resp["id"], "correlation_mismatch", "headers/X-Correlation-Id")
        return resp

    def reset(self) -> None:
        return None


class WebSerialRpcAdapter:
    """Newline-delimited JSON framing codec for Web Serial with split-chunk recovery."""

    name = "web_serial"

    def __init__(self, *, max_frame_bytes: int = DEFAULT_MAX_FRAME_BYTES) -> None:
        self.max_frame_bytes = _check_frame_limit(max_frame_bytes)
        self._buffer = bytearray()
        self._discarding = False

    def encode_request(self, request: dict[str, Any]) -> bytes:
        req = validate_request(request, max_frame_bytes=self.max_frame_bytes)
        return canonical_json_bytes(req) + b"\n"

    def encode_response(self, response: dict[str, Any]) -> bytes:
        resp = validate_response(response, max_frame_bytes=self.max_frame_bytes)
        return canonical_json_bytes(resp) + b"\n"

    def _decode_line(self, line: bytes) -> dict[str, Any]:
        decoded = _decode_json_object(line, "web_serial")
        schema = decoded.get("schema")
        if schema == REQUEST_SCHEMA:
            return validate_request(decoded, max_frame_bytes=self.max_frame_bytes)
        if schema == RESPONSE_SCHEMA:
            return validate_response(decoded, max_frame_bytes=self.max_frame_bytes)
        raise Incompatible("uncorrelated_line", "web_serial")

    def feed(self, chunk: bytes) -> list[dict[str, Any]]:
        """Feed arbitrary serial bytes and return all complete validated frames decoded."""
        require(isinstance(chunk, (bytes, bytearray)), "invalid_chunk", "web_serial")
        frames: list[dict[str, Any]] = []
        data = bytes(chunk)
        offset = 0
        while offset < len(data):
            nl = data.find(b"\n", offset)
            if self._discarding:
                if nl == -1:
                    return frames
                self._discarding = False
                offset = nl + 1
                continue
            if nl == -1:
                tail = data[offset:]
                if len(self._buffer) + len(tail) > self.max_frame_bytes:
                    self._buffer.clear()
                    self._discarding = True
                    raise Incompatible("frame_too_large", "web_serial")
                self._buffer.extend(tail)
                break
            part = data[offset:nl]
            offset = nl + 1
            if len(self._buffer) + len(part) > self.max_frame_bytes:
                self._buffer.clear()
                raise Incompatible("frame_too_large", "web_serial")
            line = bytes(self._buffer) + part
            self._buffer.clear()
            if not line:
                continue
            frames.append(self._decode_line(line))
        return frames

    def reset(self) -> None:
        self._buffer.clear()
        self._discarding = False


class BleGattRpcAdapter:
    """Chunked BLE GATT packet codec enforcing MTU, sequence order, and length bounds."""

    name = "ble_gatt"

    def __init__(
        self,
        *,
        max_frame_bytes: int = DEFAULT_MAX_FRAME_BYTES,
        mtu: int = DEFAULT_GATT_MTU,
    ) -> None:
        self.max_frame_bytes = _check_frame_limit(max_frame_bytes)
        self.mtu = _check_gatt_mtu(mtu)
        self._reassembly = bytearray()
        self._expected_len: int | None = None
        self._next_seq = 0

    def _chunk_payload(self, payload: bytes) -> list[bytes]:
        require(len(payload) <= self.max_frame_bytes, "frame_too_large", "ble_gatt")
        first_cap = self.mtu - _GATT_BASE_HEADER.size - _GATT_START_LEN.size
        cont_cap = self.mtu - _GATT_BASE_HEADER.size
        require(first_cap >= 1 and cont_cap >= 1, "invalid_mtu", "mtu")

        packets: list[bytes] = []
        offset = 0
        seq = 0
        while offset < len(payload):
            is_start = seq == 0
            cap = first_cap if is_start else cont_cap
            piece = payload[offset : offset + cap]
            offset += len(piece)
            flags = _GATT_FLAG_START if is_start else 0
            if offset >= len(payload):
                flags |= _GATT_FLAG_END
            header = _GATT_BASE_HEADER.pack(_GATT_MAGIC, flags, seq)
            if is_start:
                header += _GATT_START_LEN.pack(len(payload))
            packets.append(header + piece)
            seq += 1
        return packets

    def encode_request(self, request: dict[str, Any]) -> list[bytes]:
        req = validate_request(request, max_frame_bytes=self.max_frame_bytes)
        return self._chunk_payload(canonical_json_bytes(req))

    def encode_response(self, response: dict[str, Any]) -> list[bytes]:
        resp = validate_response(response, max_frame_bytes=self.max_frame_bytes)
        return self._chunk_payload(canonical_json_bytes(resp))

    def _decode_frame(self, frame: bytes) -> dict[str, Any]:
        decoded = _decode_json_object(frame, "ble_gatt")
        schema = decoded.get("schema")
        if schema == REQUEST_SCHEMA:
            return validate_request(decoded, max_frame_bytes=self.max_frame_bytes)
        if schema == RESPONSE_SCHEMA:
            return validate_response(decoded, max_frame_bytes=self.max_frame_bytes)
        raise Incompatible("uncorrelated_frame", "ble_gatt")

    def feed(self, packet: bytes) -> list[dict[str, Any]]:
        """Feed one ATT/GATT packet; return completed validated frame when END arrives."""
        require(isinstance(packet, (bytes, bytearray)), "invalid_gatt_frame", "ble_gatt")
        raw = bytes(packet)
        if len(raw) < _GATT_BASE_HEADER.size or len(raw) > self.mtu:
            self.reset()
            raise Incompatible("invalid_gatt_frame", "ble_gatt")
        magic, flags, seq = _GATT_BASE_HEADER.unpack_from(raw, 0)
        if magic != _GATT_MAGIC:
            self.reset()
            raise Incompatible("invalid_gatt_frame", "ble_gatt/magic")

        offset = _GATT_BASE_HEADER.size
        if flags & _GATT_FLAG_START:
            if len(raw) < offset + _GATT_START_LEN.size:
                self.reset()
                raise Incompatible("invalid_gatt_frame", "ble_gatt/start")
            (total_len,) = _GATT_START_LEN.unpack_from(raw, offset)
            offset += _GATT_START_LEN.size
            if seq != 0 or total_len == 0:
                self.reset()
                raise Incompatible("invalid_gatt_frame", "ble_gatt/seq")
            if total_len > self.max_frame_bytes:
                self.reset()
                raise Incompatible("frame_too_large", "ble_gatt")
            self._reassembly.clear()
            self._expected_len = total_len
            self._next_seq = 0
        else:
            if self._expected_len is None or seq != self._next_seq:
                self.reset()
                raise Incompatible("invalid_gatt_frame", "ble_gatt/seq")

        self._reassembly.extend(raw[offset:])
        self._next_seq += 1
        if len(self._reassembly) > self._expected_len:
            self.reset()
            raise Incompatible("invalid_gatt_frame", "ble_gatt/length")

        if not (flags & _GATT_FLAG_END):
            return []

        if len(self._reassembly) != self._expected_len:
            self.reset()
            raise Incompatible("invalid_gatt_frame", "ble_gatt/length")

        frame = bytes(self._reassembly)
        self.reset()
        return [self._decode_frame(frame)]

    def reset(self) -> None:
        self._reassembly.clear()
        self._expected_len = None
        self._next_seq = 0


def get_transport_adapter(
    transport: str,
    *,
    allowed_transports: Iterable[str] = ALLOWED_TRANSPORTS,
    max_frame_bytes: int = DEFAULT_MAX_FRAME_BYTES,
    gatt_mtu: int = DEFAULT_GATT_MTU,
) -> RestRpcAdapter | WebSerialRpcAdapter | BleGattRpcAdapter:
    """Return an allowlisted transport adapter, failing closed on unsupported names."""
    allowed = tuple(allowed_transports)
    require(
        isinstance(transport, str)
        and set(allowed) <= set(ALLOWED_TRANSPORTS)
        and transport in allowed,
        "disallowed_transport",
        "transport",
    )
    if transport == "rest":
        return RestRpcAdapter(max_frame_bytes=max_frame_bytes)
    if transport == "web_serial":
        return WebSerialRpcAdapter(max_frame_bytes=max_frame_bytes)
    return BleGattRpcAdapter(max_frame_bytes=max_frame_bytes, mtu=gatt_mtu)


@dataclass
class _PendingCall:
    request_digest: str
    target: str
    deadline: float
    state: str = "in_flight"


@dataclass(frozen=True)
class _CompletedCall:
    request_digest: str
    response_digest: str
    response: dict[str, Any]


def _remember_bounded(cache: OrderedDict[str, Any], key: str, value: Any, limit: int) -> None:
    if key in cache:
        cache.move_to_end(key)
    cache[key] = value
    while len(cache) > limit:
        cache.popitem(last=False)


class LocalRpcSession:
    """Stateful correlated local RPC session with idempotency, timeouts, cancel, and reconnect."""

    def __init__(
        self,
        transport: str,
        *,
        allowed_transports: Iterable[str] = ALLOWED_TRANSPORTS,
        allowed_ops: Iterable[str] | None = None,
        allowed_targets: Iterable[str] | None = None,
        grant_verifier: Callable[[dict[str, Any]], bool] | None = None,
        max_frame_bytes: int = DEFAULT_MAX_FRAME_BYTES,
        gatt_mtu: int = DEFAULT_GATT_MTU,
        default_timeout_ms: int = DEFAULT_TIMEOUT_MS,
        max_completed_cache: int = 256,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.adapter = get_transport_adapter(
            transport,
            allowed_transports=allowed_transports,
            max_frame_bytes=max_frame_bytes,
            gatt_mtu=gatt_mtu,
        )
        self.allowed_ops = frozenset(allowed_ops) if allowed_ops is not None else None
        self.allowed_targets = frozenset(allowed_targets) if allowed_targets is not None else None
        self.grant_verifier = grant_verifier
        self.max_frame_bytes = _check_frame_limit(max_frame_bytes)
        self.default_timeout_ms = _check_timeout_ms(default_timeout_ms)
        require(
            type(max_completed_cache) is int and max_completed_cache >= 1,
            "invalid_cache_limit",
            "max_completed_cache",
        )
        self.max_completed_cache = max_completed_cache
        self._clock = clock
        self._pending: dict[str, _PendingCall] = {}
        self._completed: OrderedDict[str, _CompletedCall] = OrderedDict()
        self._cancelled_ids: OrderedDict[str, bool] = OrderedDict()
        self._timed_out_ids: OrderedDict[str, bool] = OrderedDict()

    def prepare_call(
        self, request: dict[str, Any], *, timeout_ms: int | None = None
    ) -> dict[str, Any]:
        """Validate and prepare a request for wire transmission with idempotency protection."""
        req = validate_request(
            request,
            allowed_ops=self.allowed_ops,
            allowed_targets=self.allowed_targets,
            grant_verifier=self.grant_verifier,
            max_frame_bytes=self.max_frame_bytes,
        )
        ms = self.default_timeout_ms if timeout_ms is None else _check_timeout_ms(timeout_ms)
        req_id = req["id"]
        req_digest = payload_digest(req)

        if req_id in self._completed:
            done = self._completed[req_id]
            require(done.request_digest == req_digest, "idempotency_conflict", "id")
            return {"action": "replayed", "id": req_id, "response": done.response, "wire": None}

        if req_id in self._pending:
            entry = self._pending[req_id]
            require(entry.request_digest == req_digest, "idempotency_conflict", "id")
            if entry.state == "reconnect_retryable":
                entry.state = "in_flight"
                entry.deadline = self._clock() + (ms / 1000.0)
                return {
                    "action": "retry",
                    "id": req_id,
                    "wire": self.adapter.encode_request(req),
                }
            return {"action": "in_flight", "id": req_id, "wire": None}

        self._pending[req_id] = _PendingCall(
            request_digest=req_digest,
            target=req["target"],
            deadline=self._clock() + (ms / 1000.0),
        )
        return {"action": "send", "id": req_id, "wire": self.adapter.encode_request(req)}

    def expire_timeouts(self) -> list[str]:
        """Expire all pending calls whose deadlines have elapsed."""
        now = self._clock()
        expired = sorted(
            req_id
            for req_id, entry in self._pending.items()
            if now >= entry.deadline
        )
        for req_id in expired:
            del self._pending[req_id]
            _remember_bounded(self._timed_out_ids, req_id, True, self.max_completed_cache)
        return expired

    def cancel(self, request_id: str) -> dict[str, Any]:
        """Cancel an in-flight call so any subsequent reply is rejected."""
        _validate_id(request_id, "id")
        require(request_id in self._pending, "unknown_correlation_id", "id")
        del self._pending[request_id]
        _remember_bounded(self._cancelled_ids, request_id, True, self.max_completed_cache)
        return {"id": request_id, "status": "cancelled"}

    def receive_response(self, response: dict[str, Any]) -> dict[str, Any]:
        """Correlate a decoded response against pending/completed/cancelled/timed-out state."""
        self.expire_timeouts()
        resp = validate_response(response, max_frame_bytes=self.max_frame_bytes)
        resp_id = resp["id"]

        require(resp_id not in self._cancelled_ids, "request_cancelled", "id")
        require(resp_id not in self._timed_out_ids, "request_expired", "id")

        if resp_id in self._completed:
            done = self._completed[resp_id]
            require(
                payload_digest(resp) == done.response_digest,
                "duplicate_reply_conflict",
                "id",
            )
            return {"status": "duplicate_ignored", "id": resp_id, "response": done.response}

        require(resp_id in self._pending, "unknown_correlation_id", "id")
        pending = self._pending[resp_id]
        validated = validate_response(
            resp,
            expected_id=resp_id,
            expected_target=pending.target,
            max_frame_bytes=self.max_frame_bytes,
        )
        del self._pending[resp_id]
        _remember_bounded(
            self._completed,
            resp_id,
            _CompletedCall(
                request_digest=pending.request_digest,
                response_digest=payload_digest(validated),
                response=validated,
            ),
            self.max_completed_cache,
        )
        return {"status": "matched", "id": resp_id, "response": validated}

    def receive_wire(self, wire_data: dict[str, Any] | bytes) -> list[dict[str, Any]]:
        """Decode transport wire data and correlate every completed response frame."""
        if isinstance(self.adapter, RestRpcAdapter):
            decoded = self.adapter.decode_response(wire_data)  # type: ignore[arg-type]
            return [self.receive_response(decoded)]
        frames = self.adapter.feed(wire_data)  # type: ignore[arg-type]
        return [self.receive_response(frame) for frame in frames]

    def reconnect(self) -> list[str]:
        """Reset transport framing after disconnect while preserving idempotency history."""
        self.adapter.reset()
        retryable = sorted(self._pending)
        for req_id in retryable:
            self._pending[req_id].state = "reconnect_retryable"
        return retryable
