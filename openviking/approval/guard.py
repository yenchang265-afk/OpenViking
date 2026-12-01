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
from openviking.core.namespace import classify_uri, uri_parts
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


def is_gated_ancestor(uri: str) -> bool:
    """Whether a subtree written at ``uri`` could contain a gated location.

    A directory created here (pack import root, copy/move target) can bring a
    ``resources``/``skills`` child into existence: the root, user roots, peer
    roots, ``viking://agent`` and ``viking://system`` / ``system/compile``.
    """
    try:
        parts = uri_parts(uri)
    except ValueError:
        return False
    if not parts:
        return True
    head, depth = parts[0], len(parts)
    if head == "user":
        return depth <= 2 or (parts[2] == "peers" and depth <= 4)
    if head == "agent":
        return depth == 1
    if head == "system":
        return depth == 1 or (depth == 2 and parts[1] == "compile")
    return False


def _subtree_kinds(uri: str) -> frozenset[ApprovalKind]:
    """Gated kinds a subtree written at ``uri`` can land in."""
    kind = gated_kind_for_uri(uri)
    if kind is not None:
        return frozenset({kind})
    if is_gated_ancestor(uri):
        return frozenset(ApprovalKind)
    return frozenset()


async def _gates(ctx: RequestContext, kind: ApprovalKind) -> bool:
    manager = getattr(get_service_or_none(), "runtime_config_manager", None)
    policy = await load_approval_policy(manager, ctx.account_id)
    return requires_approval(policy, ctx, kind)


async def _gates_any(ctx: RequestContext, kinds: Iterable[ApprovalKind]) -> bool:
    for kind in kinds:
        if await _gates(ctx, kind):
            return True
    return False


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


async def ensure_subtree_not_gated(ctx: RequestContext, root_uri: str) -> None:
    """Refuse writing a whole subtree (pack import) at or above a gated scope."""
    kinds = _subtree_kinds(root_uri)
    if kinds and await _gates_any(ctx, kinds):
        raise ApprovalRequiredError(root_uri, message=DIRECT_WRITE_BLOCKED)


async def ensure_transfer_not_gated(ctx: RequestContext, source_uri: str, target_uri: str) -> None:
    """Refuse a copy/move that can bring content into a gated scope from outside it.

    Allowed: moves and copies between two locations of the same gated kind
    (already approved content). Refused for gated users: a target inside a
    gated scope, or an ancestor of one (a moved folder could contain a
    ``resources`` child), unless the source is in that same gated scope.
    """
    target_kinds = _subtree_kinds(target_uri)
    if not target_kinds:
        return
    source_kind = gated_kind_for_uri(source_uri)
    if source_kind is not None and target_kinds == {source_kind}:
        return
    if await _gates_any(ctx, target_kinds):
        raise ApprovalRequiredError(target_uri, message=DIRECT_WRITE_BLOCKED)
