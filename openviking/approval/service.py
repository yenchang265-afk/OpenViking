# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Approval Center operations with their authorization rules.

- ADMIN and ROOT see every record in their Account and decide them.
- Other roles see, and may withdraw, only their own submissions.
- Nobody approves or rejects their own submission unless the policy sets
  ``allow_self_approval``.
- Records of another Account are reported as not found.

An approval only flips the record to ``approved`` and schedules the commit in
the background; clients poll the record. A crash before the commit finishes is
picked up by startup recovery.
"""

from __future__ import annotations

import asyncio
import copy
from typing import Any, Awaitable, Callable, Dict, List, Optional, Set

from openviking.approval.commit import ApprovalCommitter, public_error, submitter_context
from openviking.approval.errors import ApprovalStateConflictError
from openviking.approval.store import ApprovalRecord, ApprovalStatus, ApprovalStore
from openviking.config.account_config import AccountApprovalConfig
from openviking.core.namespace import is_content_root_uri
from openviking.core.uri_validation import validate_content_target_uri
from openviking.server.identity import RequestContext, Role
from openviking.utils.path_safety import sanitize_relative_viking_path
from openviking.utils.resource_processor import _PARSE_ARTIFACT_INTERNAL_NAMES
from openviking_cli.exceptions import (
    InvalidArgumentError,
    NotFoundError,
    PermissionDeniedError,
)
from openviking_cli.utils.logger import get_logger

logger = get_logger(__name__)

MAX_NOTE_LENGTH = 2000
MAX_BATCH = 100
MAX_LIST_LIMIT = 200
PREVIEW_MAX_BYTES = 256 * 1024
TREE_MAX_ENTRIES = 2000
# Commits copy trees and run summarisation inline; keep a batch from starting
# dozens at once on one pod.
MAX_CONCURRENT_COMMITS = 4
_APPROVER_ROLES = frozenset({Role.ADMIN, Role.ROOT})

PolicyLoader = Callable[[str], Awaitable[Optional[AccountApprovalConfig]]]


def is_approver(ctx: RequestContext) -> bool:
    return ctx.role in _APPROVER_ROLES


class ApprovalService:
    def __init__(
        self,
        store: ApprovalStore,
        committer: ApprovalCommitter,
        load_policy: PolicyLoader,
        resource_service: Any,
    ) -> None:
        self._store = store
        self._committer = committer
        self._load_policy = load_policy
        self._resources = resource_service
        self._background: Set[asyncio.Task] = set()
        self._commit_slots = asyncio.Semaphore(MAX_CONCURRENT_COMMITS)

    # -- reads ---------------------------------------------------------------

    async def list(
        self,
        ctx: RequestContext,
        *,
        status: Optional[str] = None,
        kind: Optional[str] = None,
        submitter: Optional[str] = None,
        cursor: Optional[str] = None,
        limit: int = 50,
    ) -> Dict[str, Any]:
        if not 1 <= limit <= MAX_LIST_LIMIT:
            raise InvalidArgumentError(f"limit must be between 1 and {MAX_LIST_LIMIT}")
        try:
            offset = int(cursor) if cursor else 0
        except ValueError as exc:
            raise InvalidArgumentError("cursor is invalid") from exc
        if offset < 0:
            raise InvalidArgumentError("cursor is invalid")
        if not is_approver(ctx):
            submitter = ctx.user.user_id
        records = await self._store.list(
            ctx.account_id,
            status=_parse_status(status),
            submitter=submitter or None,
            kind=kind or None,
        )
        page = records[offset : offset + limit]
        more = offset + limit < len(records)
        return {
            "items": [record.public_view() for record in page],
            "next_cursor": str(offset + limit) if more else None,
        }

    async def summary(self, ctx: RequestContext) -> Dict[str, int]:
        submitter = None if is_approver(ctx) else ctx.user.user_id
        pending = await self._store.list(
            ctx.account_id, status=ApprovalStatus.PENDING, submitter=submitter
        )
        return {"pending": len(pending)}

    async def get(self, ctx: RequestContext, approval_id: str) -> Dict[str, Any]:
        return (await self._visible(ctx, approval_id)).public_view()

    async def tree(self, ctx: RequestContext, approval_id: str) -> Dict[str, Any]:
        record = await self._visible(ctx, approval_id)
        root = self._store.staging_path(record.account_id, record.id)
        entries: List[Dict[str, Any]] = []
        truncated = False
        agfs = self._agfs()
        pending = [("", root)]
        while pending and not truncated:
            rel_dir, directory = pending.pop()
            try:
                listing = await agfs.ls(directory)
            except Exception:
                listing = []
            for entry in sorted(listing, key=lambda item: str(item.get("name"))):
                name = str(entry.get("name") or "")
                if name in {"", ".", ".."} or name in _PARSE_ARTIFACT_INTERNAL_NAMES:
                    continue
                rel = f"{rel_dir}/{name}" if rel_dir else name
                is_dir = bool(entry.get("isDir"))
                entries.append(
                    {"path": rel, "is_dir": is_dir, "size": 0 if is_dir else entry.get("size")}
                )
                if len(entries) >= TREE_MAX_ENTRIES:
                    truncated = True
                    break
                if is_dir:
                    pending.append((rel, f"{directory}/{name}"))
        return {"entries": sorted(entries, key=lambda item: item["path"]), "truncated": truncated}

    async def content(self, ctx: RequestContext, approval_id: str, path: str) -> Dict[str, Any]:
        record = await self._visible(ctx, approval_id)
        try:
            rel = sanitize_relative_viking_path(path)
        except ValueError as exc:
            raise InvalidArgumentError("path must be a relative path inside the upload") from exc
        full = f"{self._store.staging_path(record.account_id, record.id)}/{rel}"
        try:
            raw = await self._agfs().read(full, size=PREVIEW_MAX_BYTES + 1)
        except Exception as exc:
            raise NotFoundError(rel, "staged file") from exc
        data = raw if isinstance(raw, (bytes, bytearray)) else str(raw).encode()
        truncated = len(data) > PREVIEW_MAX_BYTES
        data = bytes(data[:PREVIEW_MAX_BYTES])
        if b"\x00" in data:
            return {"path": rel, "binary": True, "truncated": truncated, "content": None}
        return {
            "path": rel,
            "binary": False,
            "truncated": truncated,
            "content": data.decode("utf-8", "replace"),
        }

    # -- decisions -------------------------------------------------------------

    async def approve(
        self,
        ctx: RequestContext,
        approval_id: str,
        *,
        note: str = "",
        to: Optional[str] = None,
        tags: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        record = await self._decidable(ctx, approval_id)
        _check_note(note, required=False)
        if record.status is ApprovalStatus.PENDING and record.expires_at <= _utcnow():
            raise ApprovalStateConflictError(approval_id, "expired", "approved")
        params = await self._with_overrides(record, to=to, tags=tags)
        approved = await self._store.transition(
            ctx.account_id,
            approval_id,
            to=ApprovalStatus.APPROVED,
            actor=ctx.user.user_id,
            note=note,
            updates={"params": params} if params is not record.params else None,
        )
        _audit("approve", ctx, approved)
        self._schedule_commit(ctx.account_id, approval_id)
        return approved.public_view()

    async def reject(self, ctx: RequestContext, approval_id: str, *, note: str) -> Dict[str, Any]:
        record = await self._decidable(ctx, approval_id)
        _check_note(note, required=True)
        if record.status is ApprovalStatus.COMMIT_FAILED and record.result_root_uri:
            # Part of the upload may already be under that name; rejecting would
            # report "nothing kept" while content stays. Retry or clean it up first.
            raise ApprovalStateConflictError(approval_id, record.status.value, "rejected")
        rejected = await self._store.transition(
            ctx.account_id,
            approval_id,
            to=ApprovalStatus.REJECTED,
            actor=ctx.user.user_id,
            note=note,
        )
        await self._store.delete_staging(ctx.account_id, approval_id)
        _audit("reject", ctx, rejected)
        return rejected.public_view()

    async def retry(self, ctx: RequestContext, approval_id: str) -> Dict[str, Any]:
        """Run a failed commit again (ADMIN/ROOT)."""
        record = await self._decidable(ctx, approval_id)
        if record.status is not ApprovalStatus.COMMIT_FAILED:
            raise ApprovalStateConflictError(approval_id, record.status.value, "committing")
        _audit("retry", ctx, record)
        self._schedule_commit(ctx.account_id, approval_id)
        return record.public_view()

    async def withdraw(self, ctx: RequestContext, approval_id: str) -> Dict[str, Any]:
        record = await self._visible(ctx, approval_id)
        if record.submitter_user_id != ctx.user.user_id:
            raise PermissionDeniedError("Only the submitter can withdraw an upload")
        withdrawn = await self._store.transition(
            ctx.account_id, approval_id, to=ApprovalStatus.WITHDRAWN, actor=ctx.user.user_id
        )
        await self._store.delete_staging(ctx.account_id, approval_id)
        _audit("withdraw", ctx, withdrawn)
        return withdrawn.public_view()

    async def batch(
        self, ctx: RequestContext, ids: List[str], *, action: str, note: str = ""
    ) -> Dict[str, Any]:
        if action not in {"approve", "reject"}:
            raise InvalidArgumentError("action must be 'approve' or 'reject'")
        if not ids or len(ids) > MAX_BATCH:
            raise InvalidArgumentError(f"ids must contain 1 to {MAX_BATCH} approval ids")
        results = []
        for approval_id in dict.fromkeys(ids):
            try:
                if action == "approve":
                    record = await self.approve(ctx, approval_id, note=note)
                else:
                    record = await self.reject(ctx, approval_id, note=note)
                results.append({"id": approval_id, "status": record["status"]})
            except Exception as exc:
                results.append(
                    {
                        "id": approval_id,
                        "error": {
                            "code": getattr(exc, "code", "INTERNAL"),
                            "message": public_error(exc),
                        },
                    }
                )
        return {"results": results}

    async def drain(self) -> None:
        """Wait for scheduled commits (used by tests)."""
        while self._background:
            await asyncio.gather(*list(self._background), return_exceptions=True)

    async def shutdown(self) -> None:
        """Cancel scheduled commits; the periodic recovery finishes them later."""
        tasks = list(self._background)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    # -- helpers ---------------------------------------------------------------

    def _agfs(self) -> Any:
        return self._resources._viking_fs._async_agfs

    async def _visible(self, ctx: RequestContext, approval_id: str) -> ApprovalRecord:
        record = await self._store.get(ctx.account_id, approval_id)
        if record is None or (
            not is_approver(ctx) and record.submitter_user_id != ctx.user.user_id
        ):
            raise NotFoundError(approval_id, "approval")
        return record

    async def _decidable(self, ctx: RequestContext, approval_id: str) -> ApprovalRecord:
        if not is_approver(ctx):
            raise PermissionDeniedError("Only ADMIN or ROOT can decide approvals")
        record = await self._visible(ctx, approval_id)
        if record.submitter_user_id == ctx.user.user_id:
            policy = await self._load_policy(ctx.account_id)
            if not (policy and policy.allow_self_approval):
                raise PermissionDeniedError("You cannot decide your own submission")
        return record

    async def _with_overrides(
        self, record: ApprovalRecord, *, to: Optional[str], tags: Optional[List[str]]
    ) -> Dict[str, Any]:
        if to is None and tags is None:
            return record.params
        params = copy.deepcopy(record.params)
        request = params.setdefault("request", {})
        submitter = submitter_context(record)
        if to is not None:
            # Validated as the submitter: an approver can never widen their access.
            target = validate_content_target_uri(to, submitter, kind="resource", field_name="to")
            if is_content_root_uri(target, kind="resource"):
                raise InvalidArgumentError(
                    "to must be an exact resource URI; omit it to keep the submitter's target"
                )
            await self._resources._ensure_resource_target_available(
                target, submitter, is_parent=False
            )
            request["to"] = target
            request["parent"] = ""
            request["to_override"] = True
        if tags is not None:
            self._resources._validate_add_resource_tag_policy(
                tags=tags, tag_mode=str(request.get("tag_mode") or "replace")
            )
            request["tags"] = list(tags)
        return params

    def _schedule_commit(self, account_id: str, approval_id: str) -> None:
        async def run() -> None:
            try:
                async with self._commit_slots:
                    record = await self._committer.commit(account_id, approval_id)
                logger.info(
                    "approval commit finished approval_id=%s status=%s",
                    approval_id,
                    record.status.value,
                )
            except Exception as exc:
                logger.warning(
                    "approval commit did not run approval_id=%s error_type=%s",
                    approval_id,
                    type(exc).__name__,
                )

        task = asyncio.create_task(run())
        self._background.add(task)
        task.add_done_callback(self._background.discard)


def _utcnow():
    from datetime import datetime, timezone

    return datetime.now(timezone.utc)


def _parse_status(status: Optional[str]) -> Optional[ApprovalStatus]:
    if not status:
        return None
    try:
        return ApprovalStatus(status)
    except ValueError as exc:
        raise InvalidArgumentError(f"Unknown approval status: {status}") from exc


def _check_note(note: str, *, required: bool) -> None:
    if len(note or "") > MAX_NOTE_LENGTH:
        raise InvalidArgumentError(f"note must not exceed {MAX_NOTE_LENGTH} characters")
    if required and not (note or "").strip():
        raise InvalidArgumentError("A note is required to reject an upload")


def _audit(action: str, ctx: RequestContext, record: ApprovalRecord) -> None:
    logger.info(
        "approval decision action=%s approval_id=%s account=%s actor=%s submitter=%s kind=%s",
        action,
        record.id,
        record.account_id,
        ctx.user.user_id,
        record.submitter_user_id,
        record.kind,
    )
