# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Refuse uploads that the approval policy gates but cannot yet hold."""

from __future__ import annotations

from openviking.approval.errors import ApprovalRequiredError
from openviking.approval.policy import ApprovalKind, load_approval_policy, requires_approval
from openviking.server.dependencies import get_service_or_none
from openviking.server.identity import RequestContext

SKILL_HOLD_UNAVAILABLE = (
    "Approval is on for this account: skill uploads from your account need an "
    "administrator for now. Ask an ADMIN to install or update the skill."
)


async def ensure_upload_not_gated(ctx: RequestContext, kind: ApprovalKind, *, message: str) -> None:
    """Raise ``APPROVAL_REQUIRED`` when the policy gates ``ctx``'s upload of ``kind``.

    Used for upload paths that cannot stage content for approval yet, so the
    policy fails closed instead of letting the upload become permanent.
    """
    manager = getattr(get_service_or_none(), "runtime_config_manager", None)
    policy = await load_approval_policy(manager, ctx.account_id)
    if requires_approval(policy, ctx, kind):
        raise ApprovalRequiredError(message=message)
