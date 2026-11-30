# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Refuse writes that would make content permanent without approval.

Two kinds of paths are guarded here:

- Uploads the approval queue cannot hold yet (skills): refused outright.
- Direct writes into resource or skill scopes (content write, MCP write and
  edit, WebDAV PUT, filesystem copy/move from outside, pack import): refused,
  because they skip the queue. Moves and copies *within* an approved scope
  stay allowed, since that content was already approved.

Only gated users are affected: ROOT never, ADMIN only with ``scope="all"``,
and nobody when the Account's policy is off.
"""

from __future__ import annotations

from typing import Iterable, Optional

from openviking.approval.errors import ApprovalRequiredError
from openviking.approval.policy import ApprovalKind, load_approval_policy, requires_approval
from openviking.core.namespace import classify_uri
from openviking.server.dependencies import get_service_or_none
from openviking.server.identity import RequestContext

SKILL_HOLD_UNAVAILABLE = (
    "Approval is on for this account: skill uploads from your account need an "
    "administrator for now. Ask an ADMIN to install or update the skill."
)
DIRECT_WRITE_BLOCKED = (
    "Approval is on for this account: content in this location must be uploaded "
    "with add_resource so an administrator can approve it."
)


def gated_kind_for_uri(uri: str) -> Optional[ApprovalKind]:
    """The approval kind guarding ``uri``, or ``None`` for ungated scopes."""
    classification = classify_uri(uri)
    if classification.scope == "resources":
        return ApprovalKind.RESOURCE
    if classification.content_index is None:
        return None
    if classification.context_type == "resource":
        return ApprovalKind.RESOURCE
    if classification.context_type == "skill":
        return ApprovalKind.SKILL
    return None


async def _gates(ctx: RequestContext, kind: ApprovalKind) -> bool:
    manager = getattr(get_service_or_none(), "runtime_config_manager", None)
    policy = await load_approval_policy(manager, ctx.account_id)
    return requires_approval(policy, ctx, kind)


async def ensure_upload_not_gated(ctx: RequestContext, kind: ApprovalKind, *, message: str) -> None:
    """Raise ``APPROVAL_REQUIRED`` when the policy gates ``ctx``'s upload of ``kind``.

    Used for upload paths that cannot stage content for approval yet, so the
    policy fails closed instead of letting the upload become permanent.
    """
    if await _gates(ctx, kind):
        raise ApprovalRequiredError(message=message)


async def ensure_writes_not_gated(ctx: RequestContext, uris: Iterable[str]) -> None:
    """Refuse a direct write into any gated scope. The policy is only read if needed."""
    checked: set[ApprovalKind] = set()
    for uri in uris:
        kind = gated_kind_for_uri(uri)
        if kind is None or kind in checked:
            continue
        checked.add(kind)
        if await _gates(ctx, kind):
            raise ApprovalRequiredError(uri, message=DIRECT_WRITE_BLOCKED)


async def ensure_transfer_not_gated(ctx: RequestContext, source_uri: str, target_uri: str) -> None:
    """Refuse a copy/move that brings content into a gated scope from outside it."""
    target_kind = gated_kind_for_uri(target_uri)
    if target_kind is None or gated_kind_for_uri(source_uri) is target_kind:
        return
    if await _gates(ctx, target_kind):
        raise ApprovalRequiredError(target_uri, message=DIRECT_WRITE_BLOCKED)
