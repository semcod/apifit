"""Deterministic contract tests for capability adapters and transport discovery (API-011)."""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

PROTO_ROOT = Path(__file__).resolve().parents[1]
if str(PROTO_ROOT) not in sys.path:
    sys.path.insert(0, str(PROTO_ROOT))

from apifit.capability_adapters import (
    DESCRIPTOR_SCHEMA,
    DISCOVERY_SCHEMA,
    HID_SERVICE_UUID,
    CapabilityRouter,
    TransportFailure,
    discover_transport_features,
    equivalent_result,
    normalize_uuid,
    translate_transport_error,
    validate_adapter_descriptor,
)
from apifit.mapping import Incompatible

GRANT = {"actor": "user:demo", "scope": "device:read", "tokenRef": "placeholder:demo"}


def _gatt_descriptor(**overrides):
    desc = {
        "schema": DESCRIPTOR_SCHEMA,
        "adapterId": "ble-battery-1",
        "transport": "ble_gatt",
        "profile": "gatt",
        "target": "device/headset-1",
        "services": [
            {
                "serviceUuid": "0x180F",
                "characteristics": [
                    {
                        "characteristicUuid": "2A19",
                        "properties": ["notify", "read"],
                    }
                ],
            }
        ],
        "operations": {
            "hid.get_battery": {
                "serviceUuid": "180f",
                "characteristicUuid": "0x2a19",
                "property": "read",
            }
        },
    }
    desc.update(overrides)
    return desc


def _hogp_descriptor(**overrides):
    desc = {
        "schema": DESCRIPTOR_SCHEMA,
        "adapterId": "ble-hogp-1",
        "transport": "ble_gatt",
        "profile": "hogp",
        "target": "device/key-1",
        "services": [
            {
                "serviceUuid": "0x1812",
                "characteristics": [
                    {
                        "characteristicUuid": "2A4D",
                        "properties": ["read", "notify"],
                        "reportId": 1,
                        "usagePage": 0x01,
                        "usage": 0x06,
                    }
                ],
            }
        ],
        "operations": {
            "hid.read_report": {
                "serviceUuid": HID_SERVICE_UUID,
                "characteristicUuid": "00002a4d-0000-1000-8000-00805f9b34fb",
                "property": "read",
            }
        },
    }
    desc.update(overrides)
    return desc


def _uac_descriptor(**overrides):
    desc = {
        "schema": DESCRIPTOR_SCHEMA,
        "adapterId": "usb-uac-1",
        "transport": "web_serial",
        "profile": "uac",
        "target": "device/headset-1",
        "usb": {
            "interfaceClass": 0x01,
            "interfaceSubClass": 0x01,
            "interfaceProtocol": 0x00,
            "sampleRatesHz": [48000, 16000],
            "channels": 1,
            "audioControls": ["volume", "mute"],
        },
        "endpoints": [
            {"address": 0x00, "direction": "bidirectional", "capability": "control"},
            {"address": 0x81, "direction": "in", "capability": "isochronous_in"},
        ],
        "operations": {
            "hid.get_battery": {
                "address": 0x00,
                "direction": "bidirectional",
                "capability": "control",
            },
            "audio.capture_frame": {
                "address": 0x81,
                "direction": "in",
                "capability": "isochronous_in",
            },
        },
    }
    desc.update(overrides)
    return desc


def _rest_descriptor(**overrides):
    desc = {
        "schema": DESCRIPTOR_SCHEMA,
        "adapterId": "rest-device-1",
        "transport": "rest",
        "profile": "rest",
        "target": "device/headset-1",
        "routes": [
            {"method": "get", "path": "/v1/battery"},
            {"method": "POST", "path": "/v1/volume"},
        ],
        "operations": {
            "hid.get_battery": {"method": "GET", "path": "/v1/battery"},
            "audio.set_volume": {"method": "POST", "path": "/v1/volume"},
        },
    }
    desc.update(overrides)
    return desc


def _usb_serial_descriptor(**overrides):
    desc = {
        "schema": DESCRIPTOR_SCHEMA,
        "adapterId": "usb-serial-1",
        "transport": "web_serial",
        "profile": "usb_serial",
        "target": "device/dongle-1",
        "usb": {
            "interfaceClass": 0x02,
            "interfaceSubClass": 0x02,
            "interfaceProtocol": 0x01,
        },
        "endpoints": [
            {"address": 0x02, "direction": "out", "capability": "bulk_out"},
            {"address": 0x82, "direction": "in", "capability": "bulk_in"},
        ],
        "operations": {
            "serial.send": {"address": 0x02, "direction": "out", "capability": "bulk_out"},
            "serial.recv": {"address": 0x82, "direction": "in", "capability": "bulk_in"},
        },
    }
    desc.update(overrides)
    return desc


def test_normalize_uuid_canonical_16_and_128():
    assert normalize_uuid("1812") == HID_SERVICE_UUID
    assert normalize_uuid("0x1812") == HID_SERVICE_UUID
    assert normalize_uuid("0X1812") == HID_SERVICE_UUID
    assert normalize_uuid(HID_SERVICE_UUID.upper()) == HID_SERVICE_UUID

    for bad in ("", "181", "18123", "zzzz", 1234, None, "00001812-0000-1000-8000"):
        with pytest.raises(Incompatible) as exc:
            normalize_uuid(bad)
        assert exc.value.code == "invalid_uuid"


def test_validate_descriptors_all_profiles():
    gatt = validate_adapter_descriptor(_gatt_descriptor())
    assert gatt["services"][0]["serviceUuid"] == "0000180f-0000-1000-8000-00805f9b34fb"
    assert gatt["services"][0]["characteristics"][0]["properties"] == ["notify", "read"]
    assert gatt["operations"]["hid.get_battery"]["property"] == "read"

    hogp = validate_adapter_descriptor(_hogp_descriptor())
    char = hogp["services"][0]["characteristics"][0]
    assert char["reportId"] == 1
    assert char["usagePage"] == 1
    assert char["usage"] == 6

    uac = validate_adapter_descriptor(_uac_descriptor())
    assert uac["usb"]["sampleRatesHz"] == [16000, 48000]
    assert uac["usb"]["audioControls"] == ["mute", "volume"]

    usb_ser = validate_adapter_descriptor(_usb_serial_descriptor())
    assert usb_ser["profile"] == "usb_serial"

    rest = validate_adapter_descriptor(_rest_descriptor())
    assert rest["operations"]["hid.get_battery"]["method"] == "GET"


def test_validate_descriptor_rejects_invalid_and_unsupported_capabilities():
    # Unsupported property requested on read+notify characteristic.
    bad_prop = _gatt_descriptor()
    bad_prop["operations"]["hid.get_battery"]["property"] = "write"
    with pytest.raises(Incompatible) as exc:
        validate_adapter_descriptor(bad_prop)
    assert exc.value.code == "unsupported_property"

    # Unknown characteristic referenced by operation.
    unknown_char = _gatt_descriptor()
    unknown_char["operations"]["hid.get_battery"]["characteristicUuid"] = "2A00"
    with pytest.raises(Incompatible) as exc:
        validate_adapter_descriptor(unknown_char)
    assert exc.value.code == "unknown_characteristic"

    # Duplicate characteristic inside same service.
    dup_char = _gatt_descriptor()
    dup_char["services"][0]["characteristics"].append(
        {"characteristicUuid": "0x2a19", "properties": ["read"]}
    )
    with pytest.raises(Incompatible) as exc:
        validate_adapter_descriptor(dup_char)
    assert exc.value.code == "duplicate_characteristic"

    # HOGP without explicit 0x1812 HID service.
    bad_hogp = _hogp_descriptor()
    bad_hogp["services"][0]["serviceUuid"] = "0x180F"
    bad_hogp["operations"]["hid.read_report"]["serviceUuid"] = "0x180F"
    with pytest.raises(Incompatible) as exc:
        validate_adapter_descriptor(bad_hogp)
    assert exc.value.code == "missing_hid_service"

    # UAC with non-audio USB interface class.
    bad_uac = _uac_descriptor()
    bad_uac["usb"]["interfaceClass"] = 0x03
    with pytest.raises(Incompatible) as exc:
        validate_adapter_descriptor(bad_uac)
    assert exc.value.code == "invalid_uac_interface_class"

    # Unknown USB capability.
    bad_ep = _uac_descriptor()
    bad_ep["endpoints"][1]["capability"] = "magic_stream"
    with pytest.raises(Incompatible) as exc:
        validate_adapter_descriptor(bad_ep)
    assert exc.value.code == "unsupported_usb_capability"

    # Bad REST route path traversal.
    bad_rest = _rest_descriptor()
    bad_rest["routes"][0]["path"] = "/v1/../secret"
    with pytest.raises(Incompatible) as exc:
        validate_adapter_descriptor(bad_rest)
    assert exc.value.code == "invalid_descriptor"

    # Incompatible profile/transport pair.
    with pytest.raises(Incompatible) as exc:
        validate_adapter_descriptor(_gatt_descriptor(transport="rest"))
    assert exc.value.code == "incompatible_profile_transport"

    # Disallowed transport.
    with pytest.raises(Incompatible) as exc:
        validate_adapter_descriptor(_rest_descriptor(), allowed_transports=("ble_gatt",))
    assert exc.value.code == "unsupported_transport"


@pytest.mark.parametrize("vendor", ["Apple", "Logitech", "OnMyKey"])
def test_vendor_name_inference_is_strictly_forbidden(vendor):
    # Vendor metadata without explicit capabilities fails closed.
    vendor_only = {
        "schema": DESCRIPTOR_SCHEMA,
        "adapterId": "vendor-only-1",
        "transport": "ble_gatt",
        "profile": "gatt",
        "target": "device/unknown",
        "vendorName": vendor,
        "operations": {
            "hid.get_battery": {
                "serviceUuid": "0x180F",
                "characteristicUuid": "0x2A19",
                "property": "read",
            }
        },
    }
    with pytest.raises(Incompatible) as exc:
        validate_adapter_descriptor(vendor_only)
    assert exc.value.code == "vendor_inference_forbidden"

    # Explicit heuristic flag fails closed even when capabilities are present.
    with_flag = _gatt_descriptor(vendorName=vendor, inferFromVendor=True)
    with pytest.raises(Incompatible) as exc:
        validate_adapter_descriptor(with_flag)
    assert exc.value.code == "vendor_inference_forbidden"


def test_discovery_is_order_independent_and_ignores_vendor_metadata():
    d1 = _gatt_descriptor(vendorName="VendorA", manufacturer="Acme")
    d2 = _uac_descriptor(vendorName="VendorB", deviceName="Headset X")
    d3 = _rest_descriptor(vendorName="VendorC")

    disc_a = discover_transport_features([d1, d2, d3])
    disc_b = discover_transport_features([d3, d1, d2])
    assert disc_a["schema"] == DISCOVERY_SCHEMA
    assert disc_a == disc_b

    # Mutating passive vendor metadata yields identical discovery output and digest.
    d1_alt = copy.deepcopy(d1)
    d1_alt["vendorName"] = "DifferentVendor"
    d1_alt["manufacturer"] = "OtherCorp"
    disc_c = discover_transport_features([d1_alt, d2, d3])
    assert disc_c == disc_a

    assert disc_a["operations"]["hid.get_battery"] == ["ble_gatt", "rest", "web_serial"]
    assert disc_a["transports"]["ble_gatt"]["capabilities"] == ["notify", "read"]
    assert disc_a["transports"]["web_serial"]["usbCapabilities"] == ["control", "isochronous_in"]
    assert disc_a["transports"]["rest"]["routes"] == ["GET /v1/battery", "POST /v1/volume"]

    # Duplicate (transport, adapterId) fails closed.
    with pytest.raises(Incompatible) as exc:
        discover_transport_features([d1, _gatt_descriptor()])
    assert exc.value.code == "duplicate_adapter"


def test_same_operation_across_transports_yields_equivalent_typed_result():
    router = CapabilityRouter([_gatt_descriptor(), _uac_descriptor(), _rest_descriptor()])

    def pure_handler(_request, _route):
        return {"result": {"percent": 87, "charging": False}}

    resp_gatt = router.execute(
        "hid.get_battery",
        transport="ble_gatt",
        request_id="req-1",
        revision=1,
        args={},
        grant=GRANT,
        handler=pure_handler,
    )
    resp_uac = router.execute(
        "hid.get_battery",
        transport="web_serial",
        request_id="req-2",
        revision=1,
        args={},
        grant=GRANT,
        handler=pure_handler,
    )
    resp_rest = router.execute(
        "hid.get_battery",
        transport="rest",
        request_id="req-3",
        revision=1,
        args={},
        grant=GRANT,
        handler=pure_handler,
    )

    assert equivalent_result(resp_gatt, resp_uac) is True
    assert equivalent_result(resp_uac, resp_rest) is True
    assert resp_gatt["receipt"]["digest"] == resp_rest["receipt"]["digest"]

    # Different typed values (bool vs int) are NOT considered equivalent.
    resp_bool = router.execute(
        "hid.get_battery",
        transport="rest",
        request_id="req-4",
        revision=1,
        args={},
        grant=GRANT,
        handler=lambda _req, _route: {"result": {"percent": True, "charging": False}},
    )
    assert equivalent_result(resp_rest, resp_bool) is False

    # Unsupported route on supported transport fails closed explicitly.
    with pytest.raises(Incompatible) as exc:
        router.execute(
            "audio.capture_frame",
            transport="ble_gatt",
            request_id="req-5",
            revision=1,
            args={},
            grant=GRANT,
            handler=pure_handler,
        )
    assert exc.value.code == "unsupported_route"

    # Disallowed transport fails closed explicitly.
    restricted = CapabilityRouter([_rest_descriptor()], allowed_transports=("rest",))
    with pytest.raises(Incompatible) as exc:
        restricted.resolve_route("ble_gatt", "hid.get_battery")
    assert exc.value.code == "unsupported_transport"


@pytest.mark.parametrize(
    ("rest_err", "gatt_err", "serial_err", "expected_status", "expected_code"),
    [
        ({"httpStatus": 403}, {"attCode": 0x05}, {"code": "permission_denied"}, "denied", "permission_denied"),
        ({"httpStatus": 404}, {"attCode": 0x0A}, {"code": "endpoint_not_found"}, "error", "unsupported_route"),
        ({"httpStatus": 408}, {"code": "timeout"}, {"code": "timeout"}, "timeout", "transport_timeout"),
        ({"httpStatus": 499}, {"code": "cancelled"}, {"code": "aborted"}, "cancelled", "request_cancelled"),
        ({"httpStatus": 429}, {"attCode": 0xFE}, {"code": "stall"}, "error", "transport_busy"),
    ],
)
def test_consistent_error_and_status_translation(
    rest_err, gatt_err, serial_err, expected_status, expected_code
):
    r_rest = translate_transport_error("rest", rest_err, request_id="e-1", target="device/h1")
    r_gatt = translate_transport_error("ble_gatt", gatt_err, request_id="e-2", target="device/h1")
    r_ser = translate_transport_error("web_serial", serial_err, request_id="e-3", target="device/h1")

    for resp in (r_rest, r_gatt, r_ser):
        assert resp["status"] == expected_status
        assert resp["receipt"]["errorCode"] == expected_code

    assert equivalent_result(r_rest, r_gatt) is True
    assert equivalent_result(r_gatt, r_ser) is True


def test_error_translation_property_and_unknown_and_router_failure():
    read_denied = translate_transport_error(
        "ble_gatt", {"attCode": 0x02}, request_id="e-prop", target="device/h1"
    )
    assert read_denied["status"] == "error"
    assert read_denied["receipt"]["errorCode"] == "unsupported_property"

    with pytest.raises(Incompatible) as exc:
        translate_transport_error("ble_gatt", {"attCode": 0x99}, request_id="e-u", target="device/h1")
    assert exc.value.code == "unknown_transport_error"

    with pytest.raises(Incompatible) as exc:
        translate_transport_error("web_serial", {"code": "mystery"}, request_id="e-s", target="device/h1")
    assert exc.value.code == "unknown_transport_error"

    router = CapabilityRouter([_rest_descriptor()])

    def failing_handler(_req, _route):
        raise TransportFailure({"httpStatus": 403})

    resp = router.execute(
        "hid.get_battery",
        transport="rest",
        request_id="req-fail",
        revision=1,
        args={},
        grant=GRANT,
        handler=failing_handler,
    )
    assert resp["status"] == "denied"
    assert resp["receipt"]["errorCode"] == "permission_denied"
    assert resp["receipt"]["nativeCode"] == "http:403"
