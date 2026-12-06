# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Per-store SQL load accounting and a TPS/RPS limiter for MySQL.

Every relational store engine is instrumented through SQLAlchemy engine events:

* ``begin``                 -> one transaction (TPS admission)
* ``before_cursor_execute`` -> one statement (RPS admission)
* ``commit`` / ``rollback`` -> counted; also charged to RPS, since MySQL
  receives them as statements, but never waited on or refused

Counters are always kept (they feed the metrics collector). Limiting is off
unless ``connections.mysql.rate_limit`` is configured, and only applies to
MySQL engines. The budget is the instance limit times ``headroom`` divided by
``replicas``: each process enforces its share without coordination.

Priority classes keep background writers from starving the request path. A
class may only take a token while the bucket stays above its reserve, so
lower classes yield first, and request-path classes give up after a short
wait with ``UnavailableError`` (HTTP 503) instead of queueing without bound.

Hooks run inside SQLAlchemy's async greenlet, so ``await_only`` can wait for a
token without blocking the event loop.
"""

from __future__ import annotations

import asyncio
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Optional

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.util import await_only
from sqlalchemy.util.concurrency import in_greenlet

from openviking_cli.exceptions import UnavailableError
from openviking_cli.utils.logger import get_logger

logger = get_logger(__name__)

# Priority class of each store; unknown stores are treated as request path.
STORE_CLASSES: dict[str, str] = {
    "account": "auth",
    "oauth": "auth",
    "task": "task",
    "compile": "task",
    "watch": "task",
    "usage_audit": "background",
}
CLASSES = ("auth", "task", "background")
_MAX_SLEEP = 0.25


class SQLRateLimitedError(UnavailableError):
    """A request-path SQL operation could not get a MySQL TPS/RPS token in time."""

    def __init__(self, store: str, kind: str):
        super().__init__("database", f"{kind.upper()} limit reached for {store} store")
        self.store = store
        self.kind = kind


@dataclass(frozen=True)
class ClassPolicy:
    """Reserve is the fraction of a bucket this class must leave untouched."""

    reserve: float
    max_wait_seconds: Optional[float]


@dataclass(frozen=True)
class GovernorLimits:
    tps: float
    rps: float
    burst_seconds: float
    policies: dict[str, ClassPolicy]


class _Bucket:
    def __init__(self, rate: float, burst_seconds: float) -> None:
        self.rate = rate
        self.capacity = max(1.0, rate * burst_seconds)
        self.tokens = self.capacity
        self.updated = time.monotonic()

    def _refill(self, now: float) -> None:
        self.tokens = min(self.capacity, self.tokens + (now - self.updated) * self.rate)
        self.updated = now

    def try_take(self, now: float, reserve: float) -> float:
        """Take a token and return 0, or return the seconds until one is available."""
        self._refill(now)
        floor = reserve * self.capacity
        if self.tokens - 1 >= floor:
            self.tokens -= 1
            return 0.0
        return (floor + 1 - self.tokens) / self.rate

    def charge(self, now: float) -> None:
        """Take a token unconditionally; the deficit delays later callers."""
        self._refill(now)
        self.tokens -= 1


@dataclass
class _StoreStats:
    transactions: int = 0
    statements: int = 0
    commits: int = 0
    rollbacks: int = 0
    throttled: int = 0
    throttled_seconds: float = 0.0
    rejected: int = 0


@dataclass
class GovernorSnapshot:
    limits_enabled: bool
    tps_limit: float
    rps_limit: float
    stores: dict[str, dict[str, float]] = field(default_factory=dict)


class SQLGovernor:
    """Process-wide accounting and limiting shared by all store engines."""

    def __init__(self, limits: Optional[GovernorLimits] = None) -> None:
        self._lock = threading.Lock()
        self._stats: dict[str, _StoreStats] = {}
        self._limits: Optional[GovernorLimits] = None
        self._tps: Optional[_Bucket] = None
        self._rps: Optional[_Bucket] = None
        self.configure(limits)

    def configure(self, limits: Optional[GovernorLimits]) -> None:
        with self._lock:
            self._limits = limits
            self._tps = _Bucket(limits.tps, limits.burst_seconds) if limits else None
            self._rps = _Bucket(limits.rps, limits.burst_seconds) if limits else None

    @property
    def limits(self) -> Optional[GovernorLimits]:
        return self._limits

    # -- engine wiring -------------------------------------------------------

    def install(self, engine: AsyncEngine, *, store: str, limited: Optional[bool] = None) -> None:
        """Instrument one store engine; limits apply to MySQL engines unless ``limited`` says."""
        sync_engine = getattr(engine, "sync_engine", None)
        if sync_engine is None:
            # Not a SQLAlchemy async engine (e.g. a test double): nothing to hook.
            return
        if getattr(sync_engine, "_openviking_governor_store", None) is not None:
            return
        sync_engine._openviking_governor_store = store  # type: ignore[attr-defined]
        if limited is None:
            limited = sync_engine.dialect.name == "mysql"
        stats = self._store_stats(store)

        def on_begin(_conn: Any) -> None:
            with self._lock:
                stats.transactions += 1
            if limited:
                self._admit("tps", store, stats)

        def on_statement(*_args: Any) -> None:
            with self._lock:
                stats.statements += 1
            if limited:
                self._admit("rps", store, stats)

        def on_commit(_conn: Any) -> None:
            with self._lock:
                stats.commits += 1
            if limited:
                self._charge_rps()

        def on_rollback(_conn: Any) -> None:
            with self._lock:
                stats.rollbacks += 1
            if limited:
                self._charge_rps()

        event.listen(sync_engine, "begin", on_begin)
        event.listen(sync_engine, "before_cursor_execute", on_statement)
        event.listen(sync_engine, "commit", on_commit)
        event.listen(sync_engine, "rollback", on_rollback)

    def _store_stats(self, store: str) -> _StoreStats:
        with self._lock:
            return self._stats.setdefault(store, _StoreStats())

    # -- limiting ------------------------------------------------------------

    def _charge_rps(self) -> None:
        with self._lock:
            if self._rps is not None:
                self._rps.charge(time.monotonic())

    def _admit(self, kind: str, store: str, stats: _StoreStats) -> None:
        limits = self._limits
        if limits is None:
            return
        policy = limits.policies[STORE_CLASSES.get(store, "auth")]
        started = time.monotonic()
        deadline = None if policy.max_wait_seconds is None else started + policy.max_wait_seconds
        waited = False
        while True:
            with self._lock:
                bucket = self._tps if kind == "tps" else self._rps
                if bucket is None:  # limits were turned off while waiting
                    break
                now = time.monotonic()
                delay = bucket.try_take(now, policy.reserve)
            if delay <= 0:
                break
            if deadline is not None and now + delay > deadline:
                with self._lock:
                    stats.rejected += 1
                    if waited:
                        stats.throttled += 1
                        stats.throttled_seconds += now - started
                raise SQLRateLimitedError(store, kind)
            waited = True
            _sleep(min(delay, _MAX_SLEEP))
        if waited:
            with self._lock:
                stats.throttled += 1
                stats.throttled_seconds += time.monotonic() - started

    # -- reporting -----------------------------------------------------------

    def snapshot(self) -> GovernorSnapshot:
        with self._lock:
            limits = self._limits
            return GovernorSnapshot(
                limits_enabled=limits is not None,
                tps_limit=limits.tps if limits else 0.0,
                rps_limit=limits.rps if limits else 0.0,
                stores={
                    store: {
                        "transactions": stats.transactions,
                        "statements": stats.statements,
                        "commits": stats.commits,
                        "rollbacks": stats.rollbacks,
                        "throttled": stats.throttled,
                        "throttled_seconds": stats.throttled_seconds,
                        "rejected": stats.rejected,
                    }
                    for store, stats in self._stats.items()
                },
            )


def _sleep(seconds: float) -> None:
    # Store engines are async; outside a greenlet (a sync caller) block instead.
    if in_greenlet():
        await_only(asyncio.sleep(seconds))
    else:
        time.sleep(seconds)


def limits_from_config(config: Any) -> Optional[GovernorLimits]:
    """Translate ``connections.mysql.rate_limit`` into per-process limits."""
    if config is None or not getattr(config, "enabled", False):
        return None
    share = config.headroom / config.replicas
    return GovernorLimits(
        tps=config.tps * share,
        rps=config.rps * share,
        burst_seconds=config.burst_seconds,
        policies={
            "auth": ClassPolicy(reserve=0.0, max_wait_seconds=config.auth_max_wait_seconds),
            "task": ClassPolicy(
                reserve=config.task_reserve, max_wait_seconds=config.task_max_wait_seconds
            ),
            "background": ClassPolicy(reserve=config.background_reserve, max_wait_seconds=None),
        },
    )


_governor: Optional[SQLGovernor] = None
_governor_lock = threading.Lock()


def get_sql_governor() -> SQLGovernor:
    """Return the process governor, configured from the loaded OpenViking config."""
    global _governor
    with _governor_lock:
        if _governor is None:
            _governor = SQLGovernor(_configured_limits())
        return _governor


def _configured_limits() -> Optional[GovernorLimits]:
    try:
        from openviking_cli.utils.config import get_openviking_config

        connections = getattr(get_openviking_config(), "connections", None)
    except Exception:  # noqa: BLE001 - no config means accounting only
        return None
    mysql = getattr(connections, "mysql", None)
    limits = limits_from_config(getattr(mysql, "rate_limit", None))
    if limits is not None:
        logger.info(
            "MySQL rate limit enabled: %.1f TPS / %.1f RPS for this process",
            limits.tps,
            limits.rps,
        )
    return limits


def install_sql_governor(engine: AsyncEngine, *, store: str) -> None:
    """Instrument a relational store engine with accounting and MySQL limits."""
    get_sql_governor().install(engine, store=store)
