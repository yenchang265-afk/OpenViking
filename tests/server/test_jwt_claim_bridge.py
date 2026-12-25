# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Tests for the gateway JWT claim bridge in api_key mode."""

from __future__ import annotations

import base64
import json
import time
from types import SimpleNamespace
from typing import Any, Optional

import pytest
import pytest_asyncio
from fastapi import FastAPI
from pydantic import ValidationError
from starlette.requests import Request

from openviking.server.auth import _build_request_context, resolve_identity
from openviking.server.auth.jwt_claim_bridge import (
    JwtClaimBridgeConfig,
    resolve_bridge_claims,
)
from openviking.server.config import ServerConfig, validate_server_config
from openviking.server.identity import Role
from openviking.server.store_assembly import build_api_key_manager
from openviking_cli.exceptions import UnauthenticatedError
from tests.server.account_store_fakes import InMemoryAGFS

_ROOT_KEY = "configured-root-key-1234567890abcd"


def _segment(data: Any) -> str:
    raw = json.dumps(data).encode() if not isinstance(data, bytes) else data
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _jwt(claims: dict[str, Any], header: Optional[dict[str, Any]] = None) -> str:
    header = header or {"alg": "RS256", "typ": "JWT"}
    return f"{_segment(header)}.{_segment(claims)}.signature-not-checked"


def _claims(**overrides: Any) -> dict[str, Any]:
    claims: dict[str, Any] = {
        "tenant_id": "tenant-a",
        "sub": "alice",
        "exp": int(time.time()) + 300,
    }
    claims.update(overrides)
    return {k: v for k, v in claims.items() if v is not None}


def _bridge(**overrides: Any) -> JwtClaimBridgeConfig:
    data: dict[str, Any] = {
        "enabled": True,
        "paths": ["/mcp"],
        "identity": {
            "account_id": {"source": "claim", "claim": "tenant_id"},
            "user_id": {"source": "claim", "claim": "sub"},
        },
    }
    data.update(overrides)
    return JwtClaimBridgeConfig.model_validate(data)


def _request(
    *,
    bridge: Optional[JwtClaimBridgeConfig],
    api_key_manager=None,
    path: str = "/mcp",
    headers: Optional[dict[str, str]] = None,
    extra_headers: Optional[list[tuple[str, str]]] = None,
    root_path: str = "",
) -> Request:
    from openviking.server.auth.plugins import ApiKeyAuthPlugin
    from openviking.server.auth.registry import get_registry

    app = FastAPI()
    app.state.config = ServerConfig(
        auth_mode="api_key", root_api_key=_ROOT_KEY, jwt_claim_bridge=bridge
    )
    app.state.api_key_manager = api_key_manager
    registry = get_registry()
    if registry.get("api_key") is None:
        registry.register(ApiKeyAuthPlugin)
    app.state.auth_plugin = registry.get("api_key")()
    pairs = list((headers or {}).items()) + list(extra_headers or [])
    raw_headers = [(k.lower().encode(), v.encode()) for k, v in pairs]
    scope = {
        "type": "http",
        "path": path,
        "root_path": root_path,
        "query_string": b"",
        "headers": raw_headers,
        "app": app,
    }
    return Request(scope)


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _resolve(request: Request):
    return await resolve_identity(
        request,
        x_api_key=request.headers.get("x-api-key"),
        authorization=request.headers.get("authorization"),
        x_openviking_account=None,
        x_openviking_user=None,
    )


@pytest_asyncio.fixture
async def manager():
    mgr = build_api_key_manager(_ROOT_KEY, SimpleNamespace(agfs=InMemoryAGFS()))
    await mgr.load()
    try:
        await mgr.create_account("tenant-a", "owner")
        await mgr.register_user("tenant-a", "alice")
        yield mgr
    finally:
        await mgr.close()


# ---- config ----


class TestBridgeConfig:
    def test_disabled_by_default(self):
        assert ServerConfig().jwt_claim_bridge is None
        assert JwtClaimBridgeConfig().enabled is False

    def test_enabled_requires_identity(self):
        with pytest.raises(ValidationError, match="account_id"):
            JwtClaimBridgeConfig.model_validate({"enabled": True})

    @pytest.mark.parametrize(
        "account_mapping",
        [
            None,  # omitted
            {},
            {"mode": "team"},
            {"source": "fixed"},
            {"source": "fixed", "value": "default"},
            {"source": "claim"},
            {"source": "claim", "claim": "  "},
            {"source": "composite", "parts": [{"source": "claim", "claim": "tenant"}]},
        ],
    )
    def test_account_mapping_must_name_one_claim(self, account_mapping):
        identity: dict[str, Any] = {"user_id": {"source": "claim", "claim": "sub"}}
        if account_mapping is not None:
            identity["account_id"] = account_mapping
        with pytest.raises(ValidationError):
            _bridge(identity=identity)

    @pytest.mark.parametrize(
        "extra",
        [
            {"fallback": "default"},
            {"regex": "^([^@]+)@acme\\.com$"},
            {"mapping": {"a": "b"}},
            {"prefix": "ext-"},
            {"claims": ["sub", "email"]},
            {"normalize": "trim"},
        ],
    )
    @pytest.mark.parametrize("field", ["account_id", "user_id"])
    def test_loose_mapping_options_are_rejected(self, field, extra):
        identity = {
            "account_id": {"source": "claim", "claim": "tenant_id"},
            "user_id": {"source": "claim", "claim": "sub"},
        }
        identity[field] = {**identity[field], **extra}
        with pytest.raises(ValidationError):
            _bridge(identity=identity)

    def test_user_claim_defaults_to_sub(self):
        bridge = _bridge(identity={"account_id": {"claim": "tenant_id"}})
        assert bridge.identity.user_id.claim == "sub"

    def test_unknown_bridge_field_is_rejected(self):
        with pytest.raises(ValidationError):
            _bridge(gateway_secret_env="X")

    @pytest.mark.parametrize("paths", [[], ["mcp"], [""]])
    def test_paths_must_be_absolute_and_non_empty(self, paths):
        with pytest.raises(ValidationError, match="paths"):
            _bridge(paths=paths)

    def test_bridge_outside_api_key_mode_stops_startup(self):
        config = ServerConfig(
            auth_mode="trusted", root_api_key=_ROOT_KEY, jwt_claim_bridge=_bridge()
        )
        with pytest.raises(SystemExit):
            validate_server_config(config)

    def test_bridge_in_api_key_mode_starts(self):
        config = ServerConfig(
            auth_mode="api_key", root_api_key=_ROOT_KEY, jwt_claim_bridge=_bridge()
        )
        validate_server_config(config)


# ---- claim extraction ----


class TestResolveBridgeClaims:
    def _run(self, token: Optional[str], *, path: str = "/mcp", bridge=None, headers=None):
        bridge = bridge or _bridge()
        request = _request(
            bridge=bridge, path=path, headers=headers if headers is not None else _bearer(token)
        )
        return resolve_bridge_claims(request, bridge)

    def test_maps_account_and_user(self):
        assert self._run(_jwt(_claims())) == ("tenant-a", "alice")

    def test_matches_subpaths(self):
        assert self._run(_jwt(_claims()), path="/mcp/") == ("tenant-a", "alice")

    def test_other_path_is_ignored(self):
        assert self._run(_jwt(_claims()), path="/api/v1/fs/ls") is None

    def test_similar_prefix_is_ignored(self):
        assert self._run(_jwt(_claims()), path="/mcpx") is None

    def test_crafted_host_header_does_not_move_the_path(self):
        headers = {**_bearer(_jwt(_claims())), "Host": "x/mcp#"}
        assert self._run(None, path="/api/v1/fs/ls", headers=headers) is None

    def test_root_path_is_stripped_before_matching(self):
        bridge = _bridge()
        request = _request(
            bridge=bridge, path="/ov/mcp", root_path="/ov", headers=_bearer(_jwt(_claims()))
        )
        assert resolve_bridge_claims(request, bridge) == ("tenant-a", "alice")

    def test_duplicate_token_headers_are_rejected(self):
        bridge = _bridge(token_header="X-User-Token", token_prefix="")
        request = _request(
            bridge=bridge,
            extra_headers=[
                ("X-User-Token", _jwt(_claims(sub="victim"))),
                ("X-User-Token", _jwt(_claims())),
            ],
        )
        with pytest.raises(UnauthenticatedError, match="Multiple"):
            resolve_bridge_claims(request, bridge)

    def test_oauth_access_token_is_ignored(self):
        assert self._run("ovat_" + "a" * 43) is None

    @pytest.mark.parametrize("exp", [float("nan"), float("inf"), "9999999999", True])
    def test_non_finite_or_non_numeric_exp_is_rejected(self, exp):
        with pytest.raises(UnauthenticatedError, match="exp"):
            self._run(_jwt(_claims(exp=exp)))

    @pytest.mark.parametrize("value", [True, 123, ["tenant-a"], {"id": "tenant-a"}, ""])
    def test_non_string_account_claim_is_rejected(self, value):
        with pytest.raises(UnauthenticatedError, match="account_id"):
            self._run(_jwt(_claims(tenant_id=value)))

    def test_disabled_bridge_is_ignored(self):
        assert self._run(_jwt(_claims()), bridge=_bridge(enabled=False)) is None

    def test_missing_header_is_ignored(self):
        assert self._run(None, headers={}) is None

    def test_other_auth_scheme_is_ignored(self):
        token = _jwt(_claims())
        assert self._run(None, headers={"Authorization": f"Basic {token}"}) is None

    def test_openviking_api_key_is_ignored(self):
        # OpenViking keys are also three dot-separated segments.
        ov_key = f"{_segment(b'tenant-a')}.{_segment(b'alice')}.{'a' * 64}"
        assert self._run(ov_key) is None

    def test_custom_header_without_prefix(self):
        bridge = _bridge(token_header="X-User-Token", token_prefix="")
        token = _jwt(_claims())
        assert self._run(None, bridge=bridge, headers={"X-User-Token": token}) == (
            "tenant-a",
            "alice",
        )

    def test_expired_token_is_rejected(self):
        with pytest.raises(UnauthenticatedError, match="expired"):
            self._run(_jwt(_claims(exp=int(time.time()) - 60)))

    def test_token_without_exp_is_rejected(self):
        claims = _claims()
        claims.pop("exp")
        with pytest.raises(UnauthenticatedError, match="exp"):
            self._run(_jwt(claims))

    def test_malformed_payload_is_rejected(self):
        token = f"{_segment({'alg': 'RS256'})}.!!!not-base64!!!.sig"
        with pytest.raises(UnauthenticatedError):
            self._run(token)

    def test_alg_none_is_rejected(self):
        with pytest.raises(UnauthenticatedError, match="alg"):
            self._run(_jwt(_claims(), header={"alg": "none"}))

    def test_missing_account_claim_is_rejected(self):
        with pytest.raises(UnauthenticatedError, match="account_id"):
            self._run(_jwt(_claims(tenant_id=None)))

    def test_missing_user_claim_is_rejected(self):
        with pytest.raises(UnauthenticatedError, match="user_id"):
            self._run(_jwt(_claims(sub=None)))

    def test_invalid_identifier_is_rejected_not_rewritten(self):
        with pytest.raises(UnauthenticatedError):
            self._run(_jwt(_claims(sub="alice/../bob")))

    def test_normalize_lowercase(self):
        bridge = _bridge(
            identity={
                "account_id": {"source": "claim", "claim": "tenant_id"},
                "user_id": {"source": "claim", "claim": "sub", "normalize": "lowercase"},
            }
        )
        assert self._run(_jwt(_claims(sub="Alice")), bridge=bridge) == ("tenant-a", "alice")


# ---- resolve_identity integration ----


class TestResolveIdentityWithBridge:
    async def test_registered_user_authenticates(self, manager):
        request = _request(
            bridge=_bridge(), api_key_manager=manager, headers=_bearer(_jwt(_claims()))
        )
        identity = await _resolve(request)
        assert (identity.role, identity.account_id, identity.user_id) == (
            Role.USER,
            "tenant-a",
            "alice",
        )
        assert identity.from_oauth is True
        assert identity.from_jwt_claims is True

    async def test_custom_header_without_api_key(self, manager):
        bridge = _bridge(token_header="X-User-Token", token_prefix="")
        request = _request(
            bridge=bridge, api_key_manager=manager, headers={"X-User-Token": _jwt(_claims())}
        )
        identity = await _resolve(request)
        assert identity.user_id == "alice"

    async def test_unregistered_user_is_rejected(self, manager):
        request = _request(
            bridge=_bridge(), api_key_manager=manager, headers=_bearer(_jwt(_claims(sub="mallory")))
        )
        with pytest.raises(UnauthenticatedError, match="not registered"):
            await _resolve(request)

    async def test_unknown_account_is_rejected(self, manager):
        request = _request(
            bridge=_bridge(),
            api_key_manager=manager,
            headers=_bearer(_jwt(_claims(tenant_id="tenant-z"))),
        )
        with pytest.raises(UnauthenticatedError):
            await _resolve(request)

    async def test_admin_is_capped_to_user(self, manager):
        request = _request(
            bridge=_bridge(), api_key_manager=manager, headers=_bearer(_jwt(_claims(sub="owner")))
        )
        identity = await _resolve(request)
        assert identity.role == Role.USER

    async def test_user_being_deleted_is_rejected(self, manager):
        await manager.begin_deletion(
            "tenant-a",
            "alice",
            task_id="delete-alice",
            owner_account_id="_system",
            owner_user_id="root",
        )
        request = _request(
            bridge=_bridge(), api_key_manager=manager, headers=_bearer(_jwt(_claims()))
        )
        with pytest.raises(UnauthenticatedError):
            await _resolve(request)

    async def test_unusable_jwt_does_not_fall_back_to_api_key(self, manager):
        key = await manager.register_user("tenant-a", "bob")
        expired = _jwt(_claims(exp=int(time.time()) - 60))
        request = _request(
            bridge=_bridge(),
            api_key_manager=manager,
            headers={**_bearer(expired), "X-API-Key": key},
        )
        with pytest.raises(UnauthenticatedError, match="expired"):
            await _resolve(request)

    async def test_jwt_takes_precedence_over_api_key(self, manager):
        key = await manager.register_user("tenant-a", "bob")
        request = _request(
            bridge=_bridge(),
            api_key_manager=manager,
            headers={**_bearer(_jwt(_claims())), "X-API-Key": key},
        )
        identity = await _resolve(request)
        assert identity.user_id == "alice"

    async def test_identity_assertion_headers_are_removed(self, manager):
        request = _request(
            bridge=_bridge(),
            api_key_manager=manager,
            headers={**_bearer(_jwt(_claims())), "X-OpenViking-User": "owner"},
        )
        identity = await resolve_identity(
            request,
            x_api_key=None,
            authorization=request.headers.get("authorization"),
            x_openviking_account=None,
            x_openviking_user="owner",
        )
        assert identity.user_id == "alice"
        assert b"x-openviking-user" not in {k for k, _ in request.scope["headers"]}

    async def test_groups_come_from_the_account_store(self, manager):
        await manager.create_group("tenant-a", "editors")
        await manager.add_group_members("tenant-a", "editors", ["alice"])
        token = _jwt(_claims())
        request = _request(bridge=_bridge(), api_key_manager=manager, headers=_bearer(token))
        identity = await _resolve(request)
        ctx = await _build_request_context(request, identity, api_key=token)
        assert "editors" in ctx.group_ids

    async def test_jwt_on_other_path_is_not_accepted(self, manager):
        request = _request(
            bridge=_bridge(),
            api_key_manager=manager,
            path="/api/v1/fs/ls",
            headers=_bearer(_jwt(_claims())),
        )
        with pytest.raises(UnauthenticatedError):
            await _resolve(request)

    async def test_jwt_without_bridge_is_not_accepted(self, manager):
        request = _request(bridge=None, api_key_manager=manager, headers=_bearer(_jwt(_claims())))
        with pytest.raises(UnauthenticatedError):
            await _resolve(request)

    async def test_api_key_still_works_on_bridge_path(self, manager):
        key = await manager.register_user("tenant-a", "bob")
        request = _request(bridge=_bridge(), api_key_manager=manager, headers=_bearer(key))
        identity = await _resolve(request)
        assert identity.user_id == "bob"
        assert identity.from_jwt_claims is False

    async def test_request_context_drops_the_token(self, manager):
        token = _jwt(_claims())
        request = _request(bridge=_bridge(), api_key_manager=manager, headers=_bearer(token))
        identity = await _resolve(request)
        ctx = await _build_request_context(request, identity, api_key=token)
        assert ctx.api_key is None
        assert ctx.from_oauth is True
        assert ctx.user.user_id == "alice"


# ---- MCP endpoint end to end ----


async def _echo_ctx_app(scope, receive, send):
    from openviking.server.mcp_endpoint import _get_ctx

    ctx = _get_ctx()
    body = json.dumps(
        {
            "role": str(ctx.role),
            "account_id": ctx.user.account_id,
            "user_id": ctx.user.user_id,
            "has_api_key": ctx.api_key is not None,
        }
    ).encode()
    await send(
        {
            "type": "http.response.start",
            "status": 200,
            "headers": [(b"content-type", b"application/json")],
        }
    )
    await send({"type": "http.response.body", "body": body})


def _mcp_app(manager) -> FastAPI:
    from starlette.routing import Route

    from openviking.server.mcp_endpoint import _IdentityASGIMiddleware

    app = _request(bridge=_bridge(), api_key_manager=manager).app
    app.routes.append(
        Route("/mcp", endpoint=_IdentityASGIMiddleware(_echo_ctx_app), methods=["POST"])
    )
    return app


async def _post_mcp(app: FastAPI, headers: dict[str, str]):
    import httpx

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://ov.test") as client:
        return await client.post(
            "/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "ping"}, headers=headers
        )


class TestMcpEndpointWithBridge:
    async def test_jwt_reaches_tool_as_registered_user(self, manager):
        resp = await _post_mcp(_mcp_app(manager), _bearer(_jwt(_claims())))
        assert resp.status_code == 200
        assert resp.json() == {
            "role": "user",
            "account_id": "tenant-a",
            "user_id": "alice",
            "has_api_key": False,
        }

    async def test_unregistered_user_gets_401(self, manager):
        resp = await _post_mcp(_mcp_app(manager), _bearer(_jwt(_claims(sub="mallory"))))
        assert resp.status_code == 401

    async def test_expired_jwt_gets_401(self, manager):
        resp = await _post_mcp(_mcp_app(manager), _bearer(_jwt(_claims(exp=int(time.time()) - 1))))
        assert resp.status_code == 401

    async def test_root_key_is_still_rejected_on_mcp(self, manager):
        resp = await _post_mcp(_mcp_app(manager), _bearer(_ROOT_KEY))
        assert resp.status_code == 403

    async def test_user_api_key_keeps_working(self, manager):
        key = await manager.register_user("tenant-a", "bob")
        resp = await _post_mcp(_mcp_app(manager), _bearer(key))
        assert resp.status_code == 200
        assert resp.json()["user_id"] == "bob"
        assert resp.json()["has_api_key"] is True
