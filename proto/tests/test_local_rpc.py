"""Contract tests for unified correlated local RPC across allowlisted transports (API-010)."""

from __future__ import annotations

import pytest
from apifit.local_rpc import (
    ALLOWED_TRANSPORTS,
    REQUEST_SCHEMA,
    RESPONSE_SCHEMA,
    BleGattRpcAdapter,
    LocalRpcSession,
    RestRpcAdapter,
    WebSerialRpcAdapter,
    get_transport_adapter,
    make_request,
    make_response,
    payload_digest,
    validate_request,
    validate_response,
)
from apifit.mapping import Incompatible


class _FakeClock:
    def __init__(self, start: float = 100.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def _sample_req(
    req_id: str = "req-1",
    *,
    op: str = "key.press",
    target: str = "hid/main",
    revision: str | int = 7,
    args: dict | None = None,
    grant: dict | None = None,
) -> dict:
    return make_request(
        id=req_id,
        op=op,
        target=target,
        revision=revision,
        args=args if args is not None else {"code": "ENTER"},
        grant=grant
        if grant is not None
        else {"actor": "user:tom", "scope": "scope://local/hid/main", "tokenRef": "lk_ref_1"},
    )


def _sample_resp(
    req_id: str = "req-1",
    *,
    status: str = "ok",
    target: str = "hid/main",
    digest: str = "sha256:abc123",
    readback: dict | None = None,
) -> dict:
    return make_response(
        id=req_id,
        status=status,
        receipt={"target": target, "digest": digest},
        readback=readback if readback is not None else {"applied": True},
    )


def test_schema_and_version_fail_closed() -> None:
    req = _sample_req()
    assert req["schema"] == REQUEST_SCHEMA
    assert _sample_resp()["schema"] == RESPONSE_SCHEMA

    with pytest.raises(Incompatible) as exc:
        validate_request({**req, "extra": 1})
    assert exc.value.code == "invalid_request_schema"

    with pytest.raises(Incompatible) as exc:
        validate_request({k: v for k, v in req.items() if k != "grant"})
    assert exc.value.code == "invalid_request_schema"

    with pytest.raises(Incompatible) as exc:
        validate_request({**req, "schema": "apifit/local-rpc-request/v99"})
    assert exc.value.code == "invalid_schema_version"

    with pytest.raises(Incompatible) as exc:
        validate_request({**req, "revision": True})
    assert exc.value.code == "invalid_revision"

    with pytest.raises(Incompatible) as exc:
        validate_request({**req, "args": {"bad": float("nan")}})
    assert exc.value.code == "invalid_json_value"

    with pytest.raises(Incompatible) as exc:
        validate_response(
            {"schema": RESPONSE_SCHEMA, "id": "req-1", "status": "ok", "receipt": {}, "readback": None}
        )
    assert exc.value.code == "invalid_receipt"


def test_permissions_allowlists_and_secret_boundaries() -> None:
    req = _sample_req()
    with pytest.raises(Incompatible) as exc:
        validate_request(req, allowed_ops={"status.read"})
    assert exc.value.code == "disallowed_operation"

    with pytest.raises(Incompatible) as exc:
        validate_request(req, allowed_targets={"hid/other"})
    assert exc.value.code == "wrong_receiver"

    with pytest.raises(Incompatible) as exc:
        validate_request(req, grant_verifier=lambda _r: False)
    assert exc.value.code == "permission_denied"

    with pytest.raises(Incompatible) as exc:
        validate_request(req, grant_verifier=lambda _r: "yes")  # type: ignore[arg-type,return-value]
    assert exc.value.code == "permission_denied"

    synthetic_pem_header = f"{'-' * 5}BEGIN {'PRIVATE'} {'KEY'}{'-' * 5}"
    for secret in ("pa_at_secret123", "sk-live-abc", synthetic_pem_header):
        with pytest.raises(Incompatible) as exc:
            _sample_req(
                grant={"actor": "user:tom", "scope": "scope://local/hid/main", "tokenRef": secret}
            )
        assert exc.value.code == "secret_in_grant"


def test_explicit_transport_allowlist() -> None:
    assert ALLOWED_TRANSPORTS == ("rest", "web_serial", "ble_gatt")
    assert isinstance(get_transport_adapter("rest"), RestRpcAdapter)
    assert isinstance(get_transport_adapter("web_serial"), WebSerialRpcAdapter)
    assert isinstance(get_transport_adapter("ble_gatt"), BleGattRpcAdapter)

    with pytest.raises(Incompatible) as exc:
        get_transport_adapter("usb_raw")
    assert exc.value.code == "disallowed_transport"

    with pytest.raises(Incompatible) as exc:
        get_transport_adapter("ble_gatt", allowed_transports=("rest",))
    assert exc.value.code == "disallowed_transport"


def test_length_bounds_across_all_transports() -> None:
    oversized = _sample_req(args={"blob": "x" * 300})
    with pytest.raises(Incompatible) as exc:
        validate_request(oversized, max_frame_bytes=200)
    assert exc.value.code == "frame_too_large"

    rest = RestRpcAdapter(max_frame_bytes=200)
    with pytest.raises(Incompatible) as exc:
        rest.decode_response({"headers": {}, "body": b"{" + b"a" * 201})
    assert exc.value.code == "frame_too_large"

    serial = WebSerialRpcAdapter(max_frame_bytes=120)
    with pytest.raises(Incompatible) as exc:
        serial.feed(b"a" * 121)
    assert exc.value.code == "frame_too_large"
    # Flushing the oversized line recovers framing for the next valid message.
    assert serial.feed(b"rest-of-bad-line\n") == []
    valid_resp = _sample_resp("req-recover", readback={})
    serial_ok = WebSerialRpcAdapter(max_frame_bytes=256)
    wire = serial_ok.encode_response(valid_resp)
    with pytest.raises(Incompatible):
        serial_ok.feed(b"x" * 260)
    assert serial_ok.feed(b"tail\n") == []
    assert serial_ok.feed(wire) == [valid_resp]

    gatt = BleGattRpcAdapter(max_frame_bytes=128, mtu=20)
    # START packet declaring total_len=500 (> 128) is rejected before buffering payload.
    bad_start = bytes([0xA1, 0x01, 0x00, 0x00, 0x01, 0xF4, 0x7B])
    with pytest.raises(Incompatible) as exc:
        gatt.feed(bad_start)
    assert exc.value.code == "frame_too_large"


def test_web_serial_split_frames_concatenation_and_uncorrelated_line() -> None:
    adapter = WebSerialRpcAdapter()
    r1 = _sample_resp("req-1")
    r2 = _sample_resp("req-2", readback={"seq": 2})
    wire = adapter.encode_response(r1) + adapter.encode_response(r2)

    chunks = [wire[:17], wire[17:53], wire[53:160], wire[160:]]
    decoded: list[dict] = []
    for chunk in chunks:
        decoded.extend(adapter.feed(chunk))
    assert decoded == [r1, r2]

    with pytest.raises(Incompatible) as exc:
        adapter.feed(b'{"raw":"no-correlation"}\n')
    assert exc.value.code == "uncorrelated_line"
    # Stream stays usable after rejecting an uncorrelated line.
    assert adapter.feed(adapter.encode_response(r1)) == [r1]


def test_ble_gatt_mtu_reassembly_and_corruption_rejection() -> None:
    adapter = BleGattRpcAdapter(mtu=20)
    resp = _sample_resp("req-ble", readback={"state": "ready", "counter": 42})
    packets = adapter.encode_response(resp)
    assert len(packets) > 3
    assert all(len(pkt) <= 20 for pkt in packets)

    decoded: list[dict] = []
    for pkt in packets[:-1]:
        assert adapter.feed(pkt) == []
    decoded.extend(adapter.feed(packets[-1]))
    assert decoded == [resp]

    # Bad magic fails closed.
    with pytest.raises(Incompatible) as exc:
        adapter.feed(b"\xFF" + packets[0][1:])
    assert exc.value.code == "invalid_gatt_frame"

    # Out-of-order seq fails closed.
    assert adapter.feed(packets[0]) == []
    with pytest.raises(Incompatible) as exc:
        adapter.feed(packets[2])
    assert exc.value.code == "invalid_gatt_frame"


def test_delayed_out_of_order_and_duplicate_replies() -> None:
    session = LocalRpcSession("web_serial")
    req1 = _sample_req("req-1", target="hid/a")
    req2 = _sample_req("req-2", target="hid/b")
    assert session.prepare_call(req1)["action"] == "send"
    assert session.prepare_call(req2)["action"] == "send"

    # Reply for req-2 arrives before req-1.
    r2 = _sample_resp("req-2", target="hid/b", digest="sha256:2")
    r1 = _sample_resp("req-1", target="hid/a", digest="sha256:1")
    out2 = session.receive_response(r2)
    out1 = session.receive_response(r1)
    assert out2["status"] == "matched" and out2["id"] == "req-2"
    assert out1["status"] == "matched" and out1["id"] == "req-1"

    # Identical duplicate reply is ignored safely.
    dup = session.receive_response(r1)
    assert dup["status"] == "duplicate_ignored"
    assert dup["response"] == r1

    # Conflicting duplicate reply fails closed.
    r1_conflict = _sample_resp("req-1", target="hid/a", digest="sha256:TAMPERED")
    with pytest.raises(Incompatible) as exc:
        session.receive_response(r1_conflict)
    assert exc.value.code == "duplicate_reply_conflict"


def test_idempotency_replay_and_conflict() -> None:
    session = LocalRpcSession("rest")
    req = _sample_req("req-idem", args={"slot": 3})
    resp = _sample_resp("req-idem", readback={"slot": 3})

    first = session.prepare_call(req)
    assert first["action"] == "send"
    # Second prepare while still in-flight must not duplicate wire emission.
    again = session.prepare_call(req)
    assert again["action"] == "in_flight"
    assert again["wire"] is None

    env = session.adapter.encode_response(resp)  # type: ignore[union-attr]
    assert session.receive_wire(env)[0]["status"] == "matched"

    replayed = session.prepare_call(req)
    assert replayed["action"] == "replayed"
    assert replayed["wire"] is None
    assert replayed["response"] == resp

    modified = _sample_req("req-idem", args={"slot": 4})
    assert payload_digest(modified) != payload_digest(req)
    with pytest.raises(Incompatible) as exc:
        session.prepare_call(modified)
    assert exc.value.code == "idempotency_conflict"


def test_wrong_receiver_and_rest_correlation_header_mismatch() -> None:
    session = LocalRpcSession("rest")
    req = _sample_req("req-target", target="hid/left")
    assert session.prepare_call(req)["action"] == "send"

    wrong_resp = _sample_resp("req-target", target="hid/right")
    with pytest.raises(Incompatible) as exc:
        session.receive_response(wrong_resp)
    assert exc.value.code == "wrong_receiver"

    good_resp = _sample_resp("req-target", target="hid/left")
    env = session.adapter.encode_response(good_resp)  # type: ignore[union-attr]
    env["headers"]["X-Correlation-Id"] = "req-other"
    with pytest.raises(Incompatible) as exc:
        session.receive_wire(env)
    assert exc.value.code == "correlation_mismatch"


def test_timeout_and_cancellation() -> None:
    clock = _FakeClock()
    session = LocalRpcSession("rest", default_timeout_ms=2000, clock=clock)
    req_t = _sample_req("req-timeout")
    req_c = _sample_req("req-cancel")
    assert session.prepare_call(req_t, timeout_ms=500)["action"] == "send"
    assert session.prepare_call(req_c, timeout_ms=5000)["action"] == "send"

    assert session.cancel("req-cancel")["status"] == "cancelled"
    with pytest.raises(Incompatible) as exc:
        session.receive_response(_sample_resp("req-cancel"))
    assert exc.value.code == "request_cancelled"

    clock.advance(0.6)
    assert session.expire_timeouts() == ["req-timeout"]
    with pytest.raises(Incompatible) as exc:
        session.receive_response(_sample_resp("req-timeout"))
    assert exc.value.code == "request_expired"


def test_reconnect_drops_partial_frames_and_preserves_idempotency() -> None:
    for transport in ("web_serial", "ble_gatt"):
        session = LocalRpcSession(transport, gatt_mtu=20)
        done_req = _sample_req("req-done")
        done_resp = _sample_resp("req-done")
        assert session.prepare_call(done_req)["action"] == "send"
        assert session.receive_response(done_resp)["status"] == "matched"

        inflight_req = _sample_req("req-inflight")
        assert session.prepare_call(inflight_req)["action"] == "send"

        # Simulate half-received wire bytes before link drop.
        if transport == "web_serial":
            assert session.receive_wire(b'{"partial":') == []
        else:
            pkts = session.adapter.encode_response(_sample_resp("req-inflight"))  # type: ignore[union-attr]
            assert session.receive_wire(pkts[0]) == []

        retryable = session.reconnect()
        assert retryable == ["req-inflight"]

        # Completed call stays cached and never re-sends.
        assert session.prepare_call(done_req)["action"] == "replayed"

        # In-flight call retries with exact same ID and completes after reconnect.
        retry = session.prepare_call(inflight_req)
        assert retry["action"] == "retry"
        assert retry["id"] == "req-inflight"
        assert retry["wire"] is not None

        final_resp = _sample_resp("req-inflight")
        if transport == "web_serial":
            wire = session.adapter.encode_response(final_resp)  # type: ignore[union-attr]
            outcomes = session.receive_wire(wire)
        else:
            pkts = session.adapter.encode_response(final_resp)  # type: ignore[union-attr]
            outcomes = []
            for pkt in pkts:
                outcomes.extend(session.receive_wire(pkt))
        assert outcomes == [{"status": "matched", "id": "req-inflight", "response": final_resp}]
