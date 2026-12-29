# SPDX-License-Identifier: Apache-2.0
"""Verify declarative URIFront and multi-org frontend API contract manifests and fixtures.

Pure metadata and JSON Schema validation over synthetic fixtures. Performs no network I/O,
stores no credentials, executes no UI code, and never grants execution or acceptance authority.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from typing import Any

from .mapping import Incompatible, _validate, require, schema

FRONTEND_CONTRACT_SCHEMA = "semcod.apifit.frontend-contract/v1"
FRONTEND_FIXTURE_RESULT_SCHEMA = "semcod.apifit.frontend-fixture-result/v1"
REQUIRED_VIEW_STATES = frozenset({"loading", "ready", "empty", "error"})
ALLOWED_ADAPTER_PROTOCOLS = frozenset({"rest_openapi", "uri_process", "mcp", "grpc"})
ALLOWED_OPERATION_KINDS = frozenset({"read", "command"})
ALLOWED_RENDER_MODES = frozenset({"html", "svg_document", "svg_image"})
ALLOWED_CACHE_POLICIES = frozenset({"none", "org_scoped_read_only"})
ALLOWED_DATA_CLASSIFICATIONS = frozenset({"synthetic_neutral", "synthetic", "synthetic_fixture"})
FORBIDDEN_CREDENTIAL_KEYS = frozenset({
    "authorization",
    "cookie",
    "set_cookie",
    "token",
    "access_token",
    "refresh_token",
    "api_key",
    "apikey",
    "password",
    "passwd",
    "secret",
    "private_key",
    "client_secret",
    "session_token",
})

_URN_RE = re.compile(r"^urn:[a-z0-9][a-z0-9-]{0,31}:\S+$")
_URI_RE = re.compile(r"^[a-z][a-z0-9+.-]*://\S+$")
_SEMVER_RE = re.compile(r"^(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)(?:-[A-Za-z0-9.]+)?$")
_SHA256_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
_LOCALE_RE = re.compile(r"^[a-z]{2}(?:-[A-Z]{2})?$")
_THEME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
_HTTP_URL_RE = re.compile(r"https?://", re.IGNORECASE)
_SCRIPT_OR_JS_RE = re.compile(r"(?:<\s*script\b|javascript\s*:)", re.IGNORECASE)


def _nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _canonical_digest(value: Any, where: str = "document") -> str:
    try:
        raw = json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError):
        raise Incompatible("invalid_json", where) from None
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _normalize_key(key: str) -> str:
    return re.sub(r"[-\s]+", "_", key.strip().casefold())


def _scan_for_secrets_and_unsafe(value: Any, path: str, *, forbid_http_urls: bool = False) -> None:
    """Reject credential keys, inline script markers, and optionally HTTP(S) endpoints."""
    if isinstance(value, Mapping):
        for raw_key, child in value.items():
            key = str(raw_key)
            require(_normalize_key(key) not in FORBIDDEN_CREDENTIAL_KEYS, "credential_forbidden", f"{path}/{key}")
            _scan_for_secrets_and_unsafe(child, f"{path}/{key}", forbid_http_urls=forbid_http_urls)
    elif isinstance(value, (list, tuple)):
        for idx, item in enumerate(value):
            _scan_for_secrets_and_unsafe(item, f"{path}/{idx}", forbid_http_urls=forbid_http_urls)
    elif isinstance(value, str):
        require(not _SCRIPT_OR_JS_RE.search(value), "inline_code_forbidden", path)
        if forbid_http_urls:
            require(not _HTTP_URL_RE.search(value), "arbitrary_endpoint_forbidden", path)


def _require_unique_matching(items: Any, pattern: re.Pattern[str], code: str, where: str) -> tuple[str, ...]:
    require(isinstance(items, list) and bool(items), code, where)
    out: list[str] = []
    seen: set[str] = set()
    for item in items:
        require(isinstance(item, str) and bool(pattern.fullmatch(item)), code, where)
        require(item not in seen, code, where)
        seen.add(item)
        out.append(item)
    return tuple(out)


def _validate_adapter(raw: Any, idx: int) -> tuple[str, dict[str, Any]]:
    where = f"adapters/{idx}"
    require(isinstance(raw, Mapping), "invalid_adapter", where)
    adapter_id = raw.get("adapter_id")
    require(_nonempty_str(adapter_id), "invalid_adapter_id", where)
    where = f"adapters/{adapter_id}"

    protocol = raw.get("protocol")
    require(isinstance(protocol, str) and protocol in ALLOWED_ADAPTER_PROTOCOLS, "invalid_protocol", where)
    version = raw.get("adapter_version")
    require(isinstance(version, str) and bool(_SEMVER_RE.fullmatch(version)), "invalid_version", where)

    process_uri = raw.get("process_uri")
    require(
        isinstance(process_uri, str)
        and bool(_URI_RE.fullmatch(process_uri))
        and not _HTTP_URL_RE.match(process_uri),
        "invalid_process_uri",
        where,
    )

    urns = [raw.get(field) for field in ("inputs_urn", "logic_urn", "outputs_urn")]
    require(all(isinstance(u, str) and bool(_URN_RE.fullmatch(u)) for u in urns), "invalid_urn", where)
    require(len(set(urns)) == 3, "non_distinct_urns", where)

    op_kind = raw.get("operation_kind")
    require(isinstance(op_kind, str) and op_kind in ALLOWED_OPERATION_KINDS, "invalid_operation_kind", where)

    idem_req = raw.get("idempotency_key_required")
    require(type(idem_req) is bool, "invalid_idempotency_flag", where)
    if op_kind == "command":
        require(idem_req is True, "command_requires_idempotency", where)

    input_schema = schema(raw.get("input_schema"))
    output_schema = schema(raw.get("output_schema"))
    return adapter_id, {
        "adapter_id": adapter_id,
        "protocol": protocol,
        "adapter_version": version,
        "process_uri": process_uri,
        "inputs_urn": urns[0],
        "logic_urn": urns[1],
        "outputs_urn": urns[2],
        "operation_kind": op_kind,
        "idempotency_key_required": idem_req,
        "input_schema": input_schema,
        "output_schema": output_schema,
    }


def _validate_view(
    raw: Any,
    idx: int,
    *,
    render_mode: str,
    adapters: dict[str, dict[str, Any]],
) -> tuple[str, dict[str, Any]]:
    where = f"views/{idx}"
    require(isinstance(raw, Mapping), "invalid_view", where)
    view_id = raw.get("view_id")
    require(_nonempty_str(view_id), "invalid_view_id", where)
    where = f"views/{view_id}"

    for field in ("view_urn", "component_urn", "style_urn"):
        val = raw.get(field)
        require(isinstance(val, str) and bool(_URN_RE.fullmatch(val)), "invalid_urn", f"{where}/{field}")

    states = raw.get("states")
    require(isinstance(states, (list, set, frozenset)) and all(isinstance(s, str) for s in states),
            "invalid_view_states", where)
    require(set(states) == REQUIRED_VIEW_STATES, "invalid_view_states", where)

    allowed = raw.get("allowed_adapters")
    require(isinstance(allowed, list) and bool(allowed), "invalid_allowed_adapters", where)
    seen: set[str] = set()
    for aid in allowed:
        require(isinstance(aid, str) and aid in adapters and aid not in seen, "invalid_allowed_adapters", where)
        seen.add(aid)
        if render_mode == "svg_image":
            require(
                adapters[aid]["operation_kind"] != "command",
                "svg_image_interactive_forbidden",
                where,
            )

    require(raw.get("organization_scoped") is True, "organization_scope_required", where)
    cache_policy = raw.get("cache_policy")
    require(
        isinstance(cache_policy, str) and cache_policy in ALLOWED_CACHE_POLICIES,
        "invalid_cache_policy",
        where,
    )
    return view_id, {
        "view_id": view_id,
        "allowed_adapters": frozenset(allowed),
        "cache_policy": cache_policy,
    }


def _index_manifest(
    manifest: Mapping[str, Any],
) -> tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    require(isinstance(manifest, Mapping), "invalid_manifest", "manifest")
    require(manifest.get("schema") == FRONTEND_CONTRACT_SCHEMA, "invalid_schema", "schema")
    require(
        manifest.get("execution_authority") is False and manifest.get("acceptance_granted") is False,
        "authority_violation",
        "authority",
    )
    _scan_for_secrets_and_unsafe(manifest, "manifest", forbid_http_urls=True)

    app_id = manifest.get("app_id")
    require(_nonempty_str(app_id), "invalid_app_id", "app_id")
    version = manifest.get("version")
    require(isinstance(version, str) and bool(_SEMVER_RE.fullmatch(version)), "invalid_version", "version")

    runtime_ref = manifest.get("runtime_ref")
    require(
        isinstance(runtime_ref, str)
        and bool(_URN_RE.fullmatch(runtime_ref) or _SHA256_RE.fullmatch(runtime_ref)),
        "invalid_runtime_ref",
        "runtime_ref",
    )

    render_mode = manifest.get("render_mode")
    require(
        isinstance(render_mode, str) and render_mode in ALLOWED_RENDER_MODES,
        "invalid_render_mode",
        "render_mode",
    )
    locales = _require_unique_matching(manifest.get("locales"), _LOCALE_RE, "invalid_locales", "locales")
    themes = _require_unique_matching(manifest.get("themes"), _THEME_RE, "invalid_themes", "themes")

    raw_adapters = manifest.get("adapters")
    require(isinstance(raw_adapters, list) and bool(raw_adapters), "empty_adapters", "adapters")
    adapters: dict[str, dict[str, Any]] = {}
    for idx, entry in enumerate(raw_adapters):
        aid, normalized = _validate_adapter(entry, idx)
        require(aid not in adapters, "duplicate_adapter", f"adapters/{aid}")
        adapters[aid] = normalized

    raw_views = manifest.get("views")
    require(isinstance(raw_views, list) and bool(raw_views), "empty_views", "views")
    views: dict[str, dict[str, Any]] = {}
    for idx, entry in enumerate(raw_views):
        vid, normalized = _validate_view(entry, idx, render_mode=render_mode, adapters=adapters)
        require(vid not in views, "duplicate_view", f"views/{vid}")
        views[vid] = normalized

    summary = {
        "schema": FRONTEND_CONTRACT_SCHEMA,
        "valid": True,
        "app_id": app_id,
        "version": version,
        "render_mode": render_mode,
        "locales": locales,
        "themes": themes,
        "adapter_count": len(adapters),
        "view_count": len(views),
        "manifest_digest": _canonical_digest(manifest, "manifest"),
        "execution_authority": False,
        "acceptance_granted": False,
        "production_gate": "HOLD",
    }
    return summary, adapters, views


def validate_frontend_manifest(manifest: Mapping[str, Any]) -> dict[str, Any]:
    """Validate a Registry-driven URIFront manifest contract without side effects."""
    summary, _adapters, _views = _index_manifest(manifest)
    return summary


def _safe_digest(value: Any) -> str | None:
    try:
        return _canonical_digest(value, "fixture")
    except Incompatible:
        return None


def _check_fixture_events(events: Any, adapter_id: str) -> None:
    require(isinstance(events, list), "invalid_events", "events")
    for idx, event in enumerate(events):
        where = f"events/{idx}"
        require(isinstance(event, Mapping), "invalid_events", where)
        require(_nonempty_str(event.get("event_type")), "invalid_events", f"{where}/event_type")
        require(event.get("adapter_id") == adapter_id, "invalid_events", f"{where}/adapter_id")


def _check_fixture_body(
    summary: dict[str, Any],
    adapters: dict[str, dict[str, Any]],
    views: dict[str, dict[str, Any]],
    fixture: Mapping[str, Any],
) -> tuple[str, str, str, str, str, str]:
    require(isinstance(fixture, Mapping), "invalid_fixture", "fixture")
    view_id = fixture.get("view_id")
    require(isinstance(view_id, str) and view_id in views, "unknown_view", "view_id")
    view = views[view_id]

    adapter_id = fixture.get("adapter_id")
    require(
        isinstance(adapter_id, str) and adapter_id in adapters and adapter_id in view["allowed_adapters"],
        "unauthorized_adapter",
        "adapter_id",
    )
    adapter = adapters[adapter_id]
    op_kind = adapter["operation_kind"]

    state = fixture.get("state")
    require(isinstance(state, str) and state in REQUIRED_VIEW_STATES, "invalid_state", "state")
    locale = fixture.get("locale")
    require(isinstance(locale, str) and locale in summary["locales"], "unsupported_locale", "locale")
    theme = fixture.get("theme")
    require(isinstance(theme, str) and theme in summary["themes"], "unsupported_theme", "theme")

    actor_org = fixture.get("actor_org_id")
    resource_org = fixture.get("resource_org_id")
    require(
        _nonempty_str(actor_org) and _nonempty_str(resource_org) and actor_org == resource_org,
        "org_isolation_violation",
        "resource_org_id",
    )

    cache_org = fixture.get("cache_org_id")
    if cache_org is not None:
        require(_nonempty_str(cache_org) and cache_org == actor_org, "cache_org_leak", "cache_org_id")

    cache_hit = fixture.get("cache_hit", False)
    require(type(cache_hit) is bool, "invalid_cache_hit", "cache_hit")
    if cache_hit:
        require(op_kind != "command", "command_cache_forbidden", "cache_hit")
        require(view["cache_policy"] != "none", "cache_disabled", "cache_hit")

    if op_kind == "command":
        require(_nonempty_str(fixture.get("idempotency_key")), "missing_idempotency_key", "idempotency_key")

    input_payload = fixture.get("input_payload")
    output_payload = fixture.get("output_payload")
    events = fixture.get("events", [])
    _scan_for_secrets_and_unsafe(input_payload, "input_payload")
    if output_payload is not None:
        _scan_for_secrets_and_unsafe(output_payload, "output_payload")
    _scan_for_secrets_and_unsafe(events, "events")

    _validate(adapter["input_schema"], input_payload, "invalid_input")
    if state == "ready":
        require(output_payload is not None, "invalid_output", "output_payload")
        _validate(adapter["output_schema"], output_payload, "invalid_output")
    _check_fixture_events(events, adapter_id)
    return view_id, adapter_id, op_kind, state, locale, theme


def verify_frontend_fixture(
    manifest: Mapping[str, Any],
    fixture: Mapping[str, Any],
    *,
    data_classification: str = "synthetic_neutral",
) -> dict[str, Any]:
    """Verify one synthetic frontend fixture against a validated URIFront manifest.

    Raises PermissionError for non-synthetic data classifications and Incompatible
    if the manifest itself is invalid. Fixture contract violations return a structured
    rejected receipt with execution_authority=False and production_gate='HOLD'.
    """
    if not isinstance(data_classification, str) or data_classification not in ALLOWED_DATA_CLASSIFICATIONS:
        raise PermissionError(
            "only allowlisted synthetic data classifications may enter frontend fixture verification"
        )
    summary, adapters, views = _index_manifest(manifest)
    fixture_digest = _safe_digest(fixture)
    try:
        view_id, adapter_id, op_kind, state, locale, theme = _check_fixture_body(
            summary, adapters, views, fixture
        )
    except Incompatible as exc:
        aid = fixture.get("adapter_id") if isinstance(fixture, Mapping) else None
        op_kind = adapters[aid]["operation_kind"] if isinstance(aid, str) and aid in adapters else None
        return {
            "schema": FRONTEND_FIXTURE_RESULT_SCHEMA,
            "status": "rejected",
            "valid": False,
            "reason": exc.code,
            "where": exc.where,
            "view_id": fixture.get("view_id") if isinstance(fixture, Mapping) else None,
            "adapter_id": aid,
            "operation_kind": op_kind,
            "state": fixture.get("state") if isinstance(fixture, Mapping) else None,
            "locale": fixture.get("locale") if isinstance(fixture, Mapping) else None,
            "theme": fixture.get("theme") if isinstance(fixture, Mapping) else None,
            "manifest_digest": summary["manifest_digest"],
            "fixture_digest": fixture_digest,
            "execution_authority": False,
            "acceptance_granted": False,
            "production_gate": "HOLD",
        }
    return {
        "schema": FRONTEND_FIXTURE_RESULT_SCHEMA,
        "status": "verified",
        "valid": True,
        "reason": None,
        "where": "",
        "view_id": view_id,
        "adapter_id": adapter_id,
        "operation_kind": op_kind,
        "state": state,
        "locale": locale,
        "theme": theme,
        "manifest_digest": summary["manifest_digest"],
        "fixture_digest": fixture_digest,
        "execution_authority": False,
        "acceptance_granted": False,
        "production_gate": "HOLD",
    }
