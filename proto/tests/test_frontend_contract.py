# SPDX-License-Identifier: Apache-2.0
"""Contract tests for URIFront and multi-org frontend API manifest and fixture verification."""

from __future__ import annotations

import copy
from typing import Any

import pytest
from apifit.frontend_contract import (
    FRONTEND_CONTRACT_SCHEMA,
    FRONTEND_FIXTURE_RESULT_SCHEMA,
    validate_frontend_manifest,
    verify_frontend_fixture,
)
from apifit.mapping import Incompatible


def _fakturapp2_manifest(
    *,
    render_mode: str = "html",
    cache_policy: str = "org_scoped_read_only",
) -> dict[str, Any]:
    return {
        "schema": FRONTEND_CONTRACT_SCHEMA,
        "app_id": "dockuri.fakturapp2",
        "version": "0.2.0",
        "runtime_ref": "urn:dockuri:runtime:willapx:0.2.0",
        "render_mode": render_mode,
        "locales": ["pl", "de", "en"],
        "themes": ["dark", "white", "warm"],
        "execution_authority": False,
        "acceptance_granted": False,
        "adapters": [
            {
                "adapter_id": "report_read",
                "protocol": "rest_openapi",
                "adapter_version": "1.0.0",
                "process_uri": "uriprocess://fakturapp2/report/read",
                "inputs_urn": "urn:urifront:fakturapp2:report-read:in:v1",
                "logic_urn": "urn:urifront:fakturapp2:report-read:logic:v1",
                "outputs_urn": "urn:urifront:fakturapp2:report-read:out:v1",
                "operation_kind": "read",
                "idempotency_key_required": False,
                "input_schema": {
                    "type": "object",
                    "required": ["month"],
                    "properties": {"month": {"type": "string"}},
                    "additionalProperties": False,
                },
                "output_schema": {
                    "type": "object",
                    "required": ["invoice_count", "currency"],
                    "properties": {
                        "invoice_count": {"type": "integer", "minimum": 0},
                        "currency": {"type": "string"},
                    },
                    "additionalProperties": False,
                },
            },
            {
                "adapter_id": "export_draft",
                "protocol": "uri_process",
                "adapter_version": "1.0.0",
                "process_uri": "uriprocess://fakturapp2/report/export-draft",
                "inputs_urn": "urn:urifront:fakturapp2:export-draft:in:v1",
                "logic_urn": "urn:urifront:fakturapp2:export-draft:logic:v1",
                "outputs_urn": "urn:urifront:fakturapp2:export-draft:out:v1",
                "operation_kind": "command",
                "idempotency_key_required": True,
                "input_schema": {
                    "type": "object",
                    "required": ["month", "format"],
                    "properties": {
                        "month": {"type": "string"},
                        "format": {"type": "string", "enum": ["pdf", "csv"]},
                    },
                    "additionalProperties": False,
                },
                "output_schema": {
                    "type": "object",
                    "required": ["draft_id"],
                    "properties": {"draft_id": {"type": "string"}},
                    "additionalProperties": False,
                },
            },
        ],
        "views": [
            {
                "view_id": "monthly_report",
                "view_urn": "urn:urifront:fakturapp2:view:monthly-report:v1",
                "component_urn": "urn:urifront:fakturapp2:component:report-grid:v1",
                "style_urn": "urn:urifront:fakturapp2:style:white:v1",
                "states": ["loading", "ready", "empty", "error"],
                "allowed_adapters": ["report_read", "export_draft"],
                "organization_scoped": True,
                "cache_policy": cache_policy,
            }
        ],
    }


def _fabless_manifest() -> dict[str, Any]:
    return {
        "schema": FRONTEND_CONTRACT_SCHEMA,
        "app_id": "prototypowanie.fabless",
        "version": "0.1.0",
        "runtime_ref": "sha256:" + "a" * 64,
        "render_mode": "svg_document",
        "locales": ["pl", "de", "en"],
        "themes": ["dark", "white", "warm"],
        "execution_authority": False,
        "acceptance_granted": False,
        "adapters": [
            {
                "adapter_id": "catalog_query",
                "protocol": "mcp",
                "adapter_version": "1.0.0",
                "process_uri": "uriprocess://fabless/catalog/query",
                "inputs_urn": "urn:urifront:fabless:catalog-query:in:v1",
                "logic_urn": "urn:urifront:fabless:catalog-query:logic:v1",
                "outputs_urn": "urn:urifront:fabless:catalog-query:out:v1",
                "operation_kind": "read",
                "idempotency_key_required": False,
                "input_schema": {
                    "type": "object",
                    "required": ["projection"],
                    "properties": {
                        "projection": {
                            "type": "string",
                            "enum": ["services", "categories", "marketplace", "pkd"],
                        }
                    },
                    "additionalProperties": False,
                },
                "output_schema": {
                    "type": "object",
                    "required": ["offer_count"],
                    "properties": {"offer_count": {"type": "integer", "minimum": 0}},
                    "additionalProperties": False,
                },
            },
            {
                "adapter_id": "visibility_update",
                "protocol": "grpc",
                "adapter_version": "1.0.0",
                "process_uri": "uriprocess://fabless/org/visibility-update",
                "inputs_urn": "urn:urifront:fabless:visibility:in:v1",
                "logic_urn": "urn:urifront:fabless:visibility:logic:v1",
                "outputs_urn": "urn:urifront:fabless:visibility:out:v1",
                "operation_kind": "command",
                "idempotency_key_required": True,
                "input_schema": {
                    "type": "object",
                    "required": ["profile_id", "public"],
                    "properties": {
                        "profile_id": {"type": "string"},
                        "public": {"type": "boolean"},
                    },
                    "additionalProperties": False,
                },
                "output_schema": {
                    "type": "object",
                    "required": ["updated"],
                    "properties": {"updated": {"type": "boolean"}},
                    "additionalProperties": False,
                },
            },
        ],
        "views": [
            {
                "view_id": "pkd_catalog",
                "view_urn": "urn:urifront:fabless:view:pkd-catalog:v1",
                "component_urn": "urn:urifront:fabless:component:catalog-tree:v1",
                "style_urn": "urn:urifront:fabless:style:default:v1",
                "states": ["loading", "ready", "empty", "error"],
                "allowed_adapters": ["catalog_query", "visibility_update"],
                "organization_scoped": True,
                "cache_policy": "org_scoped_read_only",
            }
        ],
    }


def _read_fixture(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "view_id": "monthly_report",
        "adapter_id": "report_read",
        "state": "ready",
        "locale": "pl",
        "theme": "white",
        "actor_org_id": "org-alpha",
        "resource_org_id": "org-alpha",
        "cache_org_id": "org-alpha",
        "cache_hit": True,
        "input_payload": {"month": "2026-12"},
        "output_payload": {"invoice_count": 14, "currency": "PLN"},
        "events": [{"event_type": "view.rendered", "adapter_id": "report_read"}],
    }
    base.update(overrides)
    return base


def _assert_hold_flags(receipt: dict[str, Any]) -> None:
    assert receipt["execution_authority"] is False
    assert receipt["acceptance_granted"] is False
    assert receipt["production_gate"] == "HOLD"


def test_fakturapp2_states_locales_themes_and_command():
    manifest = _fakturapp2_manifest()
    summary = validate_frontend_manifest(manifest)
    assert summary["schema"] == FRONTEND_CONTRACT_SCHEMA
    assert summary["valid"] is True
    assert summary["locales"] == ("pl", "de", "en")
    assert summary["themes"] == ("dark", "white", "warm")
    assert summary["adapter_count"] == 2
    assert summary["view_count"] == 1
    assert summary["manifest_digest"].startswith("sha256:")
    _assert_hold_flags(summary)

    for state in ("loading", "ready", "empty", "error"):
        payload = {"invoice_count": 14, "currency": "PLN"} if state == "ready" else None
        result = verify_frontend_fixture(manifest, _read_fixture(state=state, output_payload=payload))
        assert result["schema"] == FRONTEND_FIXTURE_RESULT_SCHEMA
        assert result["status"] == "verified"
        assert result["valid"] is True
        _assert_hold_flags(result)

    for locale, theme in zip(("pl", "de", "en"), ("dark", "white", "warm"), strict=True):
        result = verify_frontend_fixture(manifest, _read_fixture(locale=locale, theme=theme))
        assert result["status"] == "verified"
        assert result["locale"] == locale
        assert result["theme"] == theme

    cmd_result = verify_frontend_fixture(
        manifest,
        _read_fixture(
            adapter_id="export_draft",
            cache_org_id=None,
            cache_hit=False,
            idempotency_key="req-2026-12-001",
            input_payload={"month": "2026-12", "format": "pdf"},
            output_payload={"draft_id": "draft-1"},
            events=[{"event_type": "command.queued", "adapter_id": "export_draft"}],
        ),
    )
    assert cmd_result["status"] == "verified"
    assert cmd_result["operation_kind"] == "command"
    _assert_hold_flags(cmd_result)


def test_fabless_pilot_manifest_and_deterministic_digests():
    manifest = _fabless_manifest()
    first_summary = validate_frontend_manifest(manifest)
    second_summary = validate_frontend_manifest(copy.deepcopy(manifest))
    assert first_summary == second_summary
    _assert_hold_flags(first_summary)

    read_fx = {
        "view_id": "pkd_catalog",
        "adapter_id": "catalog_query",
        "state": "ready",
        "locale": "en",
        "theme": "dark",
        "actor_org_id": "org-fab-1",
        "resource_org_id": "org-fab-1",
        "input_payload": {"projection": "pkd"},
        "output_payload": {"offer_count": 7},
        "events": [{"event_type": "projection.loaded", "adapter_id": "catalog_query"}],
    }
    first = verify_frontend_fixture(manifest, read_fx)
    second = verify_frontend_fixture(manifest, copy.deepcopy(read_fx))
    assert first["status"] == "verified"
    assert first["fixture_digest"] == second["fixture_digest"]
    _assert_hold_flags(first)

    cmd_fx = {
        "view_id": "pkd_catalog",
        "adapter_id": "visibility_update",
        "state": "ready",
        "locale": "de",
        "theme": "warm",
        "actor_org_id": "org-fab-1",
        "resource_org_id": "org-fab-1",
        "idempotency_key": "vis-001",
        "input_payload": {"profile_id": "prof-1", "public": False},
        "output_payload": {"updated": True},
        "events": [{"event_type": "visibility.changed", "adapter_id": "visibility_update"}],
    }
    cmd_res = verify_frontend_fixture(manifest, cmd_fx)
    assert cmd_res["status"] == "verified"
    assert cmd_res["operation_kind"] == "command"
    _assert_hold_flags(cmd_res)


@pytest.mark.parametrize(
    ("mutator", "expected_code"),
    [
        (lambda m: m.__setitem__("execution_authority", True), "authority_violation"),
        (lambda m: m.__setitem__("acceptance_granted", True), "authority_violation"),
        (lambda m: m.__setitem__("api_key", "placeholder"), "credential_forbidden"),
        (lambda m: m.__setitem__("authorization", "placeholder"), "credential_forbidden"),
        (lambda m: m.__setitem__("access-token", "placeholder"), "credential_forbidden"),
        (lambda m: m.__setitem__("endpoint", "https://evil.example/rpc"), "arbitrary_endpoint_forbidden"),
        (lambda m: m.__setitem__("notes", "<script>alert(1)</script>"), "inline_code_forbidden"),
        (lambda m: m.__setitem__("notes", "javascript:void(0)"), "inline_code_forbidden"),
        (
            lambda m: m["adapters"][0].__setitem__("logic_urn", m["adapters"][0]["inputs_urn"]),
            "non_distinct_urns",
        ),
        (lambda m: m["views"][0].__setitem__("states", ["loading", "ready", "empty"]), "invalid_view_states"),
        (
            lambda m: m["adapters"][1].__setitem__("idempotency_key_required", False),
            "command_requires_idempotency",
        ),
        (lambda m: m.__setitem__("render_mode", "svg_image"), "svg_image_interactive_forbidden"),
        (lambda m: m["views"][0].__setitem__("organization_scoped", False), "organization_scope_required"),
        (lambda m: m["views"][0].__setitem__("cache_policy", "global_shared"), "invalid_cache_policy"),
    ],
)
def test_manifest_rejects_unsafe_or_incomplete_contracts(mutator, expected_code):
    manifest = _fakturapp2_manifest()
    mutator(manifest)
    with pytest.raises(Incompatible) as exc_info:
        validate_frontend_manifest(manifest)
    assert exc_info.value.code == expected_code


def test_svg_image_allows_read_only_adapters():
    manifest = _fakturapp2_manifest(render_mode="svg_image")
    manifest["views"][0]["allowed_adapters"] = ["report_read"]
    summary = validate_frontend_manifest(manifest)
    assert summary["valid"] is True
    assert summary["render_mode"] == "svg_image"


def test_fixture_rejects_production_classification():
    with pytest.raises(PermissionError):
        verify_frontend_fixture(_fakturapp2_manifest(), _read_fixture(), data_classification="production")


@pytest.mark.parametrize(
    ("overrides", "expected_reason"),
    [
        ({"resource_org_id": "org-beta"}, "org_isolation_violation"),
        ({"cache_org_id": "org-beta"}, "cache_org_leak"),
        (
            {
                "adapter_id": "export_draft",
                "cache_org_id": None,
                "cache_hit": False,
                "input_payload": {"month": "2026-12", "format": "pdf"},
                "output_payload": {"draft_id": "d-1"},
                "events": [{"event_type": "command.queued", "adapter_id": "export_draft"}],
            },
            "missing_idempotency_key",
        ),
        (
            {
                "adapter_id": "export_draft",
                "cache_org_id": None,
                "cache_hit": True,
                "idempotency_key": "req-1",
                "input_payload": {"month": "2026-12", "format": "pdf"},
                "output_payload": {"draft_id": "d-1"},
                "events": [{"event_type": "command.queued", "adapter_id": "export_draft"}],
            },
            "command_cache_forbidden",
        ),
        ({"adapter_id": "undeclared_adapter"}, "unauthorized_adapter"),
        (
            {"events": [{"event_type": "auth.dump", "adapter_id": "report_read", "token": "placeholder"}]},
            "credential_forbidden",
        ),
        ({"input_payload": {"month": "2026-12", "password": "placeholder"}}, "credential_forbidden"),
        ({"input_payload": {"month": 202612}}, "invalid_input"),
        ({"output_payload": {"invoice_count": -1, "currency": "PLN"}}, "invalid_output"),
        ({"locale": "fr"}, "unsupported_locale"),
        ({"theme": "neon"}, "unsupported_theme"),
        ({"cache_hit": "yes"}, "invalid_cache_hit"),
    ],
)
def test_fixture_negative_and_security_cases(overrides, expected_reason):
    result = verify_frontend_fixture(_fakturapp2_manifest(), _read_fixture(**overrides))
    assert result["schema"] == FRONTEND_FIXTURE_RESULT_SCHEMA
    assert result["status"] == "rejected"
    assert result["valid"] is False
    assert result["reason"] == expected_reason
    _assert_hold_flags(result)


def test_fixture_rejects_cache_hit_when_policy_none():
    manifest = _fakturapp2_manifest(cache_policy="none")
    result = verify_frontend_fixture(manifest, _read_fixture(cache_hit=True))
    assert result["status"] == "rejected"
    assert result["reason"] == "cache_disabled"
    _assert_hold_flags(result)
