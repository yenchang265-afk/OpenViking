# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Decide whether an upload must wait for approval.

The policy lives in the Account configuration section ``approval``, which only
ROOT and ADMIN can write, so a gated User cannot lift their own gate.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Optional

from openviking.config.account_config import AccountApprovalConfig
from openviking.server.identity import RequestContext, Role


class ApprovalKind(str, Enum):
    RESOURCE = "resource"
    SKILL = "skill"


def requires_approval(
    policy: Optional[AccountApprovalConfig],
    ctx: RequestContext,
    kind: ApprovalKind,
    *,
    watch_refresh: bool = False,
) -> bool:
    """Return whether ``ctx``'s upload of ``kind`` must be approved first.

    ROOT is never gated. With ``scope="non_admin"`` ADMIN is not gated either.
    A refresh of an already approved Watch passes unless the policy sets
    ``watch_refresh="gate"``.
    """
    if policy is None or not policy.enabled:
        return False
    if ctx.role == Role.ROOT:
        return False
    if policy.scope == "non_admin" and ctx.role == Role.ADMIN:
        return False
    if ctx.user.user_id in policy.exempt_users:
        return False
    if kind.value not in policy.gated_kinds:
        return False
    if watch_refresh and policy.watch_refresh == "auto":
        return False
    return True


async def load_approval_policy(manager: Any, account_id: str) -> Optional[AccountApprovalConfig]:
    """Read one Account's approval policy, or ``None`` when no manager exists.

    Read errors propagate so a broken configuration store fails closed (the
    upload is refused) instead of silently skipping the gate.
    """
    if manager is None:
        return None
    return await manager.get_account(account_id, "approval")
