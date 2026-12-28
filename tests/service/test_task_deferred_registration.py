# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Child Work enqueued by a running parent is registered in one batch."""

import asyncio
import contextvars
from collections import Counter
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import event
from sqlalchemy.engine import Engine

from openviking.pyagfs import AsyncAGFSClient
from openviking.service.task.domain import TaskStatus, WorkState
from openviking.service.task.queue_middleware import TaskWorkQueueMiddleware
from openviking.service.task.store_file import WorkRecord
from openviking.service.task.store_sqlite import SQLiteTaskWorkStore
from openviking.service.task.tracker import TaskTracker, set_task_tracker
from openviking.service.task.work_index import (
    TaskWorkRejected,
    bind_task_context,
    extract_task_metadata,
    get_enqueued_work_ids,
)
from openviking.storage.queuefs.named_queue import DequeueHandlerBase, NamedQueue
from openviking.storage.queuefs.process_result import ProcessOutcome, ProcessResult

pytest.importorskip("aiosqlite")

OWNER = {"account_id": "account", "user_id": "user"}


@pytest.fixture
async def queues(tmp_path, monkeypatch):
    tracker = TaskTracker(SQLiteTaskWorkStore(params={"path": str(tmp_path / "tasks.db")}))
    await tracker.load()
    set_task_tracker(tracker)
    transport = AsyncMock(spec=AsyncAGFSClient)
    transport.write.return_value = "message-1"

    async def read(path):
        if path.endswith("/status"):
            return b'{"pending":0,"processing":0}'
        return b"0"

    transport.read.side_effect = read
    monkeypatch.setattr(
        "openviking.storage.queuefs.named_queue.AsyncAGFSClient", lambda _client: transport
    )
    parent = NamedQueue(object(), "/semantic", "Semantic", middlewares=[TaskWorkQueueMiddleware()])
    child = NamedQueue(object(), "/embedding", "Embedding", middlewares=[TaskWorkQueueMiddleware()])
    try:
        yield tracker, parent, child, transport
    finally:
        set_task_tracker(None)
        await tracker.close()


def _last_message(transport) -> dict:
    return {"id": "message-1", "data": transport.write.await_args.args[1].decode()}


async def _parent_message(tracker, parent, transport) -> dict:
    task = await tracker.create("add_resource", task_id="task-1", **OWNER)
    await tracker.start(task.task_id, **OWNER)
    with bind_task_context("task-1", "account", "user"):
        await parent.enqueue({"kind": "parent"})
    # Record the result now; the Task completes once every Work closes.
    await tracker.complete("task-1", {"done": True}, **OWNER)
    return _last_message(transport)


def get_enqueued_work_ids_from(message: dict) -> str:
    metadata = extract_task_metadata(message)
    assert metadata is not None
    return metadata.work_id


async def _stored_states(tracker, work_ids) -> dict[str, WorkState]:
    # Read the Store directly: TaskTracker readers flush pending batches first.
    works = await tracker._store.get_works("task-1", set(work_ids), **OWNER)
    return {work_id: work.state for work_id, work in works.items()}


async def test_children_register_in_one_transaction_before_parent_settles(queues):
    tracker, parent, child, transport = queues
    message = await _parent_message(tracker, parent, transport)
    unregistered_during_handler = []

    child_ids = []

    class Parent(DequeueHandlerBase):
        async def on_dequeue(self, data):
            for index in range(5):
                await child.enqueue({"kind": "child", "index": index})
            child_ids.extend(get_enqueued_work_ids("Embedding"))
            unregistered_during_handler.append(await _stored_states(tracker, child_ids))
            return ProcessResult.success()

    parent.set_dequeue_handler(Parent())
    commits = Counter()

    def count(*_args):
        commits["commit"] += 1

    event.listen(Engine, "commit", count)
    try:
        result = await parent.process_dequeued(message)
    finally:
        event.remove(Engine, "commit", count)

    assert result.outcome is ProcessOutcome.SUCCESS
    assert unregistered_during_handler == [{}]
    # start_work, one batch for five children, then the parent's outcome.
    assert commits["commit"] == 3
    assert await _stored_states(tracker, child_ids) == dict.fromkeys(child_ids, WorkState.PENDING)
    task = await tracker.get("task-1", **OWNER)
    assert task is not None and task.status is TaskStatus.RUNNING


async def test_tracker_reads_inside_handler_see_deferred_children(queues):
    tracker, parent, child, transport = queues
    message = await _parent_message(tracker, parent, transport)
    seen = []

    class Parent(DequeueHandlerBase):
        async def on_dequeue(self, data):
            await child.enqueue({"kind": "child"})
            (work_id,) = get_enqueued_work_ids("Embedding")
            seen.append(await tracker.get_work_state("task-1", work_id, **OWNER))
            with pytest.raises(TimeoutError):
                await tracker.wait_for_work("task-1", [work_id], timeout=0.05, **OWNER)
            return ProcessResult.success()

    parent.set_dequeue_handler(Parent())
    assert (await parent.process_dequeued(message)).outcome is ProcessOutcome.SUCCESS
    assert seen == [WorkState.PENDING]


async def test_child_delivered_before_batch_keeps_its_outcome(queues):
    tracker, parent, child, transport = queues
    message = await _parent_message(tracker, parent, transport)
    enqueued, child_done = asyncio.Event(), asyncio.Event()
    child_message = {}

    class Parent(DequeueHandlerBase):
        async def on_dequeue(self, data):
            await child.enqueue({"kind": "child"})
            child_message.update(_last_message(transport))
            enqueued.set()
            await asyncio.wait_for(child_done.wait(), timeout=5)
            return ProcessResult.success()

    class Child(DequeueHandlerBase):
        async def on_dequeue(self, data):
            return ProcessResult.success()

    parent.set_dequeue_handler(Parent())
    child.set_dequeue_handler(Child())
    running = asyncio.create_task(parent.process_dequeued(message))
    await asyncio.wait_for(enqueued.wait(), timeout=5)
    # The child is delivered before its parent flushes the registration batch.
    assert (await child.process_dequeued(child_message)).outcome is ProcessOutcome.SUCCESS
    child_done.set()
    assert (await running).outcome is ProcessOutcome.SUCCESS

    child_id = get_enqueued_work_ids_from(child_message)
    # The batch insert saw the row start_work recreated and left it DONE.
    assert await _stored_states(tracker, [child_id]) == {child_id: WorkState.DONE}
    task = await tracker.get("task-1", **OWNER)
    assert task is not None and task.status is TaskStatus.COMPLETED


async def test_enqueue_after_parent_settled_registers_immediately(queues):
    tracker, parent, child, transport = queues
    message = await _parent_message(tracker, parent, transport)
    handler_context = []

    class Parent(DequeueHandlerBase):
        async def on_dequeue(self, data):
            handler_context.append(contextvars.copy_context())
            return ProcessResult.success()

    parent.set_dequeue_handler(Parent())
    assert (await parent.process_dequeued(message)).outcome is ProcessOutcome.SUCCESS
    task = await tracker.get("task-1", **OWNER)
    assert task is not None and task.status is TaskStatus.COMPLETED

    # A straggler the handler left behind runs in its (now closed) context.
    straggler = asyncio.create_task(
        child.enqueue({"kind": "late"}), context=handler_context[0].copy()
    )
    with pytest.raises(TaskWorkRejected):
        await straggler
    # The eager path registers before enqueueing, so the finished Task rejects it.
    transport.write.assert_awaited()
    assert "late" not in transport.write.await_args.args[1].decode()


async def test_add_works_reports_duplicates_and_closed_tasks(queues):
    tracker, _parent, _child, _transport = queues
    task = await tracker.create("add_resource", task_id="task-1", **OWNER)
    await tracker.start(task.task_id, **OWNER)
    store = tracker._store

    def work(work_id: str) -> WorkRecord:
        return WorkRecord(work_id=work_id, task_id="task-1", queue_name="Embedding", **OWNER)

    first = await store.add_works("task-1", [work("a"), work("b")], **OWNER)
    assert [r.is_applied for r in first] == [True, True]
    second = await store.add_works("task-1", [work("b"), work("c"), work("c")], **OWNER)
    assert [r.is_applied for r in second] == [False, True, False]
    assert sorted(await _stored_states(tracker, ["a", "b", "c"])) == ["a", "b", "c"]

    with pytest.raises(ValueError):
        await store.add_works(
            "task-1",
            [WorkRecord(work_id="x", task_id="other", queue_name="Embedding", **OWNER)],
            **OWNER,
        )

    await tracker.cancel("task-1", **OWNER)
    closed = await store.add_works("task-1", [work("d")], **OWNER)
    assert not closed[0].is_applied and not closed[0].accepted
    missing = await store.add_works(
        "task-2",
        [WorkRecord(work_id="e", task_id="task-2", queue_name="Embedding", **OWNER)],
        **OWNER,
    )
    assert not missing[0].is_applied


async def test_child_of_task_cancelled_before_batch_is_cancelled_on_delivery(queues):
    tracker, parent, child, transport = queues
    message = await _parent_message(tracker, parent, transport)
    child_message = {}
    ran = []

    class Parent(DequeueHandlerBase):
        async def on_dequeue(self, data):
            await child.enqueue({"kind": "child"})
            child_message.update(_last_message(transport))
            # Cancellation lands after the enqueue but before the batch flush.
            await tracker.cancel("task-1", **OWNER)
            return ProcessResult.success()

    class Child(DequeueHandlerBase):
        async def on_dequeue(self, data):
            ran.append(data)
            return ProcessResult.success()

    parent.set_dequeue_handler(Parent())
    child.set_dequeue_handler(Child())
    await parent.process_dequeued(message)
    child_id = get_enqueued_work_ids_from(child_message)
    # The closing Task rejected the batch, so the child has no row ...
    assert await _stored_states(tracker, [child_id]) == {}

    # ... and its delivery takes the cancellation path without running.
    result = await child.process_dequeued(child_message)
    assert result.outcome is ProcessOutcome.CANCELLED
    assert ran == []
    task = await tracker.get("task-1", **OWNER)
    assert task is not None and task.status is TaskStatus.CANCELLED
