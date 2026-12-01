# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""The parse/commit seam that the approval gate sits on.

``process_resource`` must hand everything Phase 3.5 needs to
``_commit_staged_parse`` and must never reach it when parsing ends early.
"""

from unittest.mock import AsyncMock

import pytest

from openviking.server.identity import RequestContext, Role
from openviking.utils.resource_processor import ResourceProcessor, StagedParse
from openviking_cli.session.user_id import UserIdentifier


class _FakeVikingDB:
    def get_embedder(self):
        return None


@pytest.fixture
def ctx() -> RequestContext:
    return RequestContext(user=UserIdentifier("account-1", "user-1"), role=Role.USER)


def _staged(result: dict) -> StagedParse:
    return StagedParse(
        result=result,
        parse_result=object(),
        context_tree=object(),
        output_store=None,
        artifact_ref=None,
        root_is_file=False,
        parse_failures=[],
        kwargs={"build_index": True},
    )


@pytest.mark.asyncio
async def test_early_parse_result_skips_commit(monkeypatch, ctx):
    processor = ResourceProcessor(_FakeVikingDB())
    early = {"status": "error", "errors": ["Parse failed: no content generated"]}
    monkeypatch.setattr(processor, "_parse_to_artifact", AsyncMock(return_value=early))
    commit = AsyncMock()
    monkeypatch.setattr(processor, "_commit_staged_parse", commit)

    result = await processor.process_resource(path="https://example.com/a.md", ctx=ctx)

    assert result is early
    commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_staged_parse_is_committed_with_request_options(monkeypatch, ctx):
    processor = ResourceProcessor(_FakeVikingDB())
    staged = _staged({"status": "success", "errors": [], "root_uri": "viking://resources/a"})
    parse = AsyncMock(return_value=staged)
    committed = {"status": "success", "root_uri": "viking://resources/a"}
    commit = AsyncMock(return_value=committed)
    monkeypatch.setattr(processor, "_parse_to_artifact", parse)
    monkeypatch.setattr(processor, "_commit_staged_parse", commit)
    lock = {"lease": "held"}

    async def validator(_uri: str, _ctx: RequestContext) -> None:
        return None

    result = await processor.process_resource(
        path="https://example.com/a.md",
        ctx=ctx,
        to="viking://resources/a",
        summarize=True,
        target_validator=validator,
        target_was_reserved=True,
        defer_post_processing=True,
        resource_lock=lock,
        to_is_directory=True,
        build_index=False,
    )

    assert result is committed
    parse_kwargs = parse.await_args.kwargs
    assert parse_kwargs["to"] == "viking://resources/a"
    assert parse_kwargs["to_is_directory"] is True
    # Transport-only options are consumed before parsing and never reach parsers.
    assert "defer_post_processing" not in parse_kwargs["kwargs"]
    assert "resource_lock" not in parse_kwargs["kwargs"]
    assert "to_is_directory" not in parse_kwargs["kwargs"]
    assert parse_kwargs["kwargs"]["build_index"] is False

    commit_args = commit.await_args
    assert commit_args.args == (staged,)
    assert commit_args.kwargs["preacquired_lock"] is lock
    assert commit_args.kwargs["defer_post_processing"] is True
    assert commit_args.kwargs["summarize"] is True
    assert commit_args.kwargs["target_validator"] is validator
    assert commit_args.kwargs["target_was_reserved"] is True


def test_staged_parse_is_immutable():
    staged = _staged({"status": "success"})
    with pytest.raises(AttributeError):
        staged.root_is_file = True  # type: ignore[misc]
