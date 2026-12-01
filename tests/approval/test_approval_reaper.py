# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Expiry and orphan cleanup for approval staging."""

from datetime import datetime, timedelta, timezone

import pytest

from openviking.approval.reaper import ApprovalReaper
from openviking.approval.store import ApprovalStatus, ApprovalStore, new_approval_record
from openviking.pyagfs.async_client import AsyncAGFSClient
from openviking.utils.agfs_utils import RagfsBindingConfig, create_agfs_client
from openviking_cli.utils.config.agfs_config import AGFSConfig

ACCOUNT = "acct"
NOW = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def agfs(tmp_path):
    return AsyncAGFSClient(
        create_agfs_client(
            RagfsBindingConfig(
                agfs=AGFSConfig(
                    path=str(tmp_path), backend="local", pathlock={"provider": "filesystem"}
                )
            )
        )
    )


@pytest.fixture
def store(agfs):
    return ApprovalStore(agfs)


async def _staged_record(store, agfs, *, account=ACCOUNT, created_at=NOW, ttl_days=7):
    record = new_approval_record(
        account_id=account,
        submitter_user_id="alice",
        kind="resource",
        origin="cli",
        source_name="a.md",
        requested_target="viking://resources/a",
        params={},
        byte_size=1,
        file_count=1,
        ttl_days=ttl_days,
        now=created_at,
    )
    staging = store.staging_path(account, record.id)
    await agfs.ensure_parent_dirs(f"{staging}/a.md")
    await agfs.write(f"{staging}/a.md", b"x", auto_pathlock=False)
    return await store.create(record)


async def _has_staging(store, agfs, account, approval_id) -> bool:
    names = [e["name"] for e in await agfs.ls(store.record_dir(account, approval_id))]
    return "artifact" in names


@pytest.mark.asyncio
async def test_expired_pending_records_are_marked_and_purged(store, agfs):
    old = await _staged_record(store, agfs, created_at=NOW - timedelta(days=8))
    fresh = await _staged_record(store, agfs, created_at=NOW - timedelta(days=1))

    counts = await ApprovalReaper(store, agfs).sweep_account(ACCOUNT, now=NOW)

    assert counts["expired"] == 1
    expired = await store.get(ACCOUNT, old.id)
    assert expired.status is ApprovalStatus.EXPIRED
    assert expired.decided_by == "system"
    assert not await _has_staging(store, agfs, ACCOUNT, old.id)
    assert (await store.get(ACCOUNT, fresh.id)).status is ApprovalStatus.PENDING
    assert await _has_staging(store, agfs, ACCOUNT, fresh.id)


@pytest.mark.asyncio
async def test_terminal_records_lose_leftover_staging(store, agfs):
    record = await _staged_record(store, agfs)
    await store.transition(ACCOUNT, record.id, to=ApprovalStatus.REJECTED, actor="admin")

    counts = await ApprovalReaper(store, agfs).sweep_account(ACCOUNT, now=NOW)

    assert counts["purged"] == 1
    assert not await _has_staging(store, agfs, ACCOUNT, record.id)


@pytest.mark.asyncio
async def test_orphan_directories_are_removed_only_after_grace(store, agfs):
    orphan_id = "a" * 32
    orphan_dir = store.record_dir(ACCOUNT, orphan_id)
    await agfs.ensure_parent_dirs(f"{orphan_dir}/artifact/a.md")
    await agfs.write(f"{orphan_dir}/artifact/a.md", b"x", auto_pathlock=False)
    reaper = ApprovalReaper(store, agfs)

    young = await reaper.sweep_account(ACCOUNT, now=datetime.now(timezone.utc))
    assert young["orphans"] == 0

    old = await reaper.sweep_account(ACCOUNT, now=datetime.now(timezone.utc) + timedelta(hours=2))
    assert old["orphans"] == 1
    names = [e["name"] for e in await agfs.ls(store.approvals_dir(ACCOUNT))]
    assert orphan_id not in names


@pytest.mark.asyncio
async def test_sweep_all_visits_every_account(store, agfs):
    await _staged_record(store, agfs, account="one", created_at=NOW - timedelta(days=9))
    await _staged_record(store, agfs, account="two", created_at=NOW - timedelta(days=9))

    totals = await ApprovalReaper(store, agfs).sweep_all(now=NOW)

    assert totals["expired"] == 2


@pytest.mark.asyncio
async def test_sweep_of_account_without_approvals_is_a_noop(store, agfs):
    counts = await ApprovalReaper(store, agfs).sweep_account("nobody", now=NOW)
    assert counts == {"expired": 0, "purged": 0, "orphans": 0}


@pytest.mark.asyncio
async def test_orphans_are_aged_by_their_creation_marker(store, agfs):
    young_id, old_id = "c" * 32, "d" * 32
    await store.mark_created(ACCOUNT, young_id, now=NOW - timedelta(minutes=10))
    await store.mark_created(ACCOUNT, old_id, now=NOW - timedelta(hours=3))

    counts = await ApprovalReaper(store, agfs).sweep_account(ACCOUNT, now=NOW)

    assert counts["orphans"] == 1
    names = [e["name"] for e in await agfs.ls(store.approvals_dir(ACCOUNT))]
    assert young_id in names and old_id not in names
