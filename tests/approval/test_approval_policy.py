# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Who must wait for approval before an upload becomes permanent."""

import pytest
from pydantic import ValidationError

from openviking.approval.policy import ApprovalKind, requires_approval
from openviking.config.account_config import AccountApprovalConfig, AccountConfig
from openviking.server.identity import RequestContext, Role
from openviking_cli.session.user_id import UserIdentifier


def _ctx(role: str, user_id: str = "alice") -> RequestContext:
    return RequestContext(user=UserIdentifier("acct", user_id), role=role)


def _policy(**overrides) -> AccountApprovalConfig:
    return AccountApprovalConfig(enabled=True, **overrides)


def test_defaults_match_the_spec():
    policy = AccountApprovalConfig()
    assert policy.enabled is False
    assert policy.scope == "non_admin"
    assert policy.exempt_users == []
    assert policy.gated_kinds == ["resource", "skill"]
    assert policy.watch_refresh == "auto"
    assert policy.allow_self_approval is False
    assert policy.ttl_days == 7
    assert policy.max_pending_bytes == 5 * 1024**3


def test_account_config_accepts_the_section():
    config = AccountConfig.model_validate({"approval": {"enabled": True, "ttl_days": 3}})
    assert config.approval is not None
    assert config.approval.ttl_days == 3


@pytest.mark.parametrize(
    "patch",
    [
        {"ttl_days": 0},
        {"ttl_days": 91},
        {"max_pending_bytes": 0},
        {"scope": "everyone"},
        {"watch_refresh": "never"},
        {"gated_kinds": ["memory"]},
        {"exempt_users": ["bad id with spaces"]},
        {"exempt_users": [f"user{i}" for i in range(1001)]},
    ],
)
def test_invalid_settings_are_rejected(patch):
    with pytest.raises(ValidationError):
        AccountApprovalConfig(**patch)


def test_exempt_users_are_deduplicated_and_sorted():
    assert AccountApprovalConfig(exempt_users=["bob", "alice", "bob"]).exempt_users == [
        "alice",
        "bob",
    ]


def test_missing_or_disabled_policy_never_gates():
    assert requires_approval(None, _ctx(Role.USER), ApprovalKind.RESOURCE) is False
    disabled = AccountApprovalConfig(enabled=False)
    assert requires_approval(disabled, _ctx(Role.USER), ApprovalKind.RESOURCE) is False


@pytest.mark.parametrize(
    ("role", "expected"),
    [(Role.USER, True), (Role.ADMIN, False), (Role.ROOT, False)],
)
def test_non_admin_scope_gates_only_users(role, expected):
    assert requires_approval(_policy(), _ctx(role), ApprovalKind.RESOURCE) is expected


@pytest.mark.parametrize(
    ("role", "expected"),
    [(Role.USER, True), (Role.ADMIN, True), (Role.ROOT, False)],
)
def test_all_scope_gates_admins_but_never_root(role, expected):
    policy = _policy(scope="all")
    assert requires_approval(policy, _ctx(role), ApprovalKind.RESOURCE) is expected


def test_exempt_user_bypasses_the_gate():
    policy = _policy(exempt_users=["alice"])
    assert requires_approval(policy, _ctx(Role.USER, "alice"), ApprovalKind.RESOURCE) is False
    assert requires_approval(policy, _ctx(Role.USER, "bob"), ApprovalKind.RESOURCE) is True


def test_only_gated_kinds_wait():
    policy = _policy(gated_kinds=["skill"])
    assert requires_approval(policy, _ctx(Role.USER), ApprovalKind.RESOURCE) is False
    assert requires_approval(policy, _ctx(Role.USER), ApprovalKind.SKILL) is True


def test_watch_refresh_passes_unless_policy_gates_it():
    assert (
        requires_approval(_policy(), _ctx(Role.USER), ApprovalKind.RESOURCE, watch_refresh=True)
        is False
    )
    gated = _policy(watch_refresh="gate")
    assert (
        requires_approval(gated, _ctx(Role.USER), ApprovalKind.RESOURCE, watch_refresh=True) is True
    )


def test_runtime_patch_surface_accepts_policy_and_rejects_unknown_keys():
    from openviking.config.validate import ConfigPatchError, validate_patch

    validate_patch(AccountConfig, {"approval": {"enabled": True, "exempt_users": ["alice"]}})
    with pytest.raises(ConfigPatchError):
        validate_patch(AccountConfig, {"approval": {"bogus": 1}})
