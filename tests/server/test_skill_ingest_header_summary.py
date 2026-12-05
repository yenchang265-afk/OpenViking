# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""User skill installs summarize SKILL.md from its header instead of an LLM call."""

from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from openviking.server import skill_ingest
from openviking.server.identity import RequestContext, Role
from openviking.utils.skill_processor import SkillProcessor
from openviking_cli.exceptions import UnimplementedError
from openviking_cli.session.user_id import UserIdentifier


@pytest.fixture(autouse=True)
def _no_skill_history(monkeypatch):
    """Processor history bookkeeping is covered by its own tests."""
    import openviking.server.skill_history as history

    monkeypatch.setattr(history, "read_skill_history", AsyncMock(return_value=None))
    monkeypatch.setattr(history, "skill_package_hash", AsyncMock(return_value="hash"))
    monkeypatch.setattr(history, "record_skill_change", AsyncMock(return_value={}))


def _ctx() -> RequestContext:
    return RequestContext(user=UserIdentifier.the_default_user(), role=Role.ROOT)


@pytest.mark.asyncio
async def test_install_skills_summarizes_from_header(monkeypatch):
    add_skill = AsyncMock(return_value={"uri": "viking://agent/skills/demo"})
    service = SimpleNamespace(resources=SimpleNamespace(add_skill=add_skill))
    monkeypatch.setattr(skill_ingest, "get_service", lambda: service)

    @asynccontextmanager
    async def fake_source(data, **_):
        yield [(data, {"type": "api"})]

    monkeypatch.setattr(skill_ingest, "resolve_skill_source", fake_source)

    await skill_ingest.install_skills("---\nname: demo\n---", _ctx())

    assert add_skill.await_args.kwargs["summarize_from_header"] is True


@pytest.mark.asyncio
@pytest.mark.parametrize(("wait", "expect_background"), [(False, True), (True, False)])
async def test_install_skills_background_unless_waiting(monkeypatch, wait, expect_background):
    add_skill = AsyncMock(return_value={"task_id": "inline"})
    add_in_background = AsyncMock(return_value={"task_id": "bg"})
    service = SimpleNamespace(
        resources=SimpleNamespace(add_skill=add_skill, add_skill_in_background=add_in_background)
    )
    monkeypatch.setattr(skill_ingest, "get_service", lambda: service)

    @asynccontextmanager
    async def fake_source(data, **_):
        yield [(data, {"type": "api"})]

    monkeypatch.setattr(skill_ingest, "resolve_skill_source", fake_source)

    result = await skill_ingest.install_skills(
        "---\nname: demo\n---", _ctx(), wait=wait, background=True
    )

    assert result["task_id"] == ("bg" if expect_background else "inline")
    if expect_background:
        assert add_in_background.await_args.kwargs["summarize_from_header"] is True


def _processor_with_mocks():
    viking_fs = MagicMock()
    viking_fs.exists = AsyncMock(return_value=False)
    viking_fs._ensure_access = AsyncMock()
    # Fork vector backends do not support Item declarations.
    viking_fs._get_vector_store.return_value.catalog_execute = AsyncMock(
        side_effect=UnimplementedError("Item Search")
    )
    viking_fs._async_agfs.pathlock_acquire_tree = AsyncMock(return_value={"lease_ref": "t"})
    viking_fs._async_agfs.pathlock_release = AsyncMock()
    processor = SkillProcessor(vikingdb=None)
    processor._write_skill_content = AsyncMock()
    processor._enqueue_skill_package = AsyncMock()
    return processor, viking_fs


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("description", "expect_header"),
    [("Does the demo thing", True), ("", False), ("   ", False)],
)
async def test_header_summary_requires_description(description, expect_header):
    processor, viking_fs = _processor_with_mocks()

    await processor.process_skill(
        data={"name": "demo", "description": description, "content": "# Demo"},
        viking_fs=viking_fs,
        ctx=_ctx(),
        allow_local_path_resolution=False,
        summarize_from_header=True,
    )

    file_abstracts = processor._enqueue_skill_package.await_args.kwargs["file_abstracts"]
    assert (file_abstracts is not None) is expect_header
