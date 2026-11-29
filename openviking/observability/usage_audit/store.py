# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Store interfaces for product usage and audit projections."""

from __future__ import annotations

from datetime import datetime, tzinfo
from typing import Any, Protocol, Sequence

from openviking.observability.events import ObservabilityEvent


class UsageAuditStore(Protocol):
    """Persistence contract for product usage/audit data.

    Time-keyed columns are stored in UTC; read methods accept a viewer-supplied
    `tz` and rebucket on the fly.
    """

    async def initialize(self) -> None:
        """Initialize the store."""

    async def close(self) -> None:
        """Close the store."""

    async def record_batch(self, events: Sequence[ObservabilityEvent]) -> None:
        """Persist a batch of observability events."""

    async def delete_data(self, *, account_id: str, user_id: str | None = None) -> dict[str, int]:
        """Delete every persisted usage/audit row owned by one account/user scope."""

    async def get_today_tokens(
        self,
        *,
        account_id: str,
        user_date: str,
        tz: tzinfo,
        user_id: str | None = None,
    ) -> dict[str, int]:
        """Return token totals for one account/user scope and viewer-local date."""

    async def get_window_tokens(
        self,
        *,
        account_id: str,
        utc_start: datetime,
        utc_end: datetime,
        user_id: str | None = None,
    ) -> dict[str, int]:
        """Return token totals for the UTC hour buckets in `[utc_start, utc_end)`."""

    async def get_minute_tokens(
        self,
        *,
        account_id: str,
        utc_start: datetime,
        utc_end: datetime,
        user_id: str | None = None,
    ) -> dict[datetime, dict[str, int]]:
        """Return per-minute token counts keyed by UTC minute start in `[utc_start, utc_end)`.

        Each value has `vlm_input`, `vlm_output`, `embedding_input`, `bot_input`,
        `bot_output` and `rerank` (rerank input plus output). Minutes without tokens
        are omitted.
        """

    async def get_minute_requests(
        self,
        *,
        account_id: str,
        utc_start: datetime,
        utc_end: datetime,
        user_id: str | None = None,
    ) -> dict[datetime, dict[str, int]]:
        """Return per-minute model-call counts keyed by UTC minute start in `[utc_start, utc_end)`.

        Each value has `vlm`, `embedding`, `rerank` and `bot`. Minutes without
        calls are omitted.
        """

    async def get_today_retrievals(
        self,
        *,
        account_id: str,
        user_date: str,
        tz: tzinfo,
        user_id: str | None = None,
    ) -> dict[str, int]:
        """Return successful find/search counts for one account/user scope and date."""

    async def get_token_series(
        self,
        *,
        account_id: str,
        start_user_date: str,
        end_user_date: str,
        bucket: str,
        tz: tzinfo,
        user_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Return token series rows for a viewer-local date range and user scope."""

    async def get_context_commit_heatmap(
        self,
        *,
        account_id: str,
        start_user_date: str,
        end_user_date: str,
        bucket: str,
        tz: tzinfo,
        user_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Return context write bucket rows for a viewer-local date range and user scope."""

    async def get_request_samples(
        self,
        *,
        account_id: str,
        utc_start: datetime,
        user_id: str | None = None,
        limit: int = ...,
    ) -> list[dict[str, Any]]:
        """Return audit rows created since `utc_start`, newest first.

        Each row has `api_type`, `status_code`, `duration_ms` and `created_at`.
        """

    async def query_audit_logs(
        self,
        *,
        account_id: str,
        user_id: str | None = None,
        request_id: str | None = None,
        statuses: list[str] | None = None,
        api_types: list[str] | None = None,
        page: int = 1,
        page_size: int = 10,
    ) -> dict[str, Any]:
        """Query request audit rows with summary stats."""
