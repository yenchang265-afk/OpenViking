# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Terminal Work outcomes are group-committed per Task."""

import asyncio
from collections import Counter

import pytest
from sqlalchemy import event
from sqlalchemy.engine import Engine

from openviking.service.task.domain import TaskStatus, WorkState
from openviking.service.task.store_base import StoreOperationResult, WorkCompletion
from openviking.service.task.store_sqlite import SQLiteTaskWorkStore
from openviking.service.task.tracker import TaskTracker
from openviking.service.task.work_completion import WorkCompletionBatcher

pytest.importorskip("aiosqlite")

OWNER = {"account_id": "account", "user_id": "user"}


@pytest.fixture
async def tracker(tmp_path):
    tracker = TaskTracker(SQLiteTaskWorkStore(params={"path": str(tmp_path / "tasks.db")}))
    await tracker.load()
    try:
        yield tracker
    finally:
        await tracker.close()


async def _task_with_running_work(tracker: TaskTracker, count: int) -> list[str]:
    task = await tracker.create("add_resource", task_id="task-1", **OWNER)
    await tracker.start(task.task_id, **OWNER)
    work_ids = [f"w{index}" for index in range(count)]
    for work_id in work_ids:
        await tracker.register_work("task-1", work_id, "Embedding", **OWNER)
        await tracker.start_work("task-1", work_id, **OWNER)
    await tracker.complete("task-1", {"done": True}, **OWNER)
    return work_ids


class _Commits:
    def __init__(self):
        self.counts = Counter()

    def __enter__(self):
        event.listen(Engine, "commit", self._count)
        return self.counts

    def __exit__(self, *_exc):
        event.remove(Engine, "commit", self._count)

    def _count(self, *_args):
        self.counts["commit"] += 1


async def test_concurrent_completions_share_transactions(tracker):
    work_ids = await _task_with_running_work(tracker, 20)
    with _Commits() as commits:
        await asyncio.gather(
            *(tracker.mark_work_done("task-1", work_id, **OWNER) for work_id in work_ids)
        )
    # The first outcome is written alone; the rest join the following batch.
    assert commits["commit"] < len(work_ids)
    states = await tracker._store.get_works("task-1", set(work_ids), **OWNER)
    assert {work.state for work in states.values()} == {WorkState.DONE}
    task = await tracker.get("task-1", **OWNER)
    assert task is not None and task.status is TaskStatus.COMPLETED


async def test_lone_completion_is_written_immediately(tracker):
    (work_id,) = await _task_with_running_work(tracker, 1)
    with _Commits() as commits:
        await asyncio.wait_for(tracker.mark_work_done("task-1", work_id, **OWNER), timeout=5)
    assert commits["commit"] == 1
    task = await tracker.get("task-1", **OWNER)
    assert task is not None and task.status is TaskStatus.COMPLETED


async def test_failed_outcomes_keep_their_errors(tracker):
    work_ids = await _task_with_running_work(tracker, 3)
    await asyncio.gather(
        tracker.mark_work_done("task-1", work_ids[0], **OWNER),
        tracker.mark_work_failed("task-1", work_ids[1], "boom", **OWNER),
        tracker.mark_work_done("task-1", work_ids[2], vector_written=True, **OWNER),
    )
    works = await tracker._store.get_works("task-1", set(work_ids), **OWNER)
    assert works[work_ids[1]].state is WorkState.FAILED
    assert works[work_ids[1]].error == "boom"
    assert works[work_ids[1]].errors == ["boom"]
    assert works[work_ids[2]].context_count == 1
    task = await tracker.get("task-1", **OWNER)
    assert task is not None and task.status in (TaskStatus.COMPLETED, TaskStatus.FAILED)


async def test_finish_works_matches_finish_work_semantics(tracker):
    work_ids = await _task_with_running_work(tracker, 2)
    store = tracker._store
    results = await store.finish_works(
        "task-1",
        [
            WorkCompletion(work_id=work_ids[0], state=WorkState.DONE),
            WorkCompletion(work_id=work_ids[0], state=WorkState.DONE),
            WorkCompletion(work_id="missing", state=WorkState.DONE),
            WorkCompletion(work_id=work_ids[1], state=WorkState.DONE),
        ],
        **OWNER,
    )
    assert [result.is_applied for result in results] == [True, False, False, True]
    # The Task closes once; only the last applied outcome reports it.
    assert [result.terminal_task and result.terminal_task.status for result in results] == [
        None,
        None,
        None,
        TaskStatus.COMPLETED,
    ]
    with pytest.raises(ValueError):
        await store.finish_works(
            "task-1", [WorkCompletion(work_id="x", state=WorkState.RUNNING)], **OWNER
        )


async def test_cancelling_task_records_cancelled_outcomes(tracker):
    work_ids = await _task_with_running_work(tracker, 2)
    task = await tracker.get("task-1", **OWNER)
    assert task is not None
    await tracker.cancel("task-1", **OWNER)
    await asyncio.gather(*(tracker.mark_work_done("task-1", w, **OWNER) for w in work_ids))
    works = await tracker._store.get_works("task-1", set(work_ids), **OWNER)
    assert {work.state for work in works.values()} == {WorkState.CANCELLED}


async def test_failing_batch_is_retried_singly():
    calls = []

    async def finish_works(task_id, completions, *, account_id, user_id):
        calls.append([completion.work_id for completion in completions])
        if any(completion.work_id == "bad" for completion in completions):
            raise RuntimeError("bad row")
        return [StoreOperationResult.applied() for _ in completions]

    batcher = WorkCompletionBatcher(finish_works)
    release = asyncio.Event()
    original = finish_works

    async def gated(task_id, completions, **kwargs):
        if completions[0].work_id == "first":
            await release.wait()
        return await original(task_id, completions, **kwargs)

    batcher._finish_works = gated
    submit = lambda work_id: batcher.submit(  # noqa: E731
        "task-1", WorkCompletion(work_id=work_id, state=WorkState.DONE), **OWNER
    )
    first = asyncio.create_task(submit("first"))
    await asyncio.sleep(0)
    rest = [asyncio.create_task(submit(work_id)) for work_id in ("ok-1", "bad", "ok-2")]
    await asyncio.sleep(0)
    release.set()

    assert (await first).is_applied
    outcomes = await asyncio.gather(*rest, return_exceptions=True)
    assert outcomes[0].is_applied and outcomes[2].is_applied
    assert isinstance(outcomes[1], RuntimeError)
    assert calls == [["first"], ["ok-1", "bad", "ok-2"], ["ok-1"], ["bad"], ["ok-2"]]


async def test_cancelled_submitter_does_not_cancel_the_write():
    written = []
    started, release = asyncio.Event(), asyncio.Event()

    async def finish_works(task_id, completions, *, account_id, user_id):
        started.set()
        await release.wait()
        written.extend(completion.work_id for completion in completions)
        return [StoreOperationResult.applied() for _ in completions]

    batcher = WorkCompletionBatcher(finish_works)
    submitter = asyncio.create_task(
        batcher.submit("task-1", WorkCompletion(work_id="w", state=WorkState.DONE), **OWNER)
    )
    await started.wait()
    submitter.cancel()
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await submitter
    for _ in range(10):
        await asyncio.sleep(0)
    assert written == ["w"]
    assert batcher._groups == {}
