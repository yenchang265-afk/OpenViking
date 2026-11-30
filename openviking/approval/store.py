# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Durable approval records kept next to their staged upload in AGFS.

Layout, inside the Account's internal ``_system`` directory (never listed)::

    /local/{account}/_system/approvals/{approval_id}/record.json
    /local/{account}/_system/approvals/{approval_id}/artifact/...

Every status change takes an exact pathlock on ``record.json``, re-reads the
record, checks the transition table and writes the result. The pathlock is
shared by every pod using the same AGFS, so two concurrent decisions on one
record always produce exactly one winner.
"""

from __future__ import annotations

import asyncio
import json
import re
import uuid
from contextlib import asynccontextmanager
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, AsyncIterator, Dict, List, Mapping, Optional

from openviking.approval.errors import ApprovalStateConflictError
from openviking.pyagfs.exceptions import AGFSAlreadyExistsError, AGFSNotFoundError
from openviking.storage.errors import LockAcquisitionError
from openviking_cli.exceptions import ConflictError, InvalidArgumentError, NotFoundError
from openviking_cli.utils.logger import get_logger

logger = get_logger(__name__)

APPROVALS_DIRNAME = "approvals"
RECORD_FILENAME = "record.json"
STAGING_DIRNAME = "artifact"
# Written first when staging starts; the reaper ages abandoned directories by it
# because directory modTime is unreliable across AGFS backends (S3 reports "now").
CREATED_MARKER = ".created"
LOCK_TIMEOUT_SECS = 5.0
_ID_PATTERN = re.compile(r"[0-9a-f]{32}")
_ACCOUNT_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.@-]*")
_LIST_READ_CONCURRENCY = 16


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    COMMITTING = "committing"
    COMMITTED = "committed"
    COMMIT_FAILED = "commit_failed"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"
    EXPIRED = "expired"


# Allowed status changes. Anything else is an APPROVAL_STATE_CONFLICT.
_TRANSITIONS: Mapping[ApprovalStatus, frozenset[ApprovalStatus]] = {
    ApprovalStatus.PENDING: frozenset(
        {
            ApprovalStatus.APPROVED,
            ApprovalStatus.REJECTED,
            ApprovalStatus.WITHDRAWN,
            ApprovalStatus.EXPIRED,
        }
    ),
    ApprovalStatus.APPROVED: frozenset({ApprovalStatus.COMMITTING, ApprovalStatus.COMMIT_FAILED}),
    ApprovalStatus.COMMITTING: frozenset({ApprovalStatus.COMMITTED, ApprovalStatus.COMMIT_FAILED}),
    ApprovalStatus.COMMIT_FAILED: frozenset({ApprovalStatus.COMMITTING, ApprovalStatus.REJECTED}),
}
# Leaving ``pending`` is the decision; later steps only report commit progress.
_DECISIONS = frozenset(_TRANSITIONS[ApprovalStatus.PENDING])
# Fields a transition may update besides status and decision metadata.
_UPDATABLE_FIELDS = frozenset({"params", "result_root_uri", "error", "warnings"})


def _iso(value: Optional[datetime]) -> Optional[str]:
    return value.isoformat() if value is not None else None


def _parse_time(value: Optional[str]) -> Optional[datetime]:
    return datetime.fromisoformat(value) if value else None


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class ApprovalRecord:
    """One upload waiting for, or past, an approval decision."""

    id: str
    account_id: str
    submitter_user_id: str
    kind: str
    origin: str
    source_name: str
    requested_target: str
    params: Dict[str, Any]
    byte_size: int
    file_count: int
    status: ApprovalStatus
    created_at: datetime
    expires_at: datetime
    task_id: str = ""
    privacy_summary: Dict[str, Any] = field(default_factory=dict)
    decided_by: str = ""
    decided_at: Optional[datetime] = None
    decision_note: str = ""
    result_root_uri: str = ""
    error: str = ""
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value
        data["created_at"] = _iso(self.created_at)
        data["expires_at"] = _iso(self.expires_at)
        data["decided_at"] = _iso(self.decided_at)
        return data

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "ApprovalRecord":
        values = dict(data)
        values["status"] = ApprovalStatus(values["status"])
        values["created_at"] = _parse_time(values["created_at"])
        values["expires_at"] = _parse_time(values["expires_at"])
        values["decided_at"] = _parse_time(values.get("decided_at"))
        known = cls.__dataclass_fields__.keys()
        return cls(**{key: value for key, value in values.items() if key in known})

    def public_view(self) -> Dict[str, Any]:
        """The API shape: no frozen ingestion parameters or storage paths."""
        data = self.to_dict()
        data.pop("params")
        data.pop("account_id")
        return data


def new_approval_record(
    *,
    account_id: str,
    submitter_user_id: str,
    kind: str,
    origin: str,
    source_name: str,
    requested_target: str,
    params: Dict[str, Any],
    byte_size: int,
    file_count: int,
    ttl_days: int,
    task_id: str = "",
    privacy_summary: Optional[Dict[str, Any]] = None,
    now: Optional[datetime] = None,
) -> ApprovalRecord:
    """Build a fresh ``pending`` record with a random id and TTL-based expiry."""
    created_at = now or _utcnow()
    return ApprovalRecord(
        id=uuid.uuid4().hex,
        account_id=account_id,
        submitter_user_id=submitter_user_id,
        kind=kind,
        origin=origin,
        source_name=source_name,
        requested_target=requested_target,
        params=dict(params),
        byte_size=int(byte_size),
        file_count=int(file_count),
        status=ApprovalStatus.PENDING,
        created_at=created_at,
        expires_at=created_at + timedelta(days=ttl_days),
        task_id=task_id,
        privacy_summary=dict(privacy_summary or {}),
    )


class ApprovalStore:
    """AGFS-backed approval records; works with every task-store provider."""

    ROOT_PREFIX = "/local"
    SYSTEM_DIRNAME = "_system"

    def __init__(self, agfs: Any) -> None:
        self._agfs = agfs

    # -- paths ---------------------------------------------------------------

    def approvals_dir(self, account_id: str) -> str:
        if not _ACCOUNT_PATTERN.fullmatch(account_id or "") or ".." in account_id:
            raise InvalidArgumentError(f"Invalid account id: {account_id!r}")
        return f"{self.ROOT_PREFIX}/{account_id}/{self.SYSTEM_DIRNAME}/{APPROVALS_DIRNAME}"

    def record_dir(self, account_id: str, approval_id: str) -> str:
        if not _ID_PATTERN.fullmatch(approval_id or ""):
            raise InvalidArgumentError(f"Invalid approval id: {approval_id!r}")
        return f"{self.approvals_dir(account_id)}/{approval_id}"

    def record_path(self, account_id: str, approval_id: str) -> str:
        return f"{self.record_dir(account_id, approval_id)}/{RECORD_FILENAME}"

    def staging_path(self, account_id: str, approval_id: str) -> str:
        return f"{self.record_dir(account_id, approval_id)}/{STAGING_DIRNAME}"

    # -- reads ---------------------------------------------------------------

    async def get(self, account_id: str, approval_id: str) -> Optional[ApprovalRecord]:
        """Return the record, or ``None`` when it does not exist in this Account."""
        if not _ID_PATTERN.fullmatch(approval_id or ""):
            return None
        return await self._read(self.record_path(account_id, approval_id))

    async def list(
        self,
        account_id: str,
        *,
        status: Optional[ApprovalStatus] = None,
        submitter: Optional[str] = None,
        kind: Optional[str] = None,
    ) -> List[ApprovalRecord]:
        """Return matching records, newest first."""
        try:
            entries = await self._agfs.ls(self.approvals_dir(account_id))
        except AGFSNotFoundError:
            return []
        ids = [
            str(entry["name"])
            for entry in entries
            if _ID_PATTERN.fullmatch(str(entry.get("name", "")))
        ]
        semaphore = asyncio.Semaphore(_LIST_READ_CONCURRENCY)

        async def load(approval_id: str) -> Optional[ApprovalRecord]:
            async with semaphore:
                return await self._read(self.record_path(account_id, approval_id))

        records = [record for record in await asyncio.gather(*map(load, ids)) if record]
        matching = [
            record
            for record in records
            if (status is None or record.status is status)
            and (submitter is None or record.submitter_user_id == submitter)
            and (kind is None or record.kind == kind)
        ]
        return sorted(matching, key=lambda record: (record.created_at, record.id), reverse=True)

    async def pending_bytes(self, account_id: str) -> int:
        """Total staged size of the Account's ``pending`` records (the quota input)."""
        pending = await self.list(account_id, status=ApprovalStatus.PENDING)
        return sum(record.byte_size for record in pending)

    # -- writes --------------------------------------------------------------

    async def create(self, record: ApprovalRecord) -> ApprovalRecord:
        """Persist a new record. Its directory must not exist yet."""
        record_dir = self.record_dir(record.account_id, record.id)
        await self._agfs.ensure_parent_dirs(f"{record_dir}/{RECORD_FILENAME}")
        try:
            await self._agfs.mkdir(record_dir)
        except AGFSAlreadyExistsError:
            pass
        await self._write(record)
        return record

    async def transition(
        self,
        account_id: str,
        approval_id: str,
        *,
        to: ApprovalStatus,
        actor: str = "",
        note: str = "",
        updates: Optional[Mapping[str, Any]] = None,
        now: Optional[datetime] = None,
    ) -> ApprovalRecord:
        """Move one record to ``to`` if the transition table allows it.

        Raises ``NotFoundError`` for an unknown record and
        ``ApprovalStateConflictError`` when the current status forbids ``to``.
        """
        unknown = set(updates or {}) - _UPDATABLE_FIELDS
        if unknown:
            raise ValueError(f"Approval fields are not updatable: {sorted(unknown)}")
        async with self._locked(account_id, approval_id) as current:
            if to not in _TRANSITIONS.get(current.status, frozenset()):
                raise ApprovalStateConflictError(approval_id, current.status.value, to.value)
            changed = replace(current, status=to, **dict(updates or {}))
            if to in _DECISIONS:
                changed = replace(
                    changed,
                    decided_by=actor,
                    decided_at=now or _utcnow(),
                    decision_note=note,
                )
            await self._write(changed)
            return changed

    @asynccontextmanager
    async def _locked(self, account_id: str, approval_id: str) -> AsyncIterator[ApprovalRecord]:
        """Hold the record's exact pathlock and yield its current state."""
        path = self.record_path(account_id, approval_id)
        try:
            lease = await self._agfs.pathlock_acquire_exact(path, timeout_secs=LOCK_TIMEOUT_SECS)
        except LockAcquisitionError as exc:
            raise ConflictError(
                f"Approval {approval_id} is being changed by another request; retry",
                resource=approval_id,
            ) from exc
        try:
            current = await self._read(path)
            if current is None:
                raise NotFoundError(approval_id, "approval")
            yield current
        finally:
            await self._agfs.pathlock_release(lease)

    async def update_fields(
        self,
        account_id: str,
        approval_id: str,
        *,
        expected: ApprovalStatus,
        updates: Mapping[str, Any],
    ) -> ApprovalRecord:
        """Change non-status fields while the record is still ``expected``."""
        unknown = set(updates) - _UPDATABLE_FIELDS
        if unknown:
            raise ValueError(f"Approval fields are not updatable: {sorted(unknown)}")
        async with self._locked(account_id, approval_id) as current:
            if current.status is not expected:
                raise ApprovalStateConflictError(approval_id, current.status.value, expected.value)
            changed = replace(current, **dict(updates))
            await self._write(changed)
            return changed

    async def mark_created(
        self, account_id: str, approval_id: str, now: Optional[datetime] = None
    ) -> None:
        """Write the creation marker that orphan cleanup ages by."""
        marker = f"{self.record_dir(account_id, approval_id)}/{CREATED_MARKER}"
        await self._agfs.ensure_parent_dirs(marker)
        stamp = (now or _utcnow()).isoformat().encode()
        await self._agfs.write(marker, stamp, auto_pathlock=False)

    async def created_at_marker(self, account_id: str, approval_id: str) -> Optional[datetime]:
        """Return the creation marker's time, or ``None`` when absent or unreadable."""
        marker = f"{self.record_dir(account_id, approval_id)}/{CREATED_MARKER}"
        try:
            raw = await self._agfs.read(marker)
            text = raw.decode() if isinstance(raw, (bytes, bytearray)) else str(raw)
            return datetime.fromisoformat(text.strip())
        except (AGFSNotFoundError, ValueError):
            return None

    async def delete_staging(self, account_id: str, approval_id: str) -> None:
        """Remove the staged upload and keep the record (idempotent)."""
        try:
            await self._agfs.rm(
                self.staging_path(account_id, approval_id),
                recursive=True,
                force=True,
                auto_pathlock=False,
            )
        except AGFSNotFoundError:
            pass

    # -- io ------------------------------------------------------------------

    async def _read(self, path: str) -> Optional[ApprovalRecord]:
        """Load one record; an unreadable record is logged and treated as absent.

        Skipping (rather than raising) keeps one damaged file from blocking the
        Account's quota checks, listings and reaper sweeps.
        """
        try:
            raw = await self._agfs.read(path)
        except AGFSNotFoundError:
            return None
        if isinstance(raw, str):
            raw = raw.encode()
        try:
            return ApprovalRecord.from_dict(json.loads(bytes(raw)))
        except (ValueError, KeyError, TypeError) as exc:
            logger.warning("unreadable approval record skipped error_type=%s", type(exc).__name__)
            return None

    async def _write(self, record: ApprovalRecord) -> None:
        """Replace ``record.json`` atomically (write a sibling, then rename)."""
        payload = json.dumps(record.to_dict(), ensure_ascii=False, sort_keys=True).encode()
        path = self.record_path(record.account_id, record.id)
        scratch = f"{path}.tmp-{uuid.uuid4().hex}"
        await self._agfs.write(scratch, payload, auto_pathlock=False)
        try:
            await self._agfs.mv(scratch, path, auto_pathlock=False)
        except BaseException:
            try:
                await self._agfs.rm(scratch, force=True, auto_pathlock=False)
            except Exception:
                pass
            raise
