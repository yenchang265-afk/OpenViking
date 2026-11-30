# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Direct writes that would bypass the approval queue."""

from types import SimpleNamespace

import pytest

from openviking.approval import guard
from openviking.approval.errors import ApprovalRequiredError
from openviking.approval.guard import (
    ensure_transfer_not_gated,
    ensure_writes_not_gated,
    gated_kind_for_uri,
)
from openviking.approval.policy import ApprovalKind
from openviking.config.account_config import AccountApprovalConfig
from openviking.server.identity import RequestContext, Role
from openviking_cli.session.user_id import UserIdentifier


@pytest.mark.parametrize(
    ("uri", "kind"),
    [
        ("viking://resources", ApprovalKind.RESOURCE),
        ("viking://resources/reports/q4.md", ApprovalKind.RESOURCE),
        ("viking://user/alice/resources/notes.md", ApprovalKind.RESOURCE),
        ("viking://user/alice/peers/bob/resources/a.md", ApprovalKind.RESOURCE),
        ("viking://agent/skills/demo/SKILL.md", ApprovalKind.SKILL),
        ("viking://user/alice/skills/demo/SKILL.md", ApprovalKind.SKILL),
        ("viking://user/alice/memories/profile.md", None),
        ("viking://user/alice/sessions/s1/messages.jsonl", None),
        ("viking://temp/alice/x/a.md", None),
        ("viking://user/alice", None),
    ],
)
def test_gated_kind_for_uri(uri, kind):
    assert gated_kind_for_uri(uri) is kind


def _ctx(role=Role.USER, user="alice"):
    return RequestContext(user=UserIdentifier("acct", user), role=role)


@pytest.fixture
def policy(monkeypatch):
    state = {"policy": AccountApprovalConfig(enabled=True)}

    async def fake_load(manager, account_id):
        return state["policy"]

    monkeypatch.setattr(guard, "load_approval_policy", fake_load)
    monkeypatch.setattr(
        guard, "get_service_or_none", lambda: SimpleNamespace(runtime_config_manager=object())
    )
    return state


@pytest.mark.asyncio
async def test_gated_user_cannot_write_resources(policy):
    with pytest.raises(ApprovalRequiredError) as raised:
        await ensure_writes_not_gated(_ctx(), ["viking://resources/a.md"])
    assert raised.value.details["uri"] == "viking://resources/a.md"


@pytest.mark.asyncio
async def test_memories_and_admins_are_not_blocked(policy):
    await ensure_writes_not_gated(_ctx(), ["viking://user/alice/memories/a.md"])
    await ensure_writes_not_gated(_ctx(Role.ADMIN), ["viking://resources/a.md"])


@pytest.mark.asyncio
async def test_disabled_policy_never_blocks(policy):
    policy["policy"] = AccountApprovalConfig(enabled=False)
    await ensure_writes_not_gated(_ctx(), ["viking://resources/a.md"])


@pytest.mark.asyncio
async def test_policy_is_not_loaded_for_ungated_targets(monkeypatch):
    async def boom(manager, account_id):
        raise AssertionError("policy must not be loaded")

    monkeypatch.setattr(guard, "load_approval_policy", boom)
    await ensure_writes_not_gated(_ctx(), ["viking://user/alice/memories/a.md"])


@pytest.mark.asyncio
async def test_moves_inside_resources_are_allowed_but_imports_are_not(policy):
    await ensure_transfer_not_gated(
        _ctx(), "viking://resources/a.md", "viking://resources/archive/a.md"
    )
    with pytest.raises(ApprovalRequiredError):
        await ensure_transfer_not_gated(
            _ctx(), "viking://user/alice/memories/a.md", "viking://resources/a.md"
        )
    with pytest.raises(ApprovalRequiredError):
        await ensure_transfer_not_gated(
            _ctx(), "viking://temp/alice/x", "viking://user/alice/resources/x"
        )
