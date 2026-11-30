# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Approval Center: review uploads held by an Account's approval policy.

::

    GET  /api/v1/approvals                       list (approvers: Account; others: own)
    GET  /api/v1/approvals/summary               pending count for the Studio badge
    GET  /api/v1/approvals/{approval_id}         one record
    GET  /api/v1/approvals/{approval_id}/tree    staged files
    GET  /api/v1/approvals/{approval_id}/content staged file preview (?path=)
    POST /api/v1/approvals/{approval_id}/approve ADMIN/ROOT; commit runs in background
    POST /api/v1/approvals/{approval_id}/reject  ADMIN/ROOT; note required
    POST /api/v1/approvals/{approval_id}/retry   ADMIN/ROOT; re-run a failed commit
    POST /api/v1/approvals/{approval_id}/withdraw submitter only
    POST /api/v1/approvals/batch                 approve or reject up to 100
"""

from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, Query
from fastapi import Path as ApiPath
from pydantic import BaseModel, ConfigDict, Field

from openviking.approval.service import MAX_BATCH, MAX_LIST_LIMIT, MAX_NOTE_LENGTH
from openviking.approval.wiring import approval_service_for
from openviking.server.auth import get_request_context
from openviking.server.dependencies import get_service
from openviking.server.identity import RequestContext
from openviking.server.models import Response

router = APIRouter(prefix="/api/v1/approvals", tags=["approvals"])

_ID = ApiPath(..., pattern=r"^[0-9a-f]{32}$", description="Approval ID")


class ApproveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str = Field(default="", max_length=MAX_NOTE_LENGTH)
    to: Optional[str] = None
    tags: Optional[List[str]] = None


class RejectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str = Field(..., min_length=1, max_length=MAX_NOTE_LENGTH)


class BatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ids: List[str] = Field(..., min_length=1, max_length=MAX_BATCH)
    action: Literal["approve", "reject"]
    note: str = Field(default="", max_length=MAX_NOTE_LENGTH)


def _ok(result: Any) -> Dict[str, Any]:
    return Response(status="ok", result=result).model_dump(exclude_none=True)


def _approvals():
    return approval_service_for(get_service())


@router.get("")
async def list_approvals(
    status: Optional[str] = Query(None),
    kind: Optional[str] = Query(None),
    submitter: Optional[str] = Query(None),
    cursor: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=MAX_LIST_LIMIT),
    ctx: RequestContext = Depends(get_request_context),
):
    return _ok(
        await _approvals().list(
            ctx, status=status, kind=kind, submitter=submitter, cursor=cursor, limit=limit
        )
    )


@router.get("/summary")
async def approvals_summary(ctx: RequestContext = Depends(get_request_context)):
    return _ok(await _approvals().summary(ctx))


@router.post("/batch")
async def batch_decide(body: BatchRequest, ctx: RequestContext = Depends(get_request_context)):
    return _ok(await _approvals().batch(ctx, body.ids, action=body.action, note=body.note))


@router.get("/{approval_id}")
async def get_approval(approval_id: str = _ID, ctx: RequestContext = Depends(get_request_context)):
    return _ok(await _approvals().get(ctx, approval_id))


@router.get("/{approval_id}/tree")
async def approval_tree(approval_id: str = _ID, ctx: RequestContext = Depends(get_request_context)):
    return _ok(await _approvals().tree(ctx, approval_id))


@router.get("/{approval_id}/content")
async def approval_content(
    approval_id: str = _ID,
    path: str = Query(..., min_length=1, max_length=4096),
    ctx: RequestContext = Depends(get_request_context),
):
    return _ok(await _approvals().content(ctx, approval_id, path))


@router.post("/{approval_id}/approve")
async def approve(
    body: ApproveRequest,
    approval_id: str = _ID,
    ctx: RequestContext = Depends(get_request_context),
):
    return _ok(
        await _approvals().approve(ctx, approval_id, note=body.note, to=body.to, tags=body.tags)
    )


@router.post("/{approval_id}/reject")
async def reject(
    body: RejectRequest,
    approval_id: str = _ID,
    ctx: RequestContext = Depends(get_request_context),
):
    return _ok(await _approvals().reject(ctx, approval_id, note=body.note))


@router.post("/{approval_id}/retry")
async def retry(approval_id: str = _ID, ctx: RequestContext = Depends(get_request_context)):
    return _ok(await _approvals().retry(ctx, approval_id))


@router.post("/{approval_id}/withdraw")
async def withdraw(approval_id: str = _ID, ctx: RequestContext = Depends(get_request_context)):
    return _ok(await _approvals().withdraw(ctx, approval_id))
