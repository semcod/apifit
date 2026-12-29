"""Capability adapter descriptors and transport feature discovery (API-011).

Pure zero-I/O stdlib module mapping explicit BLE GATT/HOGP UUIDs and properties,
USB/UAC/USB-Serial interface classes and endpoints, and REST routes onto
`apifit.local_rpc` envelopes. Strictly forbids inferring protocol semantics from
vendor, manufacturer, or device names. Every boundary fails closed via
`apifit.mapping.Incompatible`.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from typing import Any

from .local_rpc import (
    ALLOWED_TRANSPORTS,
    canonical_json_bytes,
    make_request,
    make_response,
    payload_digest,
    validate_response,
)
from .mapping import Incompatible, require, strict_json_equal

DESCRIPTOR_SCHEMA = "apifit/capability-descriptor/v1"
DISCOVERY_SCHEMA = "apifit/transport-feature-discovery/v1"
ERROR_TRANSLATION_SCHEMA = "apifit/translated-transport-error/v1"

SUPPORTED_PROFILES = ("gatt", "hogp", "uac", "usb_serial", "rest")
GATT_PROPERTIES = frozenset({"read", "write", "write_without_response", "notify", "indicate"})
USB_CAPABILITIES = frozenset(
    {
        "control",
        "interrupt_in",
        "interrupt_out",
        "bulk_in",
        "bulk_out",
        "isochronous_in",
        "isochronous_out",
    }
)
USB_DIRECTIONS = frozenset({"in", "out", "bidirectional"})
REST_METHODS = frozenset({"GET", "POST", "PUT", "PATCH", "DELETE"})

HID_SERVICE_UUID = "00001812-0000-1000-8000-00805f9b34fb"
UAC_INTERFACE_CLASS = 0x01

_PROFILE_TRANSPORT_MAP: dict[str, str] = {
    "gatt": "ble_gatt",
    "hogp": "ble_gatt",
    "uac": "web_serial",
    "usb_serial": "web_serial",
    "rest": "rest",
}

_BT_BASE_UUID_SUFFIX = "-0000-1000-8000-00805f9b34fb"
_UUID_16_RE = re.compile(r"^(?:0[xX])?([0-9a-fA-F]{4})$")
_UUID_128_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_OP_RE = re.compile(r"^[a-z0-9][a-z0-9._:-]{0,127}$")
_TARGET_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,255}$")
_PATH_RE = re.compile(r"^/[A-Za-z0-9._/{}:-]*$")

_VENDOR_METADATA_KEYS = frozenset({"vendorName", "manufacturer", "deviceName", "vendorId"})
_VENDOR_HEURISTIC_KEYS = frozenset({"inferFromVendor", "vendorHeuristic"})
_COMMON_DESCRIPTOR_KEYS = frozenset(
    {
        "schema",
        "adapterId",
        "transport",
        "profile",
        "target",
        "operations",
        "services",
        "usb",
        "endpoints",
        "routes",
    }
    | _VENDOR_METADATA_KEYS
    | _VENDOR_HEURISTIC_KEYS
)

_REST_ERROR_MAP: dict[int, tuple[str, str, bool]] = {
    400: ("error", "invalid_request", False),
    401: ("denied", "permission_denied", False),
    403: ("denied", "permission_denied", False),
    404: ("error", "unsupported_route", False),
    405: ("error", "unsupported_route", False),
    408: ("timeout", "transport_timeout", True),
    409: ("error", "state_conflict", False),
    422: ("error", "invalid_request", False),
    429: ("error", "transport_busy", True),
    499: ("cancelled", "request_cancelled", True),
    501: ("error", "unsupported_route", False),
    503: ("error", "transport_busy", True),
    504: ("timeout", "transport_timeout", True),
}

_GATT_ERROR_MAP: dict[int | str, tuple[str, str, bool]] = {
    0x02: ("error", "unsupported_property", False),
    "read_not_permitted": ("error", "unsupported_property", False),
    0x03: ("error", "unsupported_property", False),
    "write_not_permitted": ("error", "unsupported_property", False),
    0x05: ("denied", "permission_denied", False),
    "insufficient_authentication": ("denied", "permission_denied", False),
    0x06: ("error", "unsupported_route", False),
    "request_not_supported": ("error", "unsupported_route", False),
    0x0A: ("error", "unsupported_route", False),
    "attribute_not_found": ("error", "unsupported_route", False),
    0x0D: ("error", "invalid_request", False),
    "invalid_attribute_value_length": ("error", "invalid_request", False),
    0x0E: ("error", "transport_error", True),
    "unlikely_error": ("error", "transport_error", True),
    0x0F: ("denied", "permission_denied", False),
    "insufficient_encryption": ("denied", "permission_denied", False),
    0xFE: ("error", "transport_busy", True),
    "busy": ("error", "transport_busy", True),
    "disconnected": ("error", "transport_error", True),
    "timeout": ("timeout", "transport_timeout", True),
    "cancelled": ("cancelled", "request_cancelled", True),
}

_WEB_SERIAL_ERROR_MAP: dict[str, tuple[str, str, bool]] = {
    "permission_denied": ("denied", "permission_denied", False),
    "not_allowed": ("denied", "permission_denied", False),
    "unsupported_route": ("error", "unsupported_route", False),
    "endpoint_not_found": ("error", "unsupported_route", False),
    "unsupported_capability": ("error", "unsupported_route", False),
    "timeout": ("timeout", "transport_timeout", True),
    "cancelled": ("cancelled", "request_cancelled", True),
    "aborted": ("cancelled", "request_cancelled", True),
    "busy": ("error", "transport_busy", True),
    "stall": ("error", "transport_busy", True),
    "invalid_frame": ("error", "invalid_request", False),
    "framing_error": ("error", "invalid_request", False),
    "disconnected": ("error", "transport_error", True),
    "io_error": ("error", "transport_error", True),
}


class TransportFailure(Exception):
    """Pure transport-layer failure carrying a native error dictionary for translation."""

    def __init__(self, raw_error: dict[str, Any]) -> None:
        self.raw_error = raw_error
        super().__init__("transport_failure")


def normalize_uuid(value: Any, where: str = "uuid") -> str:
    """Normalize a 16-bit or 128-bit UUID string to canonical lowercase 128-bit form."""
    require(isinstance(value, str), "invalid_uuid", where)
    text = value.strip()
    m16 = _UUID_16_RE.fullmatch(text)
    if m16 is not None:
        return f"0000{m16.group(1).lower()}{_BT_BASE_UUID_SUFFIX}"
    if _UUID_128_RE.fullmatch(text) is not None:
        return text.lower()
    raise Incompatible("invalid_uuid", where)


def _check_non_empty_id(value: Any, where: str, pattern: re.Pattern[str] = _ID_RE) -> str:
    require(isinstance(value, str) and bool(pattern.fullmatch(value)), "invalid_descriptor", where)
    return value


def _check_non_negative_int(value: Any, where: str, code: str = "invalid_descriptor") -> int:
    require(type(value) is int and value >= 0, code, where)
    return value


def _check_allowed_transport(transport: Any, allowed_transports: Iterable[str]) -> str:
    allowed = tuple(allowed_transports)
    require(bool(allowed) and all(t in ALLOWED_TRANSPORTS for t in allowed), "invalid_allowlist")
    require(
        isinstance(transport, str) and transport in allowed,
        "unsupported_transport",
        "transport",
    )
    return transport


def _check_no_vendor_inference(descriptor: dict[str, Any], profile: str) -> None:
    for key in _VENDOR_HEURISTIC_KEYS:
        if key in descriptor:
            require(
                descriptor[key] is False,
                "vendor_inference_forbidden",
                key,
            )
    has_vendor_meta = any(key in descriptor for key in _VENDOR_METADATA_KEYS)
    if profile in ("gatt", "hogp"):
        has_caps = bool(descriptor.get("services"))
    elif profile in ("uac", "usb_serial"):
        has_caps = bool(descriptor.get("usb")) and bool(descriptor.get("endpoints"))
    else:
        has_caps = bool(descriptor.get("routes"))
    if not has_caps and has_vendor_meta:
        raise Incompatible("vendor_inference_forbidden", profile)
    require(has_caps, "missing_capability_descriptor", profile)


def _validate_gatt_services(
    raw_services: Any, *, profile: str
) -> tuple[list[dict[str, Any]], dict[tuple[str, str], frozenset[str]]]:
    require(isinstance(raw_services, list) and bool(raw_services), "missing_capability_descriptor", "services")
    services: list[dict[str, Any]] = []
    char_index: dict[tuple[str, str], frozenset[str]] = {}
    seen_services: set[str] = set()
    has_hid_service = False

    for s_idx, svc in enumerate(raw_services):
        where = f"services/{s_idx}"
        require(isinstance(svc, dict), "invalid_descriptor", where)
        require(svc.keys() <= {"serviceUuid", "characteristics"}, "invalid_descriptor", where)
        svc_uuid = normalize_uuid(svc.get("serviceUuid"), f"{where}/serviceUuid")
        require(svc_uuid not in seen_services, "duplicate_service", where)
        seen_services.add(svc_uuid)
        if svc_uuid == HID_SERVICE_UUID:
            has_hid_service = True

        raw_chars = svc.get("characteristics")
        require(isinstance(raw_chars, list) and bool(raw_chars), "invalid_descriptor", f"{where}/characteristics")
        chars: list[dict[str, Any]] = []
        for c_idx, char in enumerate(raw_chars):
            c_where = f"{where}/characteristics/{c_idx}"
            require(isinstance(char, dict), "invalid_descriptor", c_where)
            allowed_char_keys = {"characteristicUuid", "properties", "reportId", "usagePage", "usage"}
            require(char.keys() <= allowed_char_keys, "invalid_descriptor", c_where)
            char_uuid = normalize_uuid(char.get("characteristicUuid"), f"{c_where}/characteristicUuid")
            pair = (svc_uuid, char_uuid)
            require(pair not in char_index, "duplicate_characteristic", c_where)

            raw_props = char.get("properties")
            require(isinstance(raw_props, list) and bool(raw_props), "invalid_descriptor", f"{c_where}/properties")
            require(
                all(isinstance(p, str) and p in GATT_PROPERTIES for p in raw_props),
                "unsupported_property",
                f"{c_where}/properties",
            )
            props_set = frozenset(raw_props)
            char_entry: dict[str, Any] = {
                "characteristicUuid": char_uuid,
                "properties": sorted(props_set),
            }
            if profile == "hogp" and svc_uuid == HID_SERVICE_UUID:
                report_id = _check_non_negative_int(char.get("reportId"), f"{c_where}/reportId")
                usage_page = _check_non_negative_int(char.get("usagePage"), f"{c_where}/usagePage")
                usage = _check_non_negative_int(char.get("usage"), f"{c_where}/usage")
                char_entry["reportId"] = report_id
                char_entry["usagePage"] = usage_page
                char_entry["usage"] = usage
            else:
                for opt in ("reportId", "usagePage", "usage"):
                    if opt in char:
                        char_entry[opt] = _check_non_negative_int(char[opt], f"{c_where}/{opt}")

            char_index[pair] = props_set
            chars.append(char_entry)

        chars.sort(key=lambda item: item["characteristicUuid"])
        services.append({"serviceUuid": svc_uuid, "characteristics": chars})

    if profile == "hogp":
        require(has_hid_service, "missing_hid_service", "services")

    services.sort(key=lambda item: item["serviceUuid"])
    return services, char_index


def _validate_usb_descriptor(
    raw_usb: Any, raw_endpoints: Any, *, profile: str
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[tuple[int, str], str]]:
    require(isinstance(raw_usb, dict), "missing_capability_descriptor", "usb")
    allowed_usb_keys = {
        "interfaceClass",
        "interfaceSubClass",
        "interfaceProtocol",
        "sampleRatesHz",
        "channels",
        "audioControls",
    }
    require(raw_usb.keys() <= allowed_usb_keys, "invalid_descriptor", "usb")
    iface_class = _check_non_negative_int(raw_usb.get("interfaceClass"), "usb/interfaceClass")
    require(iface_class <= 0xFF, "invalid_descriptor", "usb/interfaceClass")
    iface_subclass = _check_non_negative_int(raw_usb.get("interfaceSubClass"), "usb/interfaceSubClass")
    require(iface_subclass <= 0xFF, "invalid_descriptor", "usb/interfaceSubClass")
    iface_proto = raw_usb.get("interfaceProtocol", 0)
    _check_non_negative_int(iface_proto, "usb/interfaceProtocol")
    require(iface_proto <= 0xFF, "invalid_descriptor", "usb/interfaceProtocol")

    usb_norm: dict[str, Any] = {
        "interfaceClass": iface_class,
        "interfaceSubClass": iface_subclass,
        "interfaceProtocol": iface_proto,
    }
    if profile == "uac":
        require(iface_class == UAC_INTERFACE_CLASS, "invalid_uac_interface_class", "usb/interfaceClass")
        sample_rates = raw_usb.get("sampleRatesHz")
        channels = raw_usb.get("channels")
        controls = raw_usb.get("audioControls")
        has_audio_spec = False
        if sample_rates is not None:
            require(
                isinstance(sample_rates, list)
                and bool(sample_rates)
                and all(type(r) is int and r > 0 for r in sample_rates),
                "invalid_descriptor",
                "usb/sampleRatesHz",
            )
            usb_norm["sampleRatesHz"] = sorted(set(sample_rates))
            has_audio_spec = True
        if channels is not None:
            require(type(channels) is int and channels >= 1, "invalid_descriptor", "usb/channels")
            usb_norm["channels"] = channels
            has_audio_spec = True
        if controls is not None:
            require(
                isinstance(controls, list)
                and bool(controls)
                and all(isinstance(c, str) and bool(c.strip()) for c in controls),
                "invalid_descriptor",
                "usb/audioControls",
            )
            usb_norm["audioControls"] = sorted(set(controls))
            has_audio_spec = True
        require(has_audio_spec, "missing_uac_capabilities", "usb")

    require(isinstance(raw_endpoints, list) and bool(raw_endpoints), "missing_capability_descriptor", "endpoints")
    endpoints: list[dict[str, Any]] = []
    endpoint_index: dict[tuple[int, str], str] = {}
    for idx, ep in enumerate(raw_endpoints):
        where = f"endpoints/{idx}"
        require(isinstance(ep, dict), "invalid_descriptor", where)
        require(ep.keys() == {"address", "direction", "capability"}, "invalid_descriptor", where)
        addr = _check_non_negative_int(ep.get("address"), f"{where}/address")
        require(addr <= 0xFF, "invalid_descriptor", f"{where}/address")
        direction = ep.get("direction")
        require(isinstance(direction, str) and direction in USB_DIRECTIONS, "invalid_descriptor", f"{where}/direction")
        cap = ep.get("capability")
        require(
            isinstance(cap, str) and cap in USB_CAPABILITIES,
            "unsupported_usb_capability",
            f"{where}/capability",
        )
        key = (addr, direction)
        require(key not in endpoint_index, "duplicate_endpoint", where)
        endpoint_index[key] = cap
        endpoints.append({"address": addr, "direction": direction, "capability": cap})

    endpoints.sort(key=lambda item: (item["address"], item["direction"]))
    return usb_norm, endpoints, endpoint_index


def _validate_rest_routes(raw_routes: Any) -> tuple[list[dict[str, Any]], set[tuple[str, str]]]:
    require(isinstance(raw_routes, list) and bool(raw_routes), "missing_capability_descriptor", "routes")
    routes: list[dict[str, Any]] = []
    route_index: set[tuple[str, str]] = set()
    for idx, route in enumerate(raw_routes):
        where = f"routes/{idx}"
        require(isinstance(route, dict), "invalid_descriptor", where)
        require(route.keys() == {"method", "path"}, "invalid_descriptor", where)
        method = route.get("method")
        require(isinstance(method, str) and method.upper() in REST_METHODS, "invalid_descriptor", f"{where}/method")
        norm_method = method.upper()
        path = route.get("path")
        require(
            isinstance(path, str) and bool(_PATH_RE.fullmatch(path)) and ".." not in path.split("/"),
            "invalid_descriptor",
            f"{where}/path",
        )
        key = (norm_method, path)
        require(key not in route_index, "duplicate_route", where)
        route_index.add(key)
        routes.append({"method": norm_method, "path": path})

    routes.sort(key=lambda item: (item["path"], item["method"]))
    return routes, route_index


def validate_adapter_descriptor(
    descriptor: Any,
    *,
    allowed_transports: Iterable[str] = ALLOWED_TRANSPORTS,
) -> dict[str, Any]:
    """Validate and normalize a versioned capability adapter descriptor."""
    require(isinstance(descriptor, dict), "invalid_descriptor", "descriptor")
    require(descriptor.keys() <= _COMMON_DESCRIPTOR_KEYS, "invalid_descriptor", "descriptor")
    require(descriptor.get("schema") == DESCRIPTOR_SCHEMA, "invalid_schema_version", "schema")
    adapter_id = _check_non_empty_id(descriptor.get("adapterId"), "adapterId")
    transport = _check_allowed_transport(descriptor.get("transport"), allowed_transports)
    profile = descriptor.get("profile")
    require(isinstance(profile, str) and profile in SUPPORTED_PROFILES, "unsupported_profile", "profile")
    require(
        _PROFILE_TRANSPORT_MAP[profile] == transport,
        "incompatible_profile_transport",
        f"{profile}/{transport}",
    )
    target = _check_non_empty_id(descriptor.get("target"), "target", _TARGET_RE)

    _check_no_vendor_inference(descriptor, profile)

    normalized: dict[str, Any] = {
        "schema": DESCRIPTOR_SCHEMA,
        "adapterId": adapter_id,
        "transport": transport,
        "profile": profile,
        "target": target,
    }

    raw_ops = descriptor.get("operations")
    require(isinstance(raw_ops, dict) and bool(raw_ops), "invalid_descriptor", "operations")
    norm_ops: dict[str, dict[str, Any]] = {}

    if profile in ("gatt", "hogp"):
        require("usb" not in descriptor and "endpoints" not in descriptor and "routes" not in descriptor, "invalid_descriptor", profile)
        services, char_index = _validate_gatt_services(descriptor.get("services"), profile=profile)
        normalized["services"] = services
        for op_name, spec in raw_ops.items():
            op = _check_non_empty_id(op_name, f"operations/{op_name}", _OP_RE)
            where = f"operations/{op}"
            require(isinstance(spec, dict), "invalid_descriptor", where)
            require(
                spec.keys() == {"serviceUuid", "characteristicUuid", "property"},
                "invalid_descriptor",
                where,
            )
            svc_uuid = normalize_uuid(spec.get("serviceUuid"), f"{where}/serviceUuid")
            char_uuid = normalize_uuid(spec.get("characteristicUuid"), f"{where}/characteristicUuid")
            prop = spec.get("property")
            require(isinstance(prop, str) and prop in GATT_PROPERTIES, "unsupported_property", f"{where}/property")
            pair = (svc_uuid, char_uuid)
            require(pair in char_index, "unknown_characteristic", where)
            require(prop in char_index[pair], "unsupported_property", where)
            norm_ops[op] = {
                "serviceUuid": svc_uuid,
                "characteristicUuid": char_uuid,
                "property": prop,
            }
    elif profile in ("uac", "usb_serial"):
        require("services" not in descriptor and "routes" not in descriptor, "invalid_descriptor", profile)
        usb_norm, endpoints, endpoint_index = _validate_usb_descriptor(
            descriptor.get("usb"), descriptor.get("endpoints"), profile=profile
        )
        normalized["usb"] = usb_norm
        normalized["endpoints"] = endpoints
        for op_name, spec in raw_ops.items():
            op = _check_non_empty_id(op_name, f"operations/{op_name}", _OP_RE)
            where = f"operations/{op}"
            require(isinstance(spec, dict), "invalid_descriptor", where)
            require(spec.keys() == {"address", "direction", "capability"}, "invalid_descriptor", where)
            addr = _check_non_negative_int(spec.get("address"), f"{where}/address")
            direction = spec.get("direction")
            require(isinstance(direction, str) and direction in USB_DIRECTIONS, "invalid_descriptor", f"{where}/direction")
            cap = spec.get("capability")
            require(
                isinstance(cap, str) and cap in USB_CAPABILITIES,
                "unsupported_usb_capability",
                f"{where}/capability",
            )
            key = (addr, direction)
            require(key in endpoint_index, "unsupported_route", where)
            require(endpoint_index[key] == cap, "unsupported_usb_capability", where)
            norm_ops[op] = {"address": addr, "direction": direction, "capability": cap}
    else:
        require("services" not in descriptor and "usb" not in descriptor and "endpoints" not in descriptor, "invalid_descriptor", profile)
        routes, route_index = _validate_rest_routes(descriptor.get("routes"))
        normalized["routes"] = routes
        for op_name, spec in raw_ops.items():
            op = _check_non_empty_id(op_name, f"operations/{op_name}", _OP_RE)
            where = f"operations/{op}"
            require(isinstance(spec, dict), "invalid_descriptor", where)
            require(spec.keys() == {"method", "path"}, "invalid_descriptor", where)
            method = spec.get("method")
            require(isinstance(method, str) and method.upper() in REST_METHODS, "invalid_descriptor", f"{where}/method")
            norm_method = method.upper()
            path = spec.get("path")
            require(
                isinstance(path, str) and bool(_PATH_RE.fullmatch(path)) and ".." not in path.split("/"),
                "invalid_descriptor",
                f"{where}/path",
            )
            require((norm_method, path) in route_index, "unsupported_route", where)
            norm_ops[op] = {"method": norm_method, "path": path}

    normalized["operations"] = {k: norm_ops[k] for k in sorted(norm_ops)}
    canonical_json_bytes(normalized)
    return normalized


def discover_transport_features(
    descriptors: Iterable[dict[str, Any]],
    *,
    allowed_transports: Iterable[str] = ALLOWED_TRANSPORTS,
) -> dict[str, Any]:
    """Build a deterministic feature discovery matrix independent of input order or vendor name."""
    seen_adapters: set[tuple[str, str]] = set()
    by_transport: dict[str, list[dict[str, Any]]] = {}
    op_transports: dict[str, set[str]] = {}

    for raw in descriptors:
        norm = validate_adapter_descriptor(raw, allowed_transports=allowed_transports)
        adapter_key = (norm["transport"], norm["adapterId"])
        require(adapter_key not in seen_adapters, "duplicate_adapter", f"{adapter_key[0]}/{adapter_key[1]}")
        seen_adapters.add(adapter_key)
        by_transport.setdefault(norm["transport"], []).append(norm)
        for op in norm["operations"]:
            op_transports.setdefault(op, set()).add(norm["transport"])

    transports_out: dict[str, dict[str, Any]] = {}
    for transport in sorted(by_transport):
        adapters = sorted(by_transport[transport], key=lambda item: item["adapterId"])
        profiles: set[str] = set()
        gatt_props: set[str] = set()
        usb_caps: set[str] = set()
        uuids: set[str] = set()
        routes: set[str] = set()
        ops: set[str] = set()
        adapter_ids: list[str] = []

        for adapter in adapters:
            adapter_ids.append(adapter["adapterId"])
            profiles.add(adapter["profile"])
            ops.update(adapter["operations"].keys())
            if adapter["profile"] in ("gatt", "hogp"):
                for svc in adapter["services"]:
                    uuids.add(svc["serviceUuid"])
                    for char in svc["characteristics"]:
                        uuids.add(char["characteristicUuid"])
                        gatt_props.update(char["properties"])
            elif adapter["profile"] in ("uac", "usb_serial"):
                for ep in adapter["endpoints"]:
                    usb_caps.add(ep["capability"])
            else:
                for route in adapter["routes"]:
                    routes.add(f"{route['method']} {route['path']}")

        transports_out[transport] = {
            "adapterIds": adapter_ids,
            "profiles": sorted(profiles),
            "capabilities": sorted(gatt_props | usb_caps),
            "uuids": sorted(uuids),
            "usbCapabilities": sorted(usb_caps),
            "routes": sorted(routes),
            "supportedOps": sorted(ops),
        }

    payload: dict[str, Any] = {
        "schema": DISCOVERY_SCHEMA,
        "transports": transports_out,
        "operations": {op: sorted(op_transports[op]) for op in sorted(op_transports)},
    }
    payload["digest"] = payload_digest(payload)
    return payload


def translate_transport_error(
    transport: str,
    raw_error: Any,
    *,
    request_id: str,
    target: str,
) -> dict[str, Any]:
    """Translate a transport-native error into a canonical `apifit/local-rpc-response/v1` envelope."""
    require(
        isinstance(transport, str) and transport in ALLOWED_TRANSPORTS,
        "unsupported_transport",
        "transport",
    )
    require(isinstance(raw_error, dict) and bool(raw_error), "invalid_transport_error", "raw_error")

    mapping: tuple[str, str, bool] | None = None
    native_code: str

    if transport == "rest":
        code = raw_error.get("httpStatus")
        require(type(code) is int and 400 <= code <= 599, "unknown_transport_error", "httpStatus")
        mapping = _REST_ERROR_MAP.get(code, ("error", "transport_error", code >= 500))
        native_code = f"http:{code}"
    elif transport == "ble_gatt":
        code = raw_error.get("attCode", raw_error.get("code"))
        if type(code) is int:
            mapping = _GATT_ERROR_MAP.get(code)
            native_code = f"att:0x{code:02x}"
        elif isinstance(code, str) and code.strip():
            norm_code = code.strip().lower()
            mapping = _GATT_ERROR_MAP.get(norm_code)
            native_code = f"gatt:{norm_code}"
        else:
            raise Incompatible("unknown_transport_error", "attCode")
        require(mapping is not None, "unknown_transport_error", native_code)
    else:
        code = raw_error.get("code")
        require(isinstance(code, str) and bool(code.strip()), "unknown_transport_error", "code")
        norm_code = code.strip().lower()
        mapping = _WEB_SERIAL_ERROR_MAP.get(norm_code)
        native_code = f"serial:{norm_code}"
        require(mapping is not None, "unknown_transport_error", native_code)

    status, canonical_code, retryable = mapping
    receipt: dict[str, Any] = {
        "schema": ERROR_TRANSLATION_SCHEMA,
        "target": target,
        "transport": transport,
        "errorCode": canonical_code,
        "retryable": retryable,
        "nativeCode": native_code,
    }
    return make_response(id=request_id, status=status, receipt=receipt, readback=None)


def equivalent_result(resp_a: dict[str, Any], resp_b: dict[str, Any]) -> bool:
    """Return True if two validated RPC responses represent the same typed outcome across transports."""
    a = validate_response(resp_a)
    b = validate_response(resp_b)
    if a["status"] != b["status"]:
        return False
    if a["status"] == "ok":
        return (
            a["receipt"].get("digest") == b["receipt"].get("digest")
            and strict_json_equal(a["readback"], b["readback"])
        )
    return (
        a["receipt"].get("errorCode") == b["receipt"].get("errorCode")
        and strict_json_equal(a["readback"], b["readback"])
    )


class CapabilityRouter:
    """Pure in-memory router enforcing explicit capability descriptors across transports."""

    def __init__(
        self,
        descriptors: Iterable[dict[str, Any]],
        *,
        allowed_transports: Iterable[str] = ALLOWED_TRANSPORTS,
    ) -> None:
        self.allowed_transports = tuple(allowed_transports)
        require(
            bool(self.allowed_transports) and all(t in ALLOWED_TRANSPORTS for t in self.allowed_transports),
            "invalid_allowlist",
            "allowed_transports",
        )
        self._descriptors: list[dict[str, Any]] = []
        self._route_index: dict[tuple[str, str], tuple[dict[str, Any], dict[str, Any]]] = {}
        seen_adapters: set[tuple[str, str]] = set()

        for raw in descriptors:
            norm = validate_adapter_descriptor(raw, allowed_transports=self.allowed_transports)
            adapter_key = (norm["transport"], norm["adapterId"])
            require(
                adapter_key not in seen_adapters,
                "duplicate_adapter",
                f"{adapter_key[0]}/{adapter_key[1]}",
            )
            seen_adapters.add(adapter_key)
            self._descriptors.append(norm)
            for op, spec in norm["operations"].items():
                route_key = (norm["transport"], op)
                require(
                    route_key not in self._route_index,
                    "ambiguous_route",
                    f"{norm['transport']}/{op}",
                )
                self._route_index[route_key] = (norm, spec)

    def discover(self) -> dict[str, Any]:
        """Return deterministic transport feature discovery over registered descriptors."""
        return discover_transport_features(
            self._descriptors, allowed_transports=self.allowed_transports
        )

    def resolve_route(self, transport: str, op: str) -> dict[str, Any]:
        """Resolve an explicit capability route or fail closed on unsupported transport/route."""
        _check_allowed_transport(transport, self.allowed_transports)
        key = (transport, op)
        require(key in self._route_index, "unsupported_route", f"{transport}/{op}")
        descriptor, spec = self._route_index[key]
        return {
            "transport": transport,
            "profile": descriptor["profile"],
            "adapterId": descriptor["adapterId"],
            "target": descriptor["target"],
            "op": op,
            "route": dict(spec),
        }

    def execute(
        self,
        op: str,
        *,
        transport: str,
        request_id: str,
        revision: str | int,
        args: dict[str, Any],
        grant: dict[str, Any],
        handler: Callable[[dict[str, Any], dict[str, Any]], dict[str, Any]],
    ) -> dict[str, Any]:
        """Validate, route, and normalize a pure adapter invocation into a local RPC response."""
        resolved = self.resolve_route(transport, op)
        request = make_request(
            id=request_id,
            op=op,
            target=resolved["target"],
            revision=revision,
            args=args,
            grant=grant,
        )
        try:
            raw_out = handler(request, resolved)
        except TransportFailure as exc:
            return translate_transport_error(
                transport, exc.raw_error, request_id=request_id, target=resolved["target"]
            )
        require(isinstance(raw_out, dict) and "result" in raw_out, "invalid_handler_result", "result")
        result = raw_out["result"]
        require(isinstance(result, dict), "invalid_handler_result", "result")
        result_digest = payload_digest(result)
        return make_response(
            id=request_id,
            status="ok",
            receipt={
                "target": resolved["target"],
                "digest": result_digest,
                "transport": transport,
                "profile": resolved["profile"],
                "op": op,
            },
            readback=result,
        )
