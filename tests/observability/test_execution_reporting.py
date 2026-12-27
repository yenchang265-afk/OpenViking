# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
from types import SimpleNamespace

from openviking.observability import events
from openviking.observability.reporting import runtime


def test_broken_enrichment_preserves_legacy_event(monkeypatch):
    rows = []

    def broken(*_):
        raise RuntimeError("observation failed")

    monkeypatch.setattr(runtime, "_model_measurement", broken)
    publish = runtime.make_subscriber(SimpleNamespace(report=rows.append), {})
    publish(events.ObservabilityEvent(event_name="vlm.call", payload={"prompt_tokens": 7}))
    assert len(rows) == 1 and rows[0]["prompt_tokens"] == 7 and rows[0]["call_count"] == 1
