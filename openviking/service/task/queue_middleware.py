# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Bridge QueueFS lifecycle events to Store-authoritative Task Work."""

import asyncio
from typing import TYPE_CHECKING

from openviking.observability.task_usage import UsageCollector, bind_usage
from openviking.service.task.store_base import (
    StoreOperationCode,
    StoreOperationResult,
    WorkRegistration,
)
from openviking.service.task.tracker_concurrency import KeyedAsyncLockPool, run_to_completion
from openviking.service.task.work_index import (
    DeferredWorkRegistrations,
    TaskWorkRejected,
    bind_deferred_work_registrations,
    bind_task_context,
    extract_task_metadata,
    get_deferred_work_registrations,
    prepare_task_payload,
    record_enqueued_work,
)
from openviking.storage.queuefs.process_result import ProcessOutcome, ProcessResult
from openviking.storage.queuefs.queue_middleware import (
    ClearContext,
    ClearNext,
    EnqueueContext,
    EnqueueNext,
    ProcessContext,
    ProcessNext,
    QueueMiddleware,
)
from openviking_cli.utils.logger import get_logger

if TYPE_CHECKING:
    from openviking.service.task.tracker import TaskTracker
    from openviking.service.task.work_index import QueueTaskMetadata

logger = get_logger(__name__)


class TaskWorkQueueMiddleware(QueueMiddleware):
    """Map tracked queue deliveries to semantic TaskTracker operations."""

    def __init__(self) -> None:
        self._enqueue_locks = KeyedAsyncLockPool()

    @property
    def _tracker(self) -> "TaskTracker":
        from openviking.service.task.tracker import get_task_tracker

        return get_task_tracker()

    async def enqueue(self, ctx: EnqueueContext, call_next: EnqueueNext) -> str:
        if not isinstance(ctx.payload, dict):
            return await call_next(ctx)
        ctx.payload, metadata = prepare_task_payload(ctx.payload)
        ctx.work_id = metadata.work_id if metadata is not None else None
        if metadata is None:
            return await call_next(ctx)
        if not metadata.account_id or not metadata.user_id:
            raise TaskWorkRejected(f"Task {metadata.task_id} work is missing owner metadata")

        key = (metadata.account_id, metadata.user_id, metadata.task_id, metadata.work_id)
        async with self._enqueue_locks.acquire(key):
            deferred = get_deferred_work_registrations()
            if deferred is not None and deferred.accepts(metadata):
                return await self._enqueue_deferred(ctx, call_next, metadata, deferred)
            return await self._enqueue_registered(ctx, call_next, metadata)

    async def _enqueue_deferred(
        self,
        ctx: EnqueueContext,
        call_next: EnqueueNext,
        metadata: "QueueTaskMetadata",
        deferred: DeferredWorkRegistrations,
    ) -> str:
        """Enqueue a child of the running parent Work; register it in the parent's batch.

        The parent keeps the Task open until it settles, and it flushes the batch
        before that, so the child's row only has to exist by then. A consumer
        that dequeues the child first recreates the row in ``start_work``.
        """
        owner = {"account_id": metadata.account_id, "user_id": metadata.user_id}
        try:
            message_id = await call_next(ctx)
        except BaseException as exc:
            if ctx.committed:
                await self._defer_registration(deferred, metadata, ctx.queue)
            elif not isinstance(exc, asyncio.CancelledError):
                # Record the failed enqueue like the eager path does.
                failure_message = str(exc) or type(exc).__name__

                async def record_failure() -> None:
                    registration = await self._tracker.register_work(
                        metadata.task_id, metadata.work_id, ctx.queue, **owner
                    )
                    if registration is WorkRegistration.CREATED:
                        await self._tracker.mark_work_failed(
                            metadata.task_id, metadata.work_id, failure_message, **owner
                        )
                        record_enqueued_work(ctx.queue, metadata.work_id)

                await run_to_completion(record_failure)
            raise
        if ctx.committed:
            await self._defer_registration(deferred, metadata, ctx.queue)
        return message_id

    async def _defer_registration(
        self,
        deferred: DeferredWorkRegistrations,
        metadata: "QueueTaskMetadata",
        queue_name: str,
    ) -> None:
        if not deferred.add(queue_name, metadata.work_id):
            # The parent already settled; nothing will flush this child later.
            await run_to_completion(
                lambda: self._tracker.register_work(
                    metadata.task_id,
                    metadata.work_id,
                    queue_name,
                    account_id=metadata.account_id,
                    user_id=metadata.user_id,
                )
            )
        record_enqueued_work(queue_name, metadata.work_id)

    async def _enqueue_registered(
        self,
        ctx: EnqueueContext,
        call_next: EnqueueNext,
        metadata: "QueueTaskMetadata",
    ) -> str:
        registration = WorkRegistration.REJECTED

        async def register() -> None:
            nonlocal registration
            registration = await self._tracker.register_work(
                metadata.task_id,
                metadata.work_id,
                ctx.queue,
                account_id=metadata.account_id,
                user_id=metadata.user_id,
            )

        try:
            await run_to_completion(register)
            if registration is WorkRegistration.REJECTED:
                raise TaskWorkRejected(
                    f"Task {metadata.task_id} is unavailable; rejected work for {ctx.queue}"
                )
            message_id = await call_next(ctx)
        except BaseException as exc:
            if ctx.committed:
                record_enqueued_work(ctx.queue, metadata.work_id)
            elif registration is WorkRegistration.CREATED:
                if isinstance(exc, asyncio.CancelledError):
                    await run_to_completion(
                        lambda: self._tracker.discard_work(
                            metadata.task_id,
                            metadata.work_id,
                            account_id=metadata.account_id,
                            user_id=metadata.user_id,
                        )
                    )
                else:
                    failure_message = str(exc) or type(exc).__name__
                    await run_to_completion(
                        lambda: self._tracker.mark_work_failed(
                            metadata.task_id,
                            metadata.work_id,
                            failure_message,
                            account_id=metadata.account_id,
                            user_id=metadata.user_id,
                        )
                    )
                    record_enqueued_work(ctx.queue, metadata.work_id)
            # Existing Work may still own a delivery; leave its outcome to
            # the consumer rather than changing it on an enqueue failure.
            raise

        if ctx.committed:
            record_enqueued_work(ctx.queue, metadata.work_id)
        elif registration is WorkRegistration.CREATED:
            await run_to_completion(
                lambda: self._tracker.discard_work(
                    metadata.task_id,
                    metadata.work_id,
                    account_id=metadata.account_id,
                    user_id=metadata.user_id,
                )
            )
        return message_id

    async def process(self, ctx: ProcessContext, call_next: ProcessNext) -> ProcessResult:
        metadata = extract_task_metadata(ctx.message)
        if metadata is None:
            return await call_next(ctx)
        if not metadata.account_id or not metadata.user_id:
            raise TaskWorkRejected(f"Task {metadata.task_id} work is missing owner metadata")

        owner = {"account_id": metadata.account_id, "user_id": metadata.user_id}
        started: StoreOperationResult | None = None
        registering = False
        handler_raised = False

        async def start() -> None:
            nonlocal started
            started = await self._tracker.start_work(
                metadata.task_id,
                metadata.work_id,
                queue_name=ctx.queue,
                **owner,
            )

        try:
            # Keep the admission result even if cancellation arrives during its commit.
            await run_to_completion(start)
            assert started is not None
            if not started.is_applied:
                if started.code in (
                    StoreOperationCode.ALREADY_CANCELLED,
                    StoreOperationCode.NOT_FOUND,
                ):
                    result = await ctx.cancel()
                    await self._persist_result(metadata, result)
                    return result
                if started.code is StoreOperationCode.ALREADY_TERMINAL:
                    if ctx.queue in ("Semantic", "ContentWrite"):
                        result = await ctx.cancel()
                        if result.outcome is ProcessOutcome.RETRY:
                            return result
                    await self._tracker.settle_work(metadata.task_id, metadata.work_id, **owner)
                    return ProcessResult.success()
                if started.code is StoreOperationCode.WORK_NOT_OPEN:
                    return ProcessResult.success()
                raise TaskWorkRejected(started.message or started.code.value)
            enqueued_work: list[tuple[str, str]] = []
            registering = True
            await self._tracker.register_running_task(
                metadata.task_id, work_id=metadata.work_id, **owner
            )
            # Children this handler enqueues are registered in one batch; the
            # batch is written before this Work's outcome so the Task cannot
            # close while a child lacks its row.
            deferred = (
                DeferredWorkRegistrations(metadata.task_id, metadata.account_id, metadata.user_id)
                if self._tracker.batches_work_registration
                else None
            )
            usage = UsageCollector()
            with (
                bind_usage(usage),
                bind_task_context(
                    metadata.task_id,
                    metadata.account_id,
                    metadata.user_id,
                    enqueued_work=enqueued_work,
                    work_id=metadata.work_id,
                    task_type=metadata.task_type,
                    mode=metadata.mode,
                ),
                bind_deferred_work_registrations(deferred),
            ):
                try:
                    try:
                        result = await call_next(ctx)
                    except asyncio.CancelledError:
                        if not await self._tracker.is_cancelling(metadata.task_id, **owner):
                            raise
                        result = ProcessResult.cancelled()
                    except Exception as exc:
                        handler_raised = True
                        await self._flush_deferred(suppress=True)
                        await self._tracker.record_work_error(
                            metadata.task_id,
                            metadata.work_id,
                            str(exc) or type(exc).__name__,
                            **owner,
                        )
                        raise
                except BaseException:
                    await self._flush_deferred(suppress=True)
                    raise
                await self._flush_deferred(suppress=False)
            await self._persist_result(metadata, result, usage=usage)
            return result
        except BaseException:
            # Unhandled handler exceptions keep Work open with its diagnostic error.
            # Release admitted Work only for other unsettled interruptions.
            if started is not None and started.is_applied and not handler_raised:
                await run_to_completion(
                    lambda: self._tracker.mark_work_requeued(
                        metadata.task_id, metadata.work_id, delta=0, **owner
                    )
                )
            raise
        finally:
            if registering:
                await self._tracker.unregister_running_task(metadata.task_id)

    async def _flush_deferred(self, *, suppress: bool) -> None:
        """Close the handler's batch and write it; idempotent once closed.

        On an error path the original exception wins: a failed flush leaves the
        children rowless, and ``start_work`` recreates rows when they deliver.
        """
        try:
            await run_to_completion(
                lambda: self._tracker.flush_deferred_work_registrations(close=True)
            )
        except Exception:
            if not suppress:
                raise
            logger.warning("[TaskQueue] Failed to flush deferred Work registrations", exc_info=True)

    async def _persist_result(
        self,
        metadata: "QueueTaskMetadata",
        result: ProcessResult,
        *,
        usage: UsageCollector | None = None,
    ) -> None:
        rows = usage.snapshot() if usage is not None else []
        usage_args = {"token_usage": rows} if rows else {}
        if result.outcome is ProcessOutcome.FAILED:
            await self._tracker.mark_work_failed(
                metadata.task_id,
                metadata.work_id,
                result.error or "Queue handler failed",
                errors=result.errors,
                account_id=metadata.account_id,
                user_id=metadata.user_id,
                **usage_args,
            )
        elif result.outcome in (ProcessOutcome.REQUEUED, ProcessOutcome.RETRY):
            await self._tracker.mark_work_requeued(
                metadata.task_id,
                metadata.work_id,
                delta=1,
                account_id=metadata.account_id,
                user_id=metadata.user_id,
            )
        elif isinstance(result.value, dict) and result.value.get("skipped"):
            await self._tracker.discard_work(
                metadata.task_id,
                metadata.work_id,
                account_id=metadata.account_id,
                user_id=metadata.user_id,
            )
        else:
            vector_written = bool(
                isinstance(result.value, dict) and result.value.get("vector_written")
            )
            await self._tracker.mark_work_done(
                metadata.task_id,
                metadata.work_id,
                vector_written=vector_written,
                account_id=metadata.account_id,
                user_id=metadata.user_id,
                **usage_args,
            )

    async def clear(self, ctx: ClearContext, call_next: ClearNext) -> None:
        tracked = [
            metadata
            for message in ctx.messages
            if (metadata := extract_task_metadata(message)) is not None
            and metadata.account_id
            and metadata.user_id
        ]
        await call_next(ctx)
        if not ctx.committed:
            return
        for metadata in tracked:
            await run_to_completion(
                lambda metadata=metadata: self._tracker.settle_work(
                    metadata.task_id,
                    metadata.work_id,
                    account_id=metadata.account_id,
                    user_id=metadata.user_id,
                )
            )
