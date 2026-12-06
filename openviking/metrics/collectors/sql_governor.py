# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Export per-store SQL load and MySQL rate-limit activity."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar

from openviking.metrics.core.base import MetricCollector

from .base import CollectorConfig, StateMetricCollector


@dataclass
class SQLGovernorCollector(StateMetricCollector):
    """
    Read the process SQL governor and export its cumulative per-store counters.

    Labels are limited to the fixed store names (account, oauth, task, compile,
    watch, usage_audit), so cardinality stays bounded.
    """

    DOMAIN: ClassVar[str] = "sql"
    # Cumulative per-store counters, exported as Prometheus counters.
    COUNTERS: ClassVar[dict[str, str]] = {
        "transactions": MetricCollector.metric_name(DOMAIN, "transactions", "total"),
        "statements": MetricCollector.metric_name(DOMAIN, "statements", "total"),
        "commits": MetricCollector.metric_name(DOMAIN, "commits", "total"),
        "rollbacks": MetricCollector.metric_name(DOMAIN, "rollbacks", "total"),
        "throttled": MetricCollector.metric_name(DOMAIN, "throttled", "total"),
        "throttled_seconds": MetricCollector.metric_name(DOMAIN, "throttled_seconds", "total"),
        "rejected": MetricCollector.metric_name(DOMAIN, "rejected", "total"),
    }
    # This process's enforced share of the instance limit; 0 when limiting is off.
    RATE_LIMIT: ClassVar[str] = MetricCollector.metric_name(DOMAIN, "rate_limit")

    config: CollectorConfig = CollectorConfig(timeout_seconds=0.5)
    _last: dict[tuple[str, str], float] = field(default_factory=dict, init=False, repr=False)

    def read_metric_input(self):
        from openviking.storage.sql_governor import get_sql_governor

        return get_sql_governor().snapshot()

    def collect_hook(self, registry, metric_input) -> None:
        snapshot = metric_input
        for store, values in snapshot.stores.items():
            labels = {"store": store}
            for key, metric_name in self.COUNTERS.items():
                current = float(values.get(key, 0))
                previous = self._last.get((store, key))
                delta = current if previous is None or current < previous else current - previous
                self._last[(store, key)] = current
                if delta > 0:
                    registry.inc_counter(
                        metric_name, amount=delta, labels=labels, label_names=("store",)
                    )
        for kind, value in (("tps", snapshot.tps_limit), ("rps", snapshot.rps_limit)):
            registry.set_gauge(
                self.RATE_LIMIT, float(value), labels={"kind": kind}, label_names=("kind",)
            )
