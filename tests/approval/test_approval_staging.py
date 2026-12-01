# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Holding a parsed upload in approval staging instead of committing it."""

from types import SimpleNamespace

import pytest

from openviking.approval.errors import ApprovalQuotaExceededError
from openviking.approval.staging import ApprovalHold
from openviking.approval.store import ApprovalStatus, ApprovalStore
from openviking.config.account_config import AccountApprovalConfig
from openviking.parse.output import ParseArtifactRef
from openviking.pyagfs.async_client import AsyncAGFSClient
from openviking.pyagfs.exceptions import AGFSNotFoundError
from openviking.server.identity import RequestContext, Role
from openviking.utils.agfs_utils import RagfsBindingConfig, create_agfs_client
from openviking.utils.resource_processor import StagedParse
from openviking_cli.session.user_id import UserIdentifier
from openviking_cli.utils.config.agfs_config import AGFSConfig

ACCOUNT = "acct"
TEMP_ROOT = "viking://temp/alice/11291200_abcdef"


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
def ctx() -> RequestContext:
    return RequestContext(user=UserIdentifier(ACCOUNT, "alice"), role=Role.USER)


def _uri_to_path(uri: str, ctx: RequestContext) -> str:
    return f"/local/{ctx.account_id}/" + uri.removeprefix("viking://")


async def _write_temp_tree(agfs, files: dict[str, bytes]) -> str:
    root = _uri_to_path(TEMP_ROOT, SimpleNamespace(account_id=ACCOUNT))
    for rel, content in files.items():
        await agfs.ensure_parent_dirs(f"{root}/{rel}")
        await agfs.write(f"{root}/{rel}", content, auto_pathlock=False)
    return root


def _staged(result_extra: dict | None = None) -> StagedParse:
    ref = ParseArtifactRef(backend="agfs", root=TEMP_ROOT, root_type="dir")
    return StagedParse(
        result={
            "status": "success",
            "errors": [],
            "source_path": "report.pdf",
            "root_uri": "viking://resources/report",
            "temp_uri": f"{TEMP_ROOT}/report",
            **(result_extra or {}),
        },
        parse_result=SimpleNamespace(
            artifact_ref=ref,
            temp_dir_path=TEMP_ROOT,
            source_format="pdf",
            source_path="report.pdf",
        ),
        context_tree=SimpleNamespace(
            _candidate_uri="viking://resources/report", _root_is_file=False
        ),
        output_store=None,
        artifact_ref=ref,
        root_is_file=False,
        parse_failures=[],
        kwargs={"build_index": True},
    )


def _hold(agfs, policy=None, cleaned=None, **request):
    async def cleanup(staged, ctx):
        if cleaned is not None:
            cleaned.append(staged.artifact_ref.root)
        await agfs.rm(_uri_to_path(staged.artifact_ref.root, ctx), recursive=True, force=True)

    return ApprovalHold(
        store=ApprovalStore(agfs),
        agfs=agfs,
        policy=policy or AccountApprovalConfig(enabled=True),
        uri_to_path=_uri_to_path,
        cleanup_artifact=cleanup,
        origin="cli",
        request={"path": "report.pdf", "to": "viking://resources/report", "tags": ["q4"]},
        **request,
    )


@pytest.mark.asyncio
async def test_stage_moves_artifact_and_records_pending(agfs, ctx):
    temp_path = await _write_temp_tree(
        agfs,
        {"report/a.md": b"hello", "report/b.md": b"world!", ".artifact_manifest.json": b"{}"},
    )
    cleaned: list[str] = []
    hold = _hold(agfs, cleaned=cleaned, task_id="task-1")

    result = await hold.stage(_staged(), ctx)

    assert result["status"] == "pending_approval"
    approval_id = result["approval_id"]
    record = await hold.store.get(ACCOUNT, approval_id)
    assert record.status is ApprovalStatus.PENDING
    assert record.submitter_user_id == "alice"
    assert record.task_id == "task-1"
    assert record.byte_size == 13 and record.file_count == 2
    assert record.requested_target == "viking://resources/report"
    assert record.params["request"]["tags"] == ["q4"]
    assert record.params["submitter"] == {"role": "user", "group_ids": []}
    assert record.params["staged"]["artifact_ref"]["root"] == TEMP_ROOT
    assert record.params["staged"]["resolved_root_uri"] == "viking://resources/report"
    staging = hold.store.staging_path(ACCOUNT, approval_id)
    assert await agfs.read(f"{staging}/report/a.md") == b"hello"
    assert cleaned == [TEMP_ROOT]
    with pytest.raises(AGFSNotFoundError):
        await agfs.stat(temp_path)
    assert "root_uri" not in result


@pytest.mark.asyncio
async def test_quota_refuses_and_cleans_temp(agfs, ctx):
    await _write_temp_tree(agfs, {"report/a.md": b"x" * 64})
    cleaned: list[str] = []
    hold = _hold(
        agfs, policy=AccountApprovalConfig(enabled=True, max_pending_bytes=10), cleaned=cleaned
    )

    with pytest.raises(ApprovalQuotaExceededError) as raised:
        await hold.stage(_staged(), ctx)

    assert raised.value.code == "APPROVAL_QUOTA_EXCEEDED"
    assert cleaned == [TEMP_ROOT]
    assert await hold.store.list(ACCOUNT) == []


@pytest.mark.asyncio
async def test_quota_counts_existing_pending(agfs, ctx):
    await _write_temp_tree(agfs, {"report/a.md": b"x" * 6})
    hold = _hold(agfs, policy=AccountApprovalConfig(enabled=True, max_pending_bytes=10))
    await hold.stage(_staged(), ctx)

    await _write_temp_tree(agfs, {"report/a.md": b"y" * 6})
    with pytest.raises(ApprovalQuotaExceededError):
        await hold.stage(_staged(), ctx)


@pytest.mark.asyncio
async def test_partial_import_keeps_failure_details(agfs, ctx):
    await _write_temp_tree(agfs, {"report/a.md": b"ok"})
    hold = _hold(agfs)
    staged = _staged({"status": "partial", "import_complete": False})
    staged = StagedParse(**{**staged.__dict__, "parse_failures": [{"path": "b.md"}]})

    result = await hold.stage(staged, ctx)

    record = await hold.store.get(ACCOUNT, result["approval_id"])
    assert record.params["staged"]["parse_failures"] == [{"path": "b.md"}]
    assert result["import_complete"] is False


@pytest.mark.asyncio
async def test_failed_copy_leaves_no_record(agfs, ctx, monkeypatch):
    await _write_temp_tree(agfs, {"report/a.md": b"ok"})
    hold = _hold(agfs)

    async def broken_cp(*_args, **_kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(agfs, "cp", broken_cp)
    with pytest.raises(OSError):
        await hold.stage(_staged(), ctx)

    assert await hold.store.list(ACCOUNT) == []


@pytest.mark.asyncio
async def test_non_agfs_artifact_is_rejected(agfs, ctx):
    hold = _hold(agfs)
    staged = _staged()
    local_ref = ParseArtifactRef(backend="local", root="/tmp/x", root_type="dir")
    staged = StagedParse(**{**staged.__dict__, "artifact_ref": local_ref})
    staged.parse_result.artifact_ref = local_ref

    with pytest.raises(RuntimeError, match="AGFS"):
        await hold.stage(staged, ctx)


def test_hold_flag_survives_queue_serialization():
    from openviking.storage.queuefs.add_resource_msg import AddResourceMsg

    msg = AddResourceMsg(
        task_id="t1",
        root_uri="viking://resources/a",
        account_id=ACCOUNT,
        user_id="alice",
        role="user",
        path="a.md",
        hold_for_approval=True,
    )

    assert AddResourceMsg.from_dict(msg.to_dict()).hold_for_approval is True
    assert (
        AddResourceMsg.from_dict({**msg.to_dict(), "hold_for_approval": False}).hold_for_approval
        is False
    )
