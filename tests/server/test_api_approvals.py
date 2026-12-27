# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""HTTP Approval Center: listing, previews, decisions and their authorization."""

import pytest

from openviking.approval.wiring import approval_service_for
from openviking.server.auth import get_request_context, get_upload_request_context
from openviking.server.identity import RequestContext, Role
from openviking_cli.session.user_id import UserIdentifier

ACCOUNT = "default"


def _ctx(user: str, role: str, account: str = ACCOUNT) -> RequestContext:
    return RequestContext(user=UserIdentifier(account, user), role=role)


@pytest.fixture
def act_as(app):
    current = {"ctx": _ctx("alice", Role.USER)}
    # Local uploads are bound to their uploader, so both dependencies act as one user.
    app.dependency_overrides[get_request_context] = lambda: current["ctx"]
    app.dependency_overrides[get_upload_request_context] = lambda: current["ctx"]

    def switch(user: str, role: str, account: str = ACCOUNT) -> RequestContext:
        current["ctx"] = _ctx(user, role, account)
        return current["ctx"]

    yield switch
    app.dependency_overrides.pop(get_request_context, None)
    app.dependency_overrides.pop(get_upload_request_context, None)


async def _enable(service, **settings):
    manager = service.runtime_config_manager
    await manager.patch_account(ACCOUNT, {"approval": {"enabled": True, **settings}})


async def _held(service, path, user="alice", role=Role.USER) -> str:
    result = await service.resources.add_resource(path=str(path), ctx=_ctx(user, role), wait=True)
    assert result["status"] == "pending_approval", result
    return result["approval_id"]


@pytest.mark.asyncio
async def test_gated_http_upload_returns_202(
    client, service, act_as, upload_temp_dir, sample_markdown_file
):
    await _enable(service)
    act_as("alice", Role.USER)
    with open(sample_markdown_file, "rb") as handle:
        upload = await client.post(
            "/api/v1/resources/temp_upload", files={"file": ("notes.md", handle, "text/markdown")}
        )
    assert upload.status_code == 200, upload.text
    temp_file_id = upload.json()["result"]["temp_file_id"]

    response = await client.post(
        "/api/v1/resources", json={"temp_file_id": temp_file_id, "wait": True}
    )

    assert response.status_code == 202, response.text
    result = response.json()["result"]
    assert result["status"] == "pending_approval"
    assert result["approval_id"]


@pytest.mark.asyncio
async def test_users_see_only_their_own_submissions(client, service, act_as, sample_markdown_file):
    await _enable(service)
    mine = await _held(service, sample_markdown_file, user="alice")
    theirs = await _held(service, sample_markdown_file, user="bob")

    act_as("alice", Role.USER)
    listed = (await client.get("/api/v1/approvals")).json()["result"]["items"]
    assert [item["id"] for item in listed] == [mine]
    assert (await client.get(f"/api/v1/approvals/{theirs}")).status_code == 404
    assert (await client.get("/api/v1/approvals/summary")).json()["result"] == {"pending": 1}

    act_as("boss", Role.ADMIN)
    listed = (await client.get("/api/v1/approvals", params={"status": "pending"})).json()
    assert {item["id"] for item in listed["result"]["items"]} == {mine, theirs}
    assert "params" not in listed["result"]["items"][0]


@pytest.mark.asyncio
async def test_admin_approval_commits_in_background(client, service, act_as, sample_markdown_file):
    await _enable(service)
    approval_id = await _held(service, sample_markdown_file)

    act_as("alice", Role.USER)
    denied = await client.post(f"/api/v1/approvals/{approval_id}/approve", json={})
    assert denied.status_code == 403

    act_as("boss", Role.ADMIN)
    response = await client.post(f"/api/v1/approvals/{approval_id}/approve", json={"note": "ok"})
    assert response.status_code == 200, response.text
    assert response.json()["result"]["status"] == "approved"
    await approval_service_for(service).drain()

    record = (await client.get(f"/api/v1/approvals/{approval_id}")).json()["result"]
    assert record["status"] == "committed", record
    assert record["decided_by"] == "boss"
    assert await service.viking_fs.exists(record["result_root_uri"], ctx=_ctx("x", Role.ROOT))

    again = await client.post(f"/api/v1/approvals/{approval_id}/approve", json={})
    assert again.status_code == 409


@pytest.mark.asyncio
async def test_self_approval_is_denied(client, service, act_as, sample_markdown_file):
    await _enable(service, scope="all")
    approval_id = await _held(service, sample_markdown_file, user="boss", role=Role.ADMIN)

    act_as("boss", Role.ADMIN)
    response = await client.post(f"/api/v1/approvals/{approval_id}/approve", json={})

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_reject_requires_a_note_and_purges_staging(
    client, service, act_as, sample_markdown_file
):
    await _enable(service)
    approval_id = await _held(service, sample_markdown_file)
    act_as("boss", Role.ADMIN)

    missing = await client.post(f"/api/v1/approvals/{approval_id}/reject", json={})
    assert missing.status_code in {400, 422}
    response = await client.post(
        f"/api/v1/approvals/{approval_id}/reject", json={"note": "not ours"}
    )

    assert response.status_code == 200, response.text
    assert response.json()["result"]["status"] == "rejected"
    tree = (await client.get(f"/api/v1/approvals/{approval_id}/tree")).json()["result"]
    assert tree["entries"] == []


@pytest.mark.asyncio
async def test_only_the_submitter_can_withdraw(client, service, act_as, sample_markdown_file):
    await _enable(service)
    approval_id = await _held(service, sample_markdown_file, user="alice")

    act_as("bob", Role.USER)
    assert (await client.post(f"/api/v1/approvals/{approval_id}/withdraw")).status_code == 404
    act_as("boss", Role.ADMIN)
    assert (await client.post(f"/api/v1/approvals/{approval_id}/withdraw")).status_code == 403
    act_as("alice", Role.USER)
    response = await client.post(f"/api/v1/approvals/{approval_id}/withdraw")
    assert response.status_code == 200
    assert response.json()["result"]["status"] == "withdrawn"


@pytest.mark.asyncio
async def test_preview_lists_and_reads_staged_files(client, service, act_as, sample_markdown_file):
    await _enable(service)
    approval_id = await _held(service, sample_markdown_file)
    act_as("boss", Role.ADMIN)

    tree = (await client.get(f"/api/v1/approvals/{approval_id}/tree")).json()["result"]
    files = [entry["path"] for entry in tree["entries"] if not entry["is_dir"]]
    assert files
    assert not any(path.rsplit("/", 1)[-1] == ".artifact_manifest.json" for path in files)
    preview = await client.get(
        f"/api/v1/approvals/{approval_id}/content", params={"path": files[0]}
    )
    assert preview.status_code == 200, preview.text
    assert preview.json()["result"]["content"]

    escape = await client.get(
        f"/api/v1/approvals/{approval_id}/content", params={"path": "../record.json"}
    )
    assert escape.status_code == 400


@pytest.mark.asyncio
async def test_other_accounts_cannot_see_records(client, service, act_as, sample_markdown_file):
    await _enable(service)
    approval_id = await _held(service, sample_markdown_file)

    act_as("boss", Role.ADMIN, account="elsewhere")
    assert (await client.get(f"/api/v1/approvals/{approval_id}")).status_code == 404


@pytest.mark.asyncio
async def test_batch_reports_per_item_results(client, service, act_as, sample_markdown_file):
    await _enable(service)
    first = await _held(service, sample_markdown_file)
    second = await _held(service, sample_markdown_file)
    act_as("boss", Role.ADMIN)
    await client.post(f"/api/v1/approvals/{second}/reject", json={"note": "dup"})

    response = await client.post(
        "/api/v1/approvals/batch",
        json={"ids": [first, second], "action": "reject", "note": "cleanup"},
    )

    results = {item["id"]: item for item in response.json()["result"]["results"]}
    assert results[first]["status"] == "rejected"
    assert results[second]["error"]["code"] == "APPROVAL_STATE_CONFLICT"


@pytest.mark.asyncio
async def test_users_cannot_decide_through_batch(client, service, act_as, sample_markdown_file):
    await _enable(service)
    approval_id = await _held(service, sample_markdown_file, user="alice")
    act_as("bob", Role.USER)

    response = await client.post(
        "/api/v1/approvals/batch", json={"ids": [approval_id], "action": "approve"}
    )

    assert response.json()["result"]["results"][0]["error"]["code"] == "PERMISSION_DENIED"


@pytest.mark.asyncio
async def test_content_root_override_is_rejected(client, service, act_as, sample_markdown_file):
    await _enable(service)
    approval_id = await _held(service, sample_markdown_file)
    act_as("boss", Role.ADMIN)

    response = await client.post(
        f"/api/v1/approvals/{approval_id}/approve", json={"to": "viking://resources"}
    )

    assert response.status_code == 400
    record = (await client.get(f"/api/v1/approvals/{approval_id}")).json()["result"]
    assert record["status"] == "pending"


@pytest.mark.asyncio
async def test_expired_item_cannot_be_approved(client, service, act_as, sample_markdown_file):
    from datetime import datetime, timedelta, timezone

    from openviking.approval.store import ApprovalStore

    await _enable(service)
    approval_id = await _held(service, sample_markdown_file)
    store = ApprovalStore(service.viking_fs._async_agfs)
    record = await store.get(ACCOUNT, approval_id)
    from dataclasses import replace

    await store._write(
        replace(record, expires_at=datetime.now(timezone.utc) - timedelta(minutes=1))
    )
    act_as("boss", Role.ADMIN)

    response = await client.post(f"/api/v1/approvals/{approval_id}/approve", json={})

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_retry_endpoint_reruns_a_failed_commit(client, service, act_as, sample_markdown_file):
    from openviking.approval.store import ApprovalStatus, ApprovalStore

    await _enable(service)
    approval_id = await _held(service, sample_markdown_file)
    store = ApprovalStore(service.viking_fs._async_agfs)
    await store.transition(ACCOUNT, approval_id, to=ApprovalStatus.APPROVED, actor="boss")
    await store.transition(ACCOUNT, approval_id, to=ApprovalStatus.COMMIT_FAILED)
    act_as("boss", Role.ADMIN)

    response = await client.post(f"/api/v1/approvals/{approval_id}/retry")
    assert response.status_code == 200, response.text
    await approval_service_for(service).drain()

    record = (await client.get(f"/api/v1/approvals/{approval_id}")).json()["result"]
    assert record["status"] == "committed", record
