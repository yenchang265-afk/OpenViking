# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""End-to-end: gated uploads are staged for approval and never committed."""

import pytest

from openviking.approval.errors import ApprovalRequiredError
from openviking.approval.store import ApprovalStatus, ApprovalStore
from openviking.server.identity import RequestContext, Role
from openviking_cli.session.user_id import UserIdentifier


def _ctx(role: str) -> RequestContext:
    return RequestContext(user=UserIdentifier.the_default_user("test_user"), role=role)


async def _set_policy(service, **settings) -> None:
    manager = service.resources._resource_processor.runtime_config_manager
    await manager.patch_account(
        _ctx(Role.USER).account_id, {"approval": {"enabled": True, **settings}}
    )


async def _resource_names(service) -> list[str]:
    entries = await service.viking_fs.ls("viking://resources", ctx=_ctx(Role.ROOT))
    return sorted(str(entry.get("name")) for entry in entries)


def _store(service) -> ApprovalStore:
    return ApprovalStore(service.viking_fs._async_agfs)


@pytest.mark.asyncio
async def test_gated_user_upload_is_held_not_committed(service, sample_markdown_file):
    await _set_policy(service)
    before = await _resource_names(service)

    result = await service.resources.add_resource(
        path=str(sample_markdown_file), ctx=_ctx(Role.USER), reason="q4 notes", wait=True
    )

    assert result["status"] == "pending_approval", result
    assert "root_uri" not in result
    assert await _resource_names(service) == before
    record = await _store(service).get(_ctx(Role.USER).account_id, result["approval_id"])
    assert record is not None
    assert record.status is ApprovalStatus.PENDING
    assert record.submitter_user_id == "test_user"
    assert record.file_count >= 1 and record.byte_size > 0
    assert record.params["request"]["reason"] == "q4 notes"
    staged = await service.viking_fs._async_agfs.ls(
        _store(service).staging_path(record.account_id, record.id)
    )
    assert staged, "staged artifact must exist"


@pytest.mark.asyncio
async def test_async_submission_reports_approval_required(service, sample_markdown_file):
    await _set_policy(service)

    result = await service.resources.add_resource(
        path=str(sample_markdown_file), ctx=_ctx(Role.USER), wait=False
    )

    assert result.get("approval_required") is True
    assert result.get("task_id")
    assert result["status"] == "pending_approval"
    assert "root_uri" not in result


@pytest.mark.asyncio
async def test_admin_upload_bypasses_the_gate(service, sample_markdown_file):
    await _set_policy(service)

    result = await service.resources.add_resource(
        path=str(sample_markdown_file), ctx=_ctx(Role.ADMIN), wait=True
    )

    assert result["status"] in {"success", "partial"}, result
    assert result["root_uri"].startswith("viking://resources/")
    assert await _store(service).list(_ctx(Role.ADMIN).account_id) == []


@pytest.mark.asyncio
async def test_disabled_policy_commits_normally(service, sample_markdown_file):
    await _set_policy(service, enabled=False)

    result = await service.resources.add_resource(
        path=str(sample_markdown_file), ctx=_ctx(Role.USER), wait=True
    )

    assert result["status"] in {"success", "partial"}, result
    assert result["root_uri"].startswith("viking://resources/")


@pytest.mark.asyncio
async def test_gated_user_cannot_create_a_watch(service):
    await _set_policy(service)

    with pytest.raises(ApprovalRequiredError) as raised:
        await service.resources.add_resource(
            path="https://example.com/feed.xml",
            ctx=_ctx(Role.USER),
            to="viking://resources/feed",
            watch_interval=60,
        )
    assert raised.value.code == "APPROVAL_REQUIRED"


@pytest.mark.asyncio
async def test_callers_cannot_smuggle_the_internal_flag(service, sample_markdown_file):
    from openviking_cli.exceptions import InvalidArgumentError

    with pytest.raises(InvalidArgumentError):
        await service.resources.add_resource(
            path=str(sample_markdown_file), ctx=_ctx(Role.USER), hold_for_approval=False
        )


_SKILL_MD = """---
name: approval-demo
description: Demo skill for the approval gate.
---

# Approval demo
"""


@pytest.mark.asyncio
async def test_gated_user_cannot_install_a_skill_yet(app, service):
    from openviking.server.skill_ingest import install_skills

    await _set_policy(service)

    with pytest.raises(ApprovalRequiredError):
        await install_skills(_SKILL_MD, _ctx(Role.USER), wait=True)


@pytest.mark.asyncio
async def test_skill_listing_and_admin_install_are_not_gated(app, service, tmp_path):
    from openviking.server.skill_ingest import install_skills

    await _set_policy(service)
    skill_dir = tmp_path / "approval-demo"
    skill_dir.mkdir()
    (skill_dir / "SKILL.md").write_text(_SKILL_MD)

    listed = await install_skills(
        skill_dir, _ctx(Role.USER), list_only=True, allow_local_path_resolution=True
    )
    assert listed
    installed = await install_skills(_SKILL_MD, _ctx(Role.ADMIN), wait=True)
    assert installed.get("status") != "error", installed


_RAW_TEXT = "# Board minutes\n\nConfidential: password=hunter2\n"


@pytest.mark.parametrize("wait", [True, False])
@pytest.mark.asyncio
async def test_gated_raw_content_is_held_without_crashing(service, wait):
    await _set_policy(service)
    before = await _resource_names(service)

    result = await service.resources.add_resource(path=_RAW_TEXT, ctx=_ctx(Role.USER), wait=wait)

    assert result["status"] == "pending_approval", result
    assert await _resource_names(service) == before


@pytest.mark.asyncio
async def test_record_never_stores_uploaded_text(service):
    import json

    await _set_policy(service)
    result = await service.resources.add_resource(path=_RAW_TEXT, ctx=_ctx(Role.USER), wait=True)

    store = _store(service)
    account = _ctx(Role.USER).account_id
    raw = await service.viking_fs._async_agfs.read(
        store.record_path(account, result["approval_id"])
    )
    text = raw.decode() if isinstance(raw, bytes) else str(raw)
    assert "hunter2" not in text
    assert "Board minutes" not in text
    record = json.loads(text)
    assert record["params"]["request"]["source"].startswith("inline content (sha256:")


@pytest.mark.asyncio
async def test_auto_named_uploads_freeze_the_callers_target(service, sample_markdown_file):
    await _set_policy(service)
    store = _store(service)
    account = _ctx(Role.USER).account_id

    first = await service.resources.add_resource(
        path=str(sample_markdown_file), ctx=_ctx(Role.USER), wait=True
    )
    second = await service.resources.add_resource(
        path=str(sample_markdown_file), ctx=_ctx(Role.USER), wait=True
    )

    for result in (first, second):
        request = (await store.get(account, result["approval_id"])).params["request"]
        # Never an exact ``to``: the commit must re-resolve with unique suffixes.
        assert request["to"] == ""


@pytest.mark.parametrize("key", ["hold_for_approval", "approval_hold", "approval_target"])
@pytest.mark.asyncio
async def test_internal_keys_are_reserved_in_args(service, sample_markdown_file, key):
    from openviking_cli.exceptions import InvalidArgumentError

    with pytest.raises(InvalidArgumentError):
        await service.resources.add_resource(
            path=str(sample_markdown_file), ctx=_ctx(Role.USER), args={key: False}
        )


@pytest.mark.asyncio
async def test_full_queue_is_refused_before_parsing(service, sample_markdown_file):
    from openviking.approval.errors import ApprovalQuotaExceededError

    await _set_policy(service)
    held = await service.resources.add_resource(
        path=str(sample_markdown_file), ctx=_ctx(Role.USER), wait=True
    )
    record = await _store(service).get(_ctx(Role.USER).account_id, held["approval_id"])
    await _set_policy(service, max_pending_bytes=record.byte_size)

    with pytest.raises(ApprovalQuotaExceededError):
        await service.resources.add_resource(
            path=str(sample_markdown_file), ctx=_ctx(Role.USER), wait=False
        )
