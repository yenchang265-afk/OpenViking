# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd.
# SPDX-License-Identifier: AGPL-3.0
"""With approval on, gated users cannot write permanent content around the queue."""

import pytest

from openviking.server.auth import get_request_context
from openviking.server.identity import RequestContext, Role
from openviking_cli.session.user_id import UserIdentifier

ACCOUNT = "default"


@pytest.fixture
def act_as(app):
    current = {"ctx": RequestContext(user=UserIdentifier(ACCOUNT, "alice"), role=Role.USER)}
    app.dependency_overrides[get_request_context] = lambda: current["ctx"]

    def switch(role: str, user: str = "alice") -> None:
        current["ctx"] = RequestContext(user=UserIdentifier(ACCOUNT, user), role=role)

    yield switch
    app.dependency_overrides.pop(get_request_context, None)


async def _policy(service, enabled: bool = True) -> None:
    await service.runtime_config_manager.patch_account(ACCOUNT, {"approval": {"enabled": enabled}})


def _assert_blocked(response) -> None:
    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "APPROVAL_REQUIRED"


@pytest.mark.asyncio
async def test_content_write_into_resources_is_blocked(client, service, act_as):
    await _policy(service)

    response = await client.post(
        "/api/v1/content/write",
        json={"uri": "viking://resources/sneaky.md", "content": "# hi", "mode": "create"},
    )

    _assert_blocked(response)
    assert not await service.viking_fs.exists(
        "viking://resources/sneaky.md",
        ctx=RequestContext(user=UserIdentifier(ACCOUNT, "root"), role=Role.ROOT),
    )


@pytest.mark.asyncio
async def test_batch_write_into_resources_is_blocked(client, service, act_as):
    await _policy(service)

    response = await client.post(
        "/api/v1/content/batch-write",
        json={
            "root_uri": "viking://resources",
            "operations": [{"uri": "viking://resources/a.md", "content": "a", "mode": "create"}],
        },
    )

    _assert_blocked(response)


@pytest.mark.asyncio
async def test_copy_or_move_into_resources_is_blocked(client, service, act_as):
    await _policy(service)

    for verb in ("cp", "mv"):
        response = await client.post(
            f"/api/v1/fs/{verb}",
            json={
                "from_uri": "viking://user/alice/memories/notes.md",
                "to_uri": "viking://resources/notes.md",
            },
        )
        _assert_blocked(response)


@pytest.mark.asyncio
async def test_moves_within_resources_are_not_blocked(client, service, act_as):
    await _policy(service)

    response = await client.post(
        "/api/v1/fs/mv",
        json={"from_uri": "viking://resources/missing.md", "to_uri": "viking://resources/b.md"},
    )

    # The guard lets it through; the missing source is the only problem.
    assert response.status_code != 403, response.text


@pytest.mark.asyncio
async def test_webdav_put_is_blocked(client, service, act_as):
    await _policy(service)

    response = await client.put("/webdav/resources/sneaky.md", content=b"# hi")

    assert response.status_code == 403
    assert "add_resource" in response.text


@pytest.mark.asyncio
async def test_pack_import_into_resources_is_blocked(client, service, act_as):
    await _policy(service)

    response = await client.post(
        "/api/v1/pack/import",
        json={"temp_file_id": "does-not-matter", "parent": "viking://resources"},
    )

    # Refused before the upload is touched, by the role check or the approval guard.
    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] in {"APPROVAL_REQUIRED", "PERMISSION_DENIED"}


@pytest.mark.asyncio
async def test_admins_and_disabled_policy_are_not_blocked(client, service, act_as):
    await _policy(service)
    act_as(Role.ADMIN, "boss")
    admin = await client.post(
        "/api/v1/content/write",
        json={"uri": "viking://resources/admin.md", "content": "# ok", "mode": "create"},
    )
    assert admin.status_code == 200, admin.text

    await _policy(service, enabled=False)
    act_as(Role.USER)
    user = await client.post(
        "/api/v1/content/write",
        json={"uri": "viking://resources/user.md", "content": "# ok", "mode": "create"},
    )
    assert user.status_code != 403, user.text
