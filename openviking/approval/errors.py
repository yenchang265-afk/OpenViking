# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Approval errors with stable codes mapped in ``server/models.py``."""

from __future__ import annotations

from typing import Optional

from openviking_cli.exceptions import OpenVikingError


class ApprovalStateConflictError(OpenVikingError):
    """The record is no longer in a state that allows the requested change (409)."""

    def __init__(self, approval_id: str, status: str, requested: str):
        super().__init__(
            f"Approval {approval_id} is {status}; cannot change it to {requested}",
            code="APPROVAL_STATE_CONFLICT",
            details={"approval_id": approval_id, "status": status, "requested": requested},
        )


class ApprovalQuotaExceededError(OpenVikingError):
    """Staging this upload would exceed the Account's pending-bytes quota (429)."""

    def __init__(self, pending_bytes: int, incoming_bytes: int, limit: int):
        super().__init__(
            "Approval queue is full for this account: "
            f"{pending_bytes + incoming_bytes} bytes would exceed the {limit}-byte limit",
            code="APPROVAL_QUOTA_EXCEEDED",
            details={
                "pending_bytes": pending_bytes,
                "incoming_bytes": incoming_bytes,
                "limit": limit,
            },
        )


class ApprovalRequiredError(OpenVikingError):
    """A gated user tried to write permanent content without approval (403)."""

    def __init__(self, uri: Optional[str] = None, *, message: Optional[str] = None):
        super().__init__(
            message
            or "Approval is required: upload this content with add_resource or add_skill "
            "so an administrator can approve it",
            code="APPROVAL_REQUIRED",
            details={"uri": uri} if uri else {},
        )
