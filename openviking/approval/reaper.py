# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Expire stale approvals and remove staging that no decision still needs."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from openviking.approval.errors import ApprovalStateConflictError
from openviking.approval.store import (
    RECORD_FILENAME,
    STAGING_DIRNAME,
    ApprovalStatus,
    ApprovalStore,
)
from openviking.pyagfs.exceptions import AGFSNotFoundError
from openviking_cli.exceptions import ConflictError, InvalidArgumentError, NotFoundError
from openviking_cli.utils.logger import get_logger

logger = get_logger(__name__)

# A record directory without record.json may still be mid-staging; only remove
# it once it is clearly abandoned.
ORPHAN_GRACE = timedelta(hours=1)
# COMMITTED is only set after the content is persisted, so leftover staging
# (a failed delete after commit) is safe to purge too.
_PURGE_STATUSES = frozenset(
    {
        ApprovalStatus.REJECTED,
        ApprovalStatus.WITHDRAWN,
        ApprovalStatus.EXPIRED,
        ApprovalStatus.COMMITTED,
    }
)


def _empty_counts() -> Dict[str, int]:
    return {"expired": 0, "purged": 0, "orphans": 0}


class ApprovalReaper:
    """One sweep: expire, purge leftover staging, drop abandoned directories."""

    def __init__(self, store: ApprovalStore, agfs: Any) -> None:
        self._store = store
        self._agfs = agfs

    async def sweep_all(self, now: Optional[datetime] = None) -> Dict[str, int]:
        """Sweep every Account under ``/local``."""
        totals = _empty_counts()
        try:
            accounts = await self._agfs.ls(ApprovalStore.ROOT_PREFIX)
        except AGFSNotFoundError:
            return totals
        for entry in accounts:
            if not entry.get("isDir"):
                continue
            try:
                counts = await self.sweep_account(str(entry.get("name") or ""), now=now)
            except InvalidArgumentError:
                continue
            except Exception as exc:
                logger.warning("approval sweep failed error_type=%s", type(exc).__name__)
                continue
            for key, value in counts.items():
                totals[key] += value
        return totals

    async def sweep_account(
        self, account_id: str, now: Optional[datetime] = None
    ) -> Dict[str, int]:
        now = now or datetime.now(timezone.utc)
        counts = _empty_counts()
        for record in await self._store.list(account_id):
            try:
                if record.status is ApprovalStatus.PENDING and record.expires_at <= now:
                    if await self._expire(account_id, record.id, now):
                        await self._store.delete_staging(account_id, record.id)
                        counts["expired"] += 1
                elif record.status in _PURGE_STATUSES and await self._has_staging(
                    account_id, record.id
                ):
                    await self._store.delete_staging(account_id, record.id)
                    counts["purged"] += 1
            except (NotFoundError, AGFSNotFoundError):
                # Removed concurrently; nothing left to clean for this record.
                continue
        counts["orphans"] = await self._remove_orphans(account_id, now)
        return counts

    async def _expire(self, account_id: str, approval_id: str, now: datetime) -> bool:
        try:
            await self._store.transition(
                account_id,
                approval_id,
                to=ApprovalStatus.EXPIRED,
                actor="system",
                note="expired before a decision",
                now=now,
            )
            return True
        except (ApprovalStateConflictError, ConflictError, NotFoundError):
            # Decided or being decided concurrently: the decision wins.
            return False

    async def _has_staging(self, account_id: str, approval_id: str) -> bool:
        try:
            entries = await self._agfs.ls(self._store.record_dir(account_id, approval_id))
        except AGFSNotFoundError:
            return False
        return any(entry.get("name") == STAGING_DIRNAME for entry in entries)

    async def _remove_orphans(self, account_id: str, now: datetime) -> int:
        try:
            entries = await self._agfs.ls(self._store.approvals_dir(account_id))
        except AGFSNotFoundError:
            return 0
        removed = 0
        for entry in entries:
            name = str(entry.get("name") or "")
            if not entry.get("isDir"):
                continue
            try:
                record_dir = self._store.record_dir(account_id, name)
                children = {child.get("name") for child in await self._agfs.ls(record_dir)}
            except (InvalidArgumentError, AGFSNotFoundError):
                continue
            if RECORD_FILENAME in children:
                continue
            created = await self._store.created_at_marker(account_id, name)
            if created is not None:
                if now - created < ORPHAN_GRACE:
                    continue
            elif _too_young(entry.get("modTime"), now):
                # No marker (crash before it was written): fall back to modTime,
                # which some backends report as "now", so such leftovers may stay.
                continue
            await self._agfs.rm(record_dir, recursive=True, force=True, auto_pathlock=False)
            removed += 1
        return removed


def _too_young(mod_time: Any, now: datetime) -> bool:
    """Whether a directory changed within the orphan grace period (or is undated)."""
    if not mod_time:
        return True
    try:
        modified = datetime.fromisoformat(str(mod_time).replace("Z", "+00:00"))
    except ValueError:
        return True
    return now - modified < ORPHAN_GRACE


APPROVAL_SWEEP_INTERVAL_S = 15 * 60


async def run_approval_sweep_loop(
    service: Any, interval_seconds: float = APPROVAL_SWEEP_INTERVAL_S
) -> None:
    """Sweep approvals periodically until cancelled.

    Safe on every pod at once: expiry is a compare-and-set transition, and
    purging staging that no decision needs is idempotent.
    """
    import asyncio

    while True:
        await asyncio.sleep(interval_seconds)
        try:
            agfs = service.viking_fs._async_agfs
            totals = await ApprovalReaper(ApprovalStore(agfs), agfs).sweep_all()
            from openviking.approval.wiring import ABANDONED_COMMIT_AGE_S, recover_commits

            await recover_commits(service, min_age_seconds=ABANDONED_COMMIT_AGE_S)
            if any(totals.values()):
                logger.info(
                    "approval sweep expired=%d purged=%d orphans=%d",
                    totals["expired"],
                    totals["purged"],
                    totals["orphans"],
                )
        except Exception as exc:
            logger.warning("approval sweep failed error_type=%s", type(exc).__name__)
