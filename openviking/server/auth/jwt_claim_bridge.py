# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Gateway JWT claim bridge for api_key mode.

A trusted gateway in front of the server verifies a JWT and forwards it. On the
configured paths, the server reads the account and user claims from that JWT
WITHOUT checking its signature, then authenticates the matching registered
user. This is safe only while the server is reachable solely through that
gateway; see docs for the deployment requirements.
"""

from __future__ import annotations

import base64
import binascii
import json
import math
import time
from typing import Any, List, Literal, Optional

from fastapi import Request
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from openviking.core.identifiers import validate_account_id, validate_user_id
from openviking_cli.exceptions import UnauthenticatedError
from openviking_cli.utils import get_logger

logger = get_logger(__name__)


class ClaimMapping(BaseModel):
    """Take one identifier from exactly one JWT claim; no fallbacks or rewrites."""

    model_config = ConfigDict(extra="forbid")

    source: Literal["claim"] = "claim"
    claim: str
    normalize: Optional[Literal["lowercase"]] = None

    @field_validator("claim")
    @classmethod
    def validate_claim(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("claim must name a JWT claim")
        return value.strip()


class BridgeIdentityConfig(BaseModel):
    """Claims that carry the account and user; the role is always USER."""

    model_config = ConfigDict(extra="forbid")

    account_id: ClaimMapping
    user_id: ClaimMapping = Field(default_factory=lambda: ClaimMapping(claim="sub"))


class JwtClaimBridgeConfig(BaseModel):
    """``server.jwt_claim_bridge``: map gateway-verified JWT claims to users."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    token_header: str = "Authorization"
    token_prefix: str = "Bearer "
    # Request paths (and their sub-paths) where JWT claims are accepted.
    paths: List[str] = Field(default_factory=lambda: ["/mcp"])
    identity: Optional[BridgeIdentityConfig] = None

    @field_validator("paths")
    @classmethod
    def validate_paths(cls, value: List[str]) -> List[str]:
        if not value or any(not p.startswith("/") for p in value):
            raise ValueError("paths must be a non-empty list of paths starting with '/'")
        return [p.rstrip("/") or "/" for p in value]

    @field_validator("token_header")
    @classmethod
    def validate_token_header(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("token_header must not be empty")
        return value.strip()

    @model_validator(mode="after")
    def require_identity_when_enabled(self) -> "JwtClaimBridgeConfig":
        if self.enabled and self.identity is None:
            raise ValueError("identity.account_id must name the claim that carries the account")
        return self


def _route_path(request: Request) -> str:
    """The path the router matches: scope["path"] without any root_path prefix.

    request.url is not used because it also folds in the Host header.
    """
    path = request.scope.get("path", "")
    root_path = request.scope.get("root_path", "")
    if root_path and path.startswith(root_path):
        return path[len(root_path) :] or "/"
    return path


def _path_matches(path: str, prefixes: List[str]) -> bool:
    return any(
        prefix == "/" or path == prefix or path.startswith(prefix + "/") for prefix in prefixes
    )


def _decode_segment(segment: str) -> Optional[Any]:
    try:
        raw = base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4))
        return json.loads(raw)
    except (binascii.Error, ValueError):
        return None


def _extract_token(request: Request, bridge: JwtClaimBridgeConfig) -> Optional[str]:
    values = request.headers.getlist(bridge.token_header)
    if not values:
        return None
    if len(values) > 1:
        # A gateway that appends instead of replacing would let a client-sent copy win.
        raise UnauthenticatedError(f"Multiple {bridge.token_header} headers")
    value = values[0]
    prefix = bridge.token_prefix
    if prefix:
        if not value.startswith(prefix):
            return None
        value = value[len(prefix) :]
    return value.strip() or None


def _decode_jwt_claims(token: str) -> Optional[dict[str, Any]]:
    """Return the payload of a JWT-shaped token, or None if it is not a JWT.

    OpenViking API keys also have three dot-separated segments, but their
    first segment decodes to an account id, never to a JSON object.
    """
    parts = token.split(".")
    if len(parts) != 3:
        return None
    header = _decode_segment(parts[0])
    if not isinstance(header, dict):
        return None
    alg = header.get("alg")
    if not isinstance(alg, str) or not alg or alg.lower() == "none":
        raise UnauthenticatedError("JWT header must name a signing alg")
    claims = _decode_segment(parts[1])
    if not isinstance(claims, dict):
        raise UnauthenticatedError("JWT payload is not a JSON object")
    return claims


def _check_expiry(claims: dict[str, Any]) -> None:
    exp = claims.get("exp")
    if isinstance(exp, bool) or not isinstance(exp, (int, float)) or not math.isfinite(exp):
        raise UnauthenticatedError("JWT must carry a numeric exp claim")
    if exp <= time.time():
        raise UnauthenticatedError("JWT has expired")


def _claim_value(claims: dict[str, Any], mapping: ClaimMapping, name: str) -> str:
    value = claims.get(mapping.claim)
    if not isinstance(value, str) or not value:
        raise UnauthenticatedError(f"JWT does not carry a string claim mapped to {name}")
    return value.lower() if mapping.normalize == "lowercase" else value


def _map_identity(claims: dict[str, Any], identity: BridgeIdentityConfig) -> tuple[str, str]:
    account_id = _claim_value(claims, identity.account_id, "account_id")
    user_id = _claim_value(claims, identity.user_id, "user_id")
    # Reject rather than rewrite: rewriting could merge distinct users or accounts.
    error = validate_account_id(account_id) or validate_user_id(user_id)
    if error:
        raise UnauthenticatedError(f"JWT identity claims are invalid: {error}")
    return account_id, user_id


def resolve_bridge_claims(
    request: Request, bridge: Optional[JwtClaimBridgeConfig]
) -> Optional[tuple[str, str]]:
    """Return ``(account_id, user_id)`` from a bridged JWT, or None to fall through.

    None means the bridge does not apply (disabled, other path, no header, or
    the bearer is not a JWT). A JWT that applies but is unusable raises
    UnauthenticatedError; callers must not fall back to API-key auth then.
    """
    if bridge is None or not bridge.enabled or bridge.identity is None:
        return None
    if not _path_matches(_route_path(request), bridge.paths):
        return None
    token = _extract_token(request, bridge)
    if token is None:
        return None
    claims = _decode_jwt_claims(token)
    if claims is None:
        return None
    _check_expiry(claims)
    account_id, user_id = _map_identity(claims, bridge.identity)
    logger.debug("JWT claim bridge identity mapped", extra={"account_id": account_id})
    return account_id, user_id
