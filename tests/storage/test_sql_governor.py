# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""SQL load accounting and the MySQL TPS/RPS limiter."""

import asyncio
import time

import pytest
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from openviking.metrics.collectors.sql_governor import SQLGovernorCollector
from openviking.storage.sql_governor import (
    ClassPolicy,
    GovernorLimits,
    SQLGovernor,
    SQLRateLimitedError,
    limits_from_config,
)
from openviking_cli.exceptions import UnavailableError
from openviking_cli.utils.config.connections_config import (
    ConnectionsConfig,
    MySQLRateLimitConfig,
)

pytest.importorskip("aiosqlite")


def _limits(*, tps=1000.0, rps=1000.0, auth_wait=0.5, task_wait=10.0) -> GovernorLimits:
    return GovernorLimits(
        tps=tps,
        rps=rps,
        burst_seconds=1.0,
        policies={
            "auth": ClassPolicy(reserve=0.0, max_wait_seconds=auth_wait),
            "task": ClassPolicy(reserve=0.1, max_wait_seconds=task_wait),
            "background": ClassPolicy(reserve=0.3, max_wait_seconds=None),
        },
    )


@pytest.fixture
async def engine(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'db.sqlite'}")
    try:
        yield engine
    finally:
        await engine.dispose()


async def _write(engine) -> None:
    async with engine.begin() as conn:
        await conn.execute(text("select 1"))


async def _read(engine) -> None:
    sessions = async_sessionmaker(engine)
    async with sessions() as session:
        await session.execute(text("select 1"))


async def test_counts_transactions_statements_commits_and_rollbacks(engine):
    governor = SQLGovernor()
    governor.install(engine, store="task")
    await _write(engine)
    await _read(engine)
    stats = governor.snapshot().stores["task"]
    assert stats["transactions"] == 2
    assert stats["statements"] == 2
    assert stats["commits"] == 1
    # A read-only session ends in ROLLBACK, which MySQL may bill as a transaction.
    assert stats["rollbacks"] == 1
    assert governor.snapshot().limits_enabled is False


async def test_install_is_idempotent(engine):
    governor = SQLGovernor()
    governor.install(engine, store="task")
    governor.install(engine, store="task")
    await _write(engine)
    assert governor.snapshot().stores["task"]["statements"] == 1


def test_install_ignores_objects_that_are_not_engines():
    governor = SQLGovernor()
    governor.install(object(), store="watch")
    assert governor.snapshot().stores == {}


async def test_limits_only_apply_to_mysql_by_default(engine):
    governor = SQLGovernor(_limits(tps=1.0, auth_wait=0.0))
    governor.install(engine, store="account")  # sqlite: accounting only
    for _ in range(5):
        await _write(engine)
    assert governor.snapshot().stores["account"]["rejected"] == 0


async def test_tps_limit_paces_background_writes(engine):
    governor = SQLGovernor(_limits(tps=10.0))
    governor.install(engine, store="usage_audit", limited=True)
    started = time.monotonic()
    for _ in range(14):
        await _write(engine)
    elapsed = time.monotonic() - started
    # A 10-token burst minus the 30% background reserve, then 10/s refill.
    assert elapsed >= 0.6
    stats = governor.snapshot().stores["usage_audit"]
    assert stats["throttled"] > 0 and stats["rejected"] == 0


async def test_request_path_is_rejected_instead_of_queueing(engine):
    governor = SQLGovernor(_limits(tps=2.0, auth_wait=0.05))
    governor.install(engine, store="account", limited=True)
    await _write(engine)
    await _write(engine)
    with pytest.raises(SQLRateLimitedError) as raised:
        await _write(engine)
    assert isinstance(raised.value, UnavailableError)
    stats = governor.snapshot().stores["account"]
    assert stats["rejected"] == 1
    # The refused transaction never reached the database.
    assert stats["statements"] == 2
    # The connection is still usable once tokens refill.
    await asyncio.sleep(0.6)
    await _write(engine)


async def test_reserve_lets_auth_through_while_background_waits(tmp_path):
    governor = SQLGovernor(_limits(tps=10.0, auth_wait=0.0))
    background = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'bg.sqlite'}")
    auth = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'auth.sqlite'}")
    governor.install(background, store="usage_audit", limited=True)
    governor.install(auth, store="account", limited=True)
    try:
        # Background drains the bucket down to its 30% reserve.
        for _ in range(7):
            await _write(background)
        waiter = asyncio.create_task(_write(background))
        await asyncio.sleep(0.01)
        assert not waiter.done()
        # Auth may use the reserve immediately (it allows no wait at all).
        await _write(auth)
        await _write(auth)
        await asyncio.wait_for(waiter, timeout=5)
        assert governor.snapshot().stores["account"]["rejected"] == 0
    finally:
        await background.dispose()
        await auth.dispose()


async def test_rps_limit_applies_to_statements(engine):
    governor = SQLGovernor(_limits(rps=4.0, auth_wait=0.0))
    governor.install(engine, store="account", limited=True)
    with pytest.raises(SQLRateLimitedError) as raised:
        async with engine.begin() as conn:
            for _ in range(6):
                await conn.execute(text("select 1"))
    assert raised.value.kind == "rps"


def test_limits_from_config_splits_the_instance_budget():
    config = MySQLRateLimitConfig(tps=240, rps=3300, replicas=2, headroom=0.8)
    limits = limits_from_config(config)
    assert limits is not None
    assert limits.tps == pytest.approx(96)
    assert limits.rps == pytest.approx(1320)
    assert limits.policies["background"].max_wait_seconds is None
    assert limits_from_config(None) is None
    assert limits_from_config(config.model_copy(update={"enabled": False})) is None


def test_config_validation():
    mysql = {"user": "ov", "password": "secret", "database": "ov"}
    connections = ConnectionsConfig.model_validate(
        {"mysql": {**mysql, "rate_limit": {"tps": 240, "rps": 3300}}}
    )
    assert connections.mysql is not None and connections.mysql.rate_limit is not None
    assert connections.mysql.rate_limit.replicas == 1
    # The limit is instance policy, not a connection parameter stores inherit.
    assert "rate_limit" not in connections.mysql.params()
    with pytest.raises(ValidationError):
        MySQLRateLimitConfig(tps=240, rps=3300, task_reserve=0.5, background_reserve=0.2)
    with pytest.raises(ValidationError):
        MySQLRateLimitConfig(tps=0, rps=3300)
    with pytest.raises(ValidationError):
        ConnectionsConfig.model_validate(
            {"mysql": {**mysql, "rate_limit": {"tps": 1, "rps": 1, "x": 1}}}
        )
    with pytest.raises(ValidationError):
        ConnectionsConfig.model_validate({"mysql_rate_limit": {"tps": 240, "rps": 3300}})


class _Registry:
    def __init__(self):
        self.counters: dict[tuple[str, str], float] = {}
        self.gauges: dict[tuple[str, str], float] = {}

    def inc_counter(self, name, *, amount=1.0, labels=None, label_names=(), account_id=None):
        key = (name, next(iter((labels or {}).values()), ""))
        self.counters[key] = self.counters.get(key, 0.0) + amount

    def set_gauge(self, name, value, *, labels=None, label_names=(), account_id=None):
        self.gauges[(name, next(iter((labels or {}).values()), ""))] = value


async def test_collector_exports_counter_deltas(engine, monkeypatch):
    governor = SQLGovernor(_limits(tps=50.0, rps=500.0))
    governor.install(engine, store="task")
    monkeypatch.setattr("openviking.storage.sql_governor.get_sql_governor", lambda: governor)
    collector = SQLGovernorCollector()
    registry = _Registry()
    await _write(engine)
    collector.collect_hook(registry, collector.read_metric_input())
    await _write(engine)
    collector.collect_hook(registry, collector.read_metric_input())
    statements = SQLGovernorCollector.COUNTERS["statements"]
    assert registry.counters[(statements, "task")] == 2
    assert registry.gauges[(SQLGovernorCollector.RATE_LIMIT, "tps")] == 50.0
