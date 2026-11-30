# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Durable approval records with compare-and-set status changes."""

import asyncio
from datetime import datetime, timedelta, timezone

import pytest

from openviking.approval.errors import ApprovalStateConflictError
from openviking.approval.store import (
    ApprovalRecord,
    ApprovalStatus,
    ApprovalStore,
    new_approval_record,
)
from openviking.pyagfs.async_client import AsyncAGFSClient
from openviking.utils.agfs_utils import RagfsBindingConfig, create_agfs_client
from openviking_cli.utils.config.agfs_config import AGFSConfig

ACCOUNT = "acct"
NOW = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)


@pytest.fixture(params=["filesystem", "sqlite"])
def agfs(tmp_path, request):
    return AsyncAGFSClient(
        create_agfs_client(
            RagfsBindingConfig(
                agfs=AGFSConfig(
                    path=str(tmp_path), backend="local", pathlock={"provider": request.param}
                )
            )
        )
    )


@pytest.fixture
def store(agfs) -> ApprovalStore:
    return ApprovalStore(agfs)


def _record(submitter: str = "alice", *, created_at: datetime = NOW, size: int = 10):
    return new_approval_record(
        account_id=ACCOUNT,
        submitter_user_id=submitter,
        kind="resource",
        origin="cli",
        source_name="report.pdf",
        requested_target="viking://resources/reports",
        params={"to": "viking://resources/reports", "tags": ["q4"]},
        byte_size=size,
        file_count=1,
        ttl_days=7,
        now=created_at,
    )


@pytest.mark.asyncio
async def test_create_then_get_round_trips(store):
    record = await store.create(_record())

    loaded = await store.get(ACCOUNT, record.id)

    assert loaded == record
    assert loaded.status is ApprovalStatus.PENDING
    assert loaded.expires_at == NOW + timedelta(days=7)
    assert store.staging_path(ACCOUNT, record.id).endswith(f"/{record.id}/artifact")


@pytest.mark.asyncio
async def test_get_missing_and_cross_account_return_none(store):
    record = await store.create(_record())
    assert await store.get(ACCOUNT, "0" * 32) is None
    assert await store.get("other", record.id) is None


@pytest.mark.asyncio
async def test_get_rejects_malformed_ids(store):
    for bad in ("../etc", "", "a/b", "X" * 32):
        assert await store.get(ACCOUNT, bad) is None


@pytest.mark.asyncio
async def test_list_filters_and_orders_newest_first(store):
    older = await store.create(_record("alice", created_at=NOW))
    newer = await store.create(_record("bob", created_at=NOW + timedelta(minutes=1)))
    await store.transition(ACCOUNT, older.id, to=ApprovalStatus.REJECTED, actor="admin")

    assert [r.id for r in await store.list(ACCOUNT)] == [newer.id, older.id]
    assert [r.id for r in await store.list(ACCOUNT, status=ApprovalStatus.PENDING)] == [newer.id]
    assert [r.id for r in await store.list(ACCOUNT, submitter="alice")] == [older.id]
    assert await store.list("empty-account") == []


@pytest.mark.asyncio
async def test_transition_records_decision(store):
    record = await store.create(_record())

    decided = await store.transition(
        ACCOUNT,
        record.id,
        to=ApprovalStatus.APPROVED,
        actor="admin",
        note="looks fine",
        now=NOW + timedelta(hours=1),
    )

    assert decided.status is ApprovalStatus.APPROVED
    assert decided.decided_by == "admin"
    assert decided.decision_note == "looks fine"
    assert decided.decided_at == NOW + timedelta(hours=1)
    assert await store.get(ACCOUNT, record.id) == decided


@pytest.mark.asyncio
async def test_illegal_transition_conflicts(store):
    record = await store.create(_record())
    await store.transition(ACCOUNT, record.id, to=ApprovalStatus.REJECTED, actor="admin")

    with pytest.raises(ApprovalStateConflictError) as raised:
        await store.transition(ACCOUNT, record.id, to=ApprovalStatus.APPROVED, actor="admin")
    assert raised.value.code == "APPROVAL_STATE_CONFLICT"
    assert raised.value.details["status"] == "rejected"


@pytest.mark.asyncio
async def test_concurrent_decisions_have_exactly_one_winner(store):
    record = await store.create(_record())

    results = await asyncio.gather(
        store.transition(ACCOUNT, record.id, to=ApprovalStatus.APPROVED, actor="admin-1"),
        store.transition(ACCOUNT, record.id, to=ApprovalStatus.REJECTED, actor="admin-2"),
        return_exceptions=True,
    )

    winners = [r for r in results if isinstance(r, ApprovalRecord)]
    losers = [r for r in results if isinstance(r, ApprovalStateConflictError)]
    assert len(winners) == 1 and len(losers) == 1
    assert (await store.get(ACCOUNT, record.id)).status is winners[0].status


@pytest.mark.asyncio
async def test_transition_of_missing_record_is_not_found(store):
    from openviking_cli.exceptions import NotFoundError

    with pytest.raises(NotFoundError):
        await store.transition(ACCOUNT, "f" * 32, to=ApprovalStatus.APPROVED, actor="admin")


@pytest.mark.asyncio
async def test_pending_bytes_counts_only_pending(store):
    a = await store.create(_record(size=100))
    await store.create(_record(size=50))
    await store.transition(ACCOUNT, a.id, to=ApprovalStatus.WITHDRAWN, actor="alice")

    assert await store.pending_bytes(ACCOUNT) == 50


@pytest.mark.asyncio
async def test_delete_staging_keeps_the_record(store, agfs):
    record = await store.create(_record())
    staging = store.staging_path(ACCOUNT, record.id)
    await agfs.mkdir(staging)
    await agfs.write(f"{staging}/doc.md", b"# hi", auto_pathlock=False)

    await store.delete_staging(ACCOUNT, record.id)
    await store.delete_staging(ACCOUNT, record.id)  # idempotent

    assert await store.get(ACCOUNT, record.id) is not None
    names = [entry["name"] for entry in await agfs.ls(store.record_dir(ACCOUNT, record.id))]
    assert "artifact" not in names


def test_public_view_hides_internal_fields():
    view = _record().public_view()
    assert "params" not in view
    assert "staging" not in str(view)
    assert view["status"] == "pending"
    assert view["expires_at"].startswith("2026-12-06")


@pytest.mark.asyncio
async def test_unreadable_record_is_skipped_not_fatal(store, agfs):
    good = await store.create(_record(size=7))
    bad_id = "b" * 32
    await agfs.ensure_parent_dirs(store.record_path(ACCOUNT, bad_id))
    await agfs.write(store.record_path(ACCOUNT, bad_id), b"{not json", auto_pathlock=False)

    assert [r.id for r in await store.list(ACCOUNT)] == [good.id]
    assert await store.get(ACCOUNT, bad_id) is None
    assert await store.pending_bytes(ACCOUNT) == 7


@pytest.mark.asyncio
async def test_writes_leave_no_scratch_files(store, agfs):
    record = await store.create(_record())
    await store.transition(ACCOUNT, record.id, to=ApprovalStatus.APPROVED, actor="admin")

    names = [e["name"] for e in await agfs.ls(store.record_dir(ACCOUNT, record.id))]
    assert names == ["record.json"]


@pytest.mark.asyncio
async def test_creation_marker_round_trips(store):
    record = _record()
    await store.mark_created(ACCOUNT, record.id, now=NOW)
    assert await store.created_at_marker(ACCOUNT, record.id) == NOW
    assert await store.created_at_marker(ACCOUNT, "c" * 32) is None


@pytest.mark.asyncio
async def test_update_fields_requires_the_expected_status(store):
    record = await store.create(_record())
    await store.transition(ACCOUNT, record.id, to=ApprovalStatus.APPROVED, actor="admin")
    await store.transition(ACCOUNT, record.id, to=ApprovalStatus.COMMITTING)

    updated = await store.update_fields(
        ACCOUNT,
        record.id,
        expected=ApprovalStatus.COMMITTING,
        updates={"result_root_uri": "viking://resources/reports_1"},
    )

    assert updated.status is ApprovalStatus.COMMITTING
    assert updated.result_root_uri == "viking://resources/reports_1"
    with pytest.raises(ApprovalStateConflictError):
        await store.update_fields(
            ACCOUNT, record.id, expected=ApprovalStatus.PENDING, updates={"error": "x"}
        )
    with pytest.raises(ValueError):
        await store.update_fields(
            ACCOUNT, record.id, expected=ApprovalStatus.COMMITTING, updates={"status": "x"}
        )


def test_public_error_hides_internal_exception_text():
    from openviking.approval.commit import public_error
    from openviking_cli.exceptions import PermissionDeniedError

    assert "/local/acct" not in public_error(OSError("cannot write /local/acct/_system/x"))
    assert public_error(PermissionDeniedError("Submitter gone")) == "Submitter gone"
