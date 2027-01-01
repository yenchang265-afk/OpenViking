# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""End-to-end: an approved upload is committed through the normal pipeline."""

import pytest

from openviking.approval.commit import ApprovalCommitter
from openviking.approval.store import ApprovalStatus, ApprovalStore
from openviking.server.identity import RequestContext, Role
from openviking_cli.session.user_id import UserIdentifier


def _ctx(role: str) -> RequestContext:
    return RequestContext(user=UserIdentifier.the_default_user("test_user"), role=role)


ACCOUNT = _ctx(Role.USER).account_id


async def _enable(service, **settings) -> None:
    manager = service.resources._resource_processor.runtime_config_manager
    await manager.patch_account(ACCOUNT, {"approval": {"enabled": True, **settings}})


def _store(service) -> ApprovalStore:
    return ApprovalStore(service.viking_fs._async_agfs)


async def _held(service, path: str, **kwargs) -> str:
    result = await service.resources.add_resource(
        path=path, ctx=_ctx(Role.USER), wait=True, **kwargs
    )
    assert result["status"] == "pending_approval", result
    return result["approval_id"]


async def _approve(service, approval_id: str):
    await _store(service).transition(
        ACCOUNT, approval_id, to=ApprovalStatus.APPROVED, actor="admin"
    )
    return await ApprovalCommitter(_store(service), service.resources).commit(ACCOUNT, approval_id)


@pytest.mark.asyncio
async def test_approved_upload_is_committed_and_staging_removed(service, sample_markdown_file):
    await _enable(service)
    approval_id = await _held(service, str(sample_markdown_file), reason="notes")

    record = await _approve(service, approval_id)

    assert record.status is ApprovalStatus.COMMITTED, record.error
    assert record.result_root_uri.startswith("viking://resources/")
    assert await service.viking_fs.exists(record.result_root_uri, ctx=_ctx(Role.ROOT))
    names = [
        entry["name"]
        for entry in await service.viking_fs._async_agfs.ls(
            _store(service).record_dir(ACCOUNT, approval_id)
        )
    ]
    assert "artifact" not in names


@pytest.mark.asyncio
async def test_two_auto_named_approvals_never_overwrite_each_other(service, sample_markdown_file):
    await _enable(service)
    first = await _held(service, str(sample_markdown_file))
    second = await _held(service, str(sample_markdown_file))

    one = await _approve(service, first)
    two = await _approve(service, second)

    assert one.status is ApprovalStatus.COMMITTED, one.error
    assert two.status is ApprovalStatus.COMMITTED, two.error
    assert one.result_root_uri != two.result_root_uri
    assert await service.viking_fs.exists(one.result_root_uri, ctx=_ctx(Role.ROOT))
    assert await service.viking_fs.exists(two.result_root_uri, ctx=_ctx(Role.ROOT))


@pytest.mark.asyncio
async def test_exact_target_is_honoured(service, sample_markdown_file):
    await _enable(service)
    approval_id = await _held(
        service, str(sample_markdown_file), to="viking://resources/approved-notes"
    )

    record = await _approve(service, approval_id)

    assert record.status is ApprovalStatus.COMMITTED, record.error
    assert record.result_root_uri == "viking://resources/approved-notes"


@pytest.mark.asyncio
async def test_tags_and_metadata_survive_the_hold(service, sample_markdown_file):
    await _enable(service)
    approval_id = await _held(
        service,
        str(sample_markdown_file),
        tags=["team=search"],
        metadata={"doc_id": "r1"},
        metadata_mode="merge",
    )

    record = await _store(service).get(ACCOUNT, approval_id)
    options = ApprovalCommitter._ingest_options(record)

    assert options.search_tags == ["team=search"]
    assert options.metadata == {"doc_id": "r1"}
    assert options.metadata_mode == "merge"


@pytest.mark.asyncio
async def test_missing_staging_marks_commit_failed_and_can_retry(service, sample_markdown_file):
    await _enable(service)
    approval_id = await _held(service, str(sample_markdown_file))
    await _store(service).delete_staging(ACCOUNT, approval_id)

    failed = await _approve(service, approval_id)

    assert failed.status is ApprovalStatus.COMMIT_FAILED
    assert failed.error
    retried = await ApprovalCommitter(_store(service), service.resources).commit(
        ACCOUNT, approval_id
    )
    assert retried.status is ApprovalStatus.COMMIT_FAILED


@pytest.mark.asyncio
async def test_pending_record_cannot_be_committed(service, sample_markdown_file):
    from openviking.approval.errors import ApprovalStateConflictError

    await _enable(service)
    approval_id = await _held(service, str(sample_markdown_file))

    with pytest.raises(ApprovalStateConflictError):
        await ApprovalCommitter(_store(service), service.resources).commit(ACCOUNT, approval_id)


@pytest.mark.asyncio
async def test_concurrent_commit_of_one_record_is_refused(service, sample_markdown_file):
    from openviking.approval.commit import COMMIT_CLAIM
    from openviking_cli.exceptions import ConflictError

    await _enable(service)
    approval_id = await _held(service, str(sample_markdown_file))
    await _store(service).transition(ACCOUNT, approval_id, to=ApprovalStatus.APPROVED, actor="a")
    agfs = service.viking_fs._async_agfs
    claim = await agfs.pathlock_acquire_exact(
        f"{_store(service).record_dir(ACCOUNT, approval_id)}/{COMMIT_CLAIM}"
    )
    try:
        with pytest.raises(ConflictError):
            await ApprovalCommitter(_store(service), service.resources).commit(ACCOUNT, approval_id)
    finally:
        await agfs.pathlock_release(claim)


@pytest.mark.asyncio
async def test_recovery_finishes_approved_and_committing_records(service, sample_markdown_file):
    from openviking.approval.commit import recover_approved_commits

    await _enable(service)
    store = _store(service)
    approved = await _held(service, str(sample_markdown_file))
    crashed = await _held(service, str(sample_markdown_file))
    await store.transition(ACCOUNT, approved, to=ApprovalStatus.APPROVED, actor="admin")
    await store.transition(ACCOUNT, crashed, to=ApprovalStatus.APPROVED, actor="admin")
    await store.transition(ACCOUNT, crashed, to=ApprovalStatus.COMMITTING)

    finished = await recover_approved_commits(store, ApprovalCommitter(store, service.resources))

    assert finished == 2
    for approval_id in (approved, crashed):
        assert (await store.get(ACCOUNT, approval_id)).status is ApprovalStatus.COMMITTED


@pytest.mark.asyncio
async def test_post_process_failure_still_marks_committed(
    service, sample_markdown_file, monkeypatch
):
    await _enable(service)
    approval_id = await _held(service, str(sample_markdown_file))
    processor = service.resources._resource_processor
    original = processor.finish_prepared_resource

    async def release_then_fail(prepared, *, ctx, resource_lock=None, **kwargs):
        if resource_lock is not None:
            await service.viking_fs._async_agfs.pathlock_release(resource_lock)
        raise RuntimeError("semantic queue down")

    monkeypatch.setattr(processor, "finish_prepared_resource", release_then_fail)
    record = await _approve(service, approval_id)
    monkeypatch.setattr(processor, "finish_prepared_resource", original)

    assert record.status is ApprovalStatus.COMMITTED
    assert any("Post-processing failed" in warning for warning in record.warnings)
    assert not any("semantic queue down" in warning for warning in record.warnings)
    assert await service.viking_fs.exists(record.result_root_uri, ctx=_ctx(Role.ROOT))


@pytest.mark.asyncio
async def test_source_failure_is_commit_failed_and_frees_the_name(
    service, sample_markdown_file, monkeypatch
):
    await _enable(service)
    approval_id = await _held(service, str(sample_markdown_file))
    processor = service.resources._resource_processor

    async def broken(*_args, **_kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(processor, "_commit_directory_artifact_with_plan", broken)
    record = await _approve(service, approval_id)

    assert record.status is ApprovalStatus.COMMIT_FAILED
    assert "disk full" not in record.error  # internal details stay in server logs
    assert record.error
    assert record.result_root_uri
    assert not await service.viking_fs.exists(record.result_root_uri, ctx=_ctx(Role.ROOT))
    names = [
        e["name"]
        for e in await service.viking_fs._async_agfs.ls(
            _store(service).record_dir(ACCOUNT, approval_id)
        )
    ]
    assert "artifact" in names  # staging kept for a retry


@pytest.mark.asyncio
async def test_retry_never_merges_into_a_name_taken_meanwhile(
    service, sample_markdown_file, monkeypatch
):
    await _enable(service)
    approval_id = await _held(service, str(sample_markdown_file))
    processor = service.resources._resource_processor
    original = processor._commit_directory_artifact_with_plan

    async def broken(*_args, **_kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(processor, "_commit_directory_artifact_with_plan", broken)
    failed = await _approve(service, approval_id)
    monkeypatch.setattr(processor, "_commit_directory_artifact_with_plan", original)
    taken = await service.resources.add_resource(
        path=str(sample_markdown_file),
        ctx=_ctx(Role.ADMIN),
        to=failed.result_root_uri,
        wait=True,
    )
    assert taken["root_uri"] == failed.result_root_uri

    retried = await ApprovalCommitter(_store(service), service.resources).commit(
        ACCOUNT, approval_id
    )

    assert retried.status is ApprovalStatus.COMMITTED, retried.error
    assert retried.result_root_uri != failed.result_root_uri
    assert any("already exists" in warning for warning in retried.warnings)


@pytest.mark.asyncio
async def test_recovery_status_set_skips_commit_failed(service, sample_markdown_file):
    from openviking.approval.commit import RECOVERABLE
    from openviking.approval.errors import ApprovalStateConflictError

    await _enable(service)
    approval_id = await _held(service, str(sample_markdown_file))
    store = _store(service)
    await store.transition(ACCOUNT, approval_id, to=ApprovalStatus.APPROVED, actor="a")
    await store.transition(ACCOUNT, approval_id, to=ApprovalStatus.COMMIT_FAILED)

    with pytest.raises(ApprovalStateConflictError):
        await ApprovalCommitter(store, service.resources).commit(
            ACCOUNT, approval_id, allowed=RECOVERABLE
        )


class _Directory:
    def __init__(self, membership, groups=()):
        self.membership = membership
        self.groups = list(groups)

    async def get_user_membership(self, account_id, user_id):
        return self.membership

    async def get_user_group_ids(self, account_id, user_id):
        return self.groups


@pytest.mark.asyncio
async def test_deleted_submitter_cannot_be_committed(service, sample_markdown_file):
    await _enable(service)
    approval_id = await _held(service, str(sample_markdown_file))
    await _store(service).transition(ACCOUNT, approval_id, to=ApprovalStatus.APPROVED, actor="a")

    committer = ApprovalCommitter(_store(service), service.resources, _Directory(None))
    record = await committer.commit(ACCOUNT, approval_id)

    assert record.status is ApprovalStatus.COMMIT_FAILED
    assert "no longer exists" in record.error


@pytest.mark.asyncio
async def test_commit_identity_is_never_more_privileged(service, sample_markdown_file):
    await _enable(service)
    approval_id = await _held(service, str(sample_markdown_file))
    record = await _store(service).get(ACCOUNT, approval_id)

    committer = ApprovalCommitter(
        _store(service), service.resources, _Directory({"role": "admin"}, groups=["g2"])
    )
    ctx = await committer._current_submitter(record)

    assert ctx.role == Role.USER
    assert ctx.group_ids == ()


def test_resolve_target_rules():
    from types import SimpleNamespace

    from openviking.approval.commit import resolve_target

    saved = SimpleNamespace(result_root_uri="viking://resources/a_1")
    fresh = SimpleNamespace(result_root_uri="")
    frozen = {"resolved_root_uri": "viking://resources/a"}

    assert resolve_target(saved, {}, frozen) == ("viking://resources/a_1",) * 2
    assert resolve_target(fresh, {"to": ""}, frozen) == ("viking://resources/a",) * 2
    assert resolve_target(fresh, {"to": "viking://resources/a/"}, frozen) == (
        "viking://resources/a",
        "",
    )
    assert resolve_target(fresh, {"to": "viking://resources/b", "to_override": True}, frozen) == (
        "viking://resources/b",
        "",
    )
