# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Build the Approval Center from a running OpenVikingService."""

from __future__ import annotations

from typing import Any, Optional

from openviking.approval.commit import ApprovalCommitter, recover_approved_commits
from openviking.approval.policy import load_approval_policy
from openviking.approval.service import ApprovalService
from openviking.approval.store import ApprovalStore
from openviking_cli.utils.logger import get_logger

logger = get_logger(__name__)


def approval_service_for(service: Any) -> ApprovalService:
    """Return the service's ApprovalService, building it on first use."""
    existing = getattr(service, "_approval_service", None)
    if existing is not None:
        return existing
    store = ApprovalStore(service.viking_fs._async_agfs)

    async def load_policy(account_id: str):
        return await load_approval_policy(service.runtime_config_manager, account_id)

    built = ApprovalService(
        store,
        ApprovalCommitter(store, service.resources),
        load_policy,
        service.resources,
    )
    service._approval_service = built
    return built


# A decision older than this with no finished commit is treated as abandoned
# (lost background task, crashed pod, expired claim) by the periodic sweep.
ABANDONED_COMMIT_AGE_S = 10 * 60


def bind_identity_directory(service: Any, directory: Optional[Any]) -> None:
    """Let commits re-check the submitter against the account store."""
    approval_service_for(service)._committer.bind_identity_directory(directory)


async def recover_commits(service: Any, *, min_age_seconds: float = 0.0) -> int:
    """Finish approvals left ``approved`` or ``committing``; never raises."""
    try:
        approvals = approval_service_for(service)
        finished = await recover_approved_commits(
            approvals._store, approvals._committer, min_age_seconds=min_age_seconds
        )
        if finished:
            logger.info("approval recovery finished=%d", finished)
        return finished
    except Exception as exc:
        logger.warning("approval recovery failed error_type=%s", type(exc).__name__)
        return 0


async def recover_on_startup(service: Any) -> None:
    """Finish approvals a crash left ``approved`` or ``committing``."""
    await recover_commits(service)


async def shutdown_approvals(service: Any) -> None:
    approvals = getattr(service, "_approval_service", None)
    if approvals is not None:
        await approvals.shutdown()
