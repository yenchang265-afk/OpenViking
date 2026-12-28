# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Group commit of terminal Work outcomes, one transaction per batch."""

from __future__ import annotations

import asyncio
import threading
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Optional

from openviking.service.task.store_base import StoreOperationResult, WorkCompletion
from openviking_cli.utils.logger import get_logger

logger = get_logger(__name__)

# Upper bound of outcomes written by one transaction.
MAX_COMPLETION_BATCH = 200

_FinishWorks = Callable[..., Awaitable[list[StoreOperationResult]]]
_Key = tuple[asyncio.AbstractEventLoop, str, str, str]


@dataclass
class _Group:
    pending: list[tuple[WorkCompletion, asyncio.Future[StoreOperationResult]]] = field(
        default_factory=list
    )
    flushing: bool = False


class WorkCompletionBatcher:
    """Write terminal Work outcomes of one Task with group commit.

    A submission is written at once when no write for its Task is in flight,
    so a lone completion gains no latency. Outcomes submitted while a write is
    running are written together by the next transaction. ``submit`` returns
    only after the caller's outcome is committed (or raises), so a queue
    delivery is still acknowledged only after its Work state is durable.
    """

    def __init__(self, finish_works: _FinishWorks, *, max_batch: int = MAX_COMPLETION_BATCH):
        self._finish_works = finish_works
        self._max_batch = max(1, max_batch)
        self._lock = threading.Lock()
        self._groups: dict[_Key, _Group] = {}
        self._drains: set[asyncio.Task[Any]] = set()

    async def submit(
        self,
        task_id: str,
        completion: WorkCompletion,
        *,
        account_id: str,
        user_id: str,
    ) -> StoreOperationResult:
        loop = asyncio.get_running_loop()
        future: asyncio.Future[StoreOperationResult] = loop.create_future()
        key: _Key = (loop, task_id, account_id, user_id)
        with self._lock:
            group = self._groups.setdefault(key, _Group())
            group.pending.append((completion, future))
            start = not group.flushing
            group.flushing = True
        if start:
            drain = loop.create_task(self._drain(key, group))
            self._drains.add(drain)
            drain.add_done_callback(self._drains.discard)
        # The drain task owns the write; a cancelled caller must not cancel it.
        return await asyncio.shield(future)

    async def _drain(self, key: _Key, group: _Group) -> None:
        _loop, task_id, account_id, user_id = key
        while True:
            with self._lock:
                batch = group.pending[: self._max_batch]
                del group.pending[: self._max_batch]
                if not batch:
                    group.flushing = False
                    if self._groups.get(key) is group:
                        del self._groups[key]
                    return
            try:
                outcomes = await self._write(task_id, batch, account_id, user_id)
            except asyncio.CancelledError as exc:
                # The loop is shutting down: fail this batch and everything queued.
                for _completion, future in batch:
                    _settle(future, error=exc)
                self._fail_pending(key, group, exc)
                raise
            except Exception as exc:
                for _completion, future in batch:
                    _settle(future, error=exc)
                continue
            for (_completion, future), outcome in zip(batch, outcomes, strict=True):
                if isinstance(outcome, BaseException):
                    _settle(future, error=outcome)
                else:
                    _settle(future, result=outcome)

    async def _write(
        self,
        task_id: str,
        batch: list[tuple[WorkCompletion, asyncio.Future[StoreOperationResult]]],
        account_id: str,
        user_id: str,
    ) -> list[StoreOperationResult | BaseException]:
        completions = [completion for completion, _future in batch]
        try:
            return list(
                await self._finish_works(
                    task_id, completions, account_id=account_id, user_id=user_id
                )
            )
        except Exception:
            if len(completions) == 1:
                raise
            logger.warning(
                "[TaskTracker] Batched Work completion failed for Task %s; retrying singly",
                task_id,
                exc_info=True,
            )
        # Isolate a failing outcome so it cannot fail its batch neighbours.
        outcomes: list[StoreOperationResult | BaseException] = []
        for completion in completions:
            try:
                (outcome,) = await self._finish_works(
                    task_id, [completion], account_id=account_id, user_id=user_id
                )
                outcomes.append(outcome)
            except Exception as exc:
                outcomes.append(exc)
        return outcomes

    def _fail_pending(self, key: _Key, group: _Group, exc: BaseException) -> None:
        with self._lock:
            pending, group.pending = group.pending, []
            group.flushing = False
            if self._groups.get(key) is group:
                del self._groups[key]
        for _completion, future in pending:
            _settle(future, error=exc)


def _settle(
    future: asyncio.Future[StoreOperationResult],
    *,
    result: Optional[StoreOperationResult] = None,
    error: Optional[BaseException] = None,
) -> None:
    if future.done():
        return
    if error is not None:
        future.set_exception(error)
    else:
        future.set_result(result)  # type: ignore[arg-type]
