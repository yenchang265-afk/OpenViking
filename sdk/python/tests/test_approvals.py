# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""Approval Center client methods speak the /api/v1/approvals contract."""

import json

import httpx
import pytest
from openviking_sdk import AsyncHTTPClient, SyncHTTPClient
from openviking_sdk.errors import PermissionDeniedError

APPROVAL_ID = "0123456789abcdef0123456789abcdef"
RECORD = {"id": APPROVAL_ID, "status": "pending"}


def _client(client_type, handle):
    client = client_type(url="http://localhost:1933")
    async_client = client if client_type is AsyncHTTPClient else client._async_client
    async_client._http = httpx.AsyncClient(
        base_url="http://localhost:1933", transport=httpx.MockTransport(handle)
    )
    return client, async_client


async def _call(client, client_type, name, *args, **kwargs):
    result = getattr(client, name)(*args, **kwargs)
    if client_type is AsyncHTTPClient:
        result = await result
    return result


@pytest.mark.asyncio
@pytest.mark.parametrize("client_type", [AsyncHTTPClient, SyncHTTPClient])
@pytest.mark.parametrize(
    ("name", "args", "kwargs", "method", "path", "body"),
    [
        ("get_approval", (APPROVAL_ID,), {}, "GET", f"/api/v1/approvals/{APPROVAL_ID}", None),
        (
            "approve_upload",
            (APPROVAL_ID,),
            {"note": "ok", "to": "viking://resources/q4"},
            "POST",
            f"/api/v1/approvals/{APPROVAL_ID}/approve",
            {"note": "ok", "to": "viking://resources/q4"},
        ),
        (
            "reject_upload",
            (APPROVAL_ID, "not ours"),
            {},
            "POST",
            f"/api/v1/approvals/{APPROVAL_ID}/reject",
            {"note": "not ours"},
        ),
        (
            "withdraw_upload",
            (APPROVAL_ID,),
            {},
            "POST",
            f"/api/v1/approvals/{APPROVAL_ID}/withdraw",
            None,
        ),
        (
            "retry_approval",
            (APPROVAL_ID,),
            {},
            "POST",
            f"/api/v1/approvals/{APPROVAL_ID}/retry",
            None,
        ),
    ],
)
async def test_single_record_calls(client_type, name, args, kwargs, method, path, body):
    def handle(request):
        assert request.method == method
        assert request.url.path == path
        if body is not None:
            assert json.loads(request.content) == body
        return httpx.Response(200, json={"status": "ok", "result": RECORD})

    client, async_client = _client(client_type, handle)
    try:
        assert await _call(client, client_type, name, *args, **kwargs) == RECORD
    finally:
        await async_client.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("client_type", [AsyncHTTPClient, SyncHTTPClient])
async def test_list_sends_only_given_filters(client_type):
    def handle(request):
        assert request.url.path == "/api/v1/approvals"
        assert dict(request.url.params) == {"status": "pending", "limit": "20"}
        return httpx.Response(200, json={"status": "ok", "result": {"items": [RECORD]}})

    client, async_client = _client(client_type, handle)
    try:
        page = await _call(client, client_type, "list_approvals", status="pending", limit=20)
        assert page["items"] == [RECORD]
    finally:
        await async_client.close()


@pytest.mark.asyncio
async def test_batch_and_summary():
    def handle(request):
        if request.url.path.endswith("/summary"):
            return httpx.Response(200, json={"status": "ok", "result": {"pending": 2}})
        assert json.loads(request.content) == {
            "ids": [APPROVAL_ID],
            "action": "reject",
            "note": "dup",
        }
        return httpx.Response(200, json={"status": "ok", "result": {"results": []}})

    client, async_client = _client(AsyncHTTPClient, handle)
    try:
        assert await client.approval_summary() == {"pending": 2}
        assert await client.decide_approvals([APPROVAL_ID], "reject", note="dup") == {"results": []}
    finally:
        await async_client.close()


@pytest.mark.asyncio
async def test_held_upload_and_approval_errors_pass_through():
    def handle(request):
        if request.url.path == "/api/v1/resources":
            return httpx.Response(
                202,
                json={
                    "status": "ok",
                    "result": {"status": "pending_approval", "approval_id": APPROVAL_ID},
                },
            )
        return httpx.Response(
            403,
            json={
                "status": "error",
                "error": {"code": "PERMISSION_DENIED", "message": "own upload"},
            },
        )

    client, async_client = _client(AsyncHTTPClient, handle)
    try:
        held = await client.add_resource("https://example.com/a.md", wait=True)
        assert held["status"] == "pending_approval"
        with pytest.raises(PermissionDeniedError):
            await client.approve_upload(APPROVAL_ID)
    finally:
        await async_client.close()


def test_rejects_malformed_ids():
    client = AsyncHTTPClient(url="http://localhost:1933")
    with pytest.raises(ValueError):
        client._approval_path("../admin")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("code", "status", "exc_name"),
    [
        ("APPROVAL_STATE_CONFLICT", 409, "ConflictError"),
        ("APPROVAL_REQUIRED", 403, "PermissionDeniedError"),
        ("APPROVAL_QUOTA_EXCEEDED", 429, "ResourceExhaustedError"),
    ],
)
async def test_approval_error_codes_map_to_general_classes(code, status, exc_name):
    from openviking_sdk import errors

    def handle(request):
        return httpx.Response(
            status, json={"status": "error", "error": {"code": code, "message": "nope"}}
        )

    client, async_client = _client(AsyncHTTPClient, handle)
    try:
        with pytest.raises(getattr(errors, exc_name)) as raised:
            await client.approve_upload(APPROVAL_ID)
        assert raised.value.code == code
    finally:
        await async_client.close()
