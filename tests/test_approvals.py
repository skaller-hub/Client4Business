import uuid
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_create_request_and_idempotency() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        headers = {
            "X-User-Id": "user-1",
            "X-Workspace-Id": "workspace-1",
            "X-User-Permissions": "approval:create,approval.read,approval:decide,approval:cancel",
            "Idempotency-Key": "req-1",
        }

        payload = {
            "source_type": "publication",
            "source_id": "source-123",
            "title": "Test approval",
            "description": "Test description",
            "reviewer_user_ids": ["reviewer-1"],
        }

        response = await client.post(
            "/api/v1/workspaces/workspace-1/approval-requests",
            json=payload,
            headers=headers,
        )
        assert response.status_code == 201, response.text
        body = response.json()
        assert body["workspace_id"] == "workspace-1"
        assert body["status"] == "pending"

        second_response = await client.post(
            "/api/v1/workspaces/workspace-1/approval-requests",
            json=payload,
            headers=headers,
        )
        assert second_response.status_code == 201, second_response.text
        assert second_response.json()["id"] == body["id"]


@pytest.mark.asyncio
async def test_workspace_isolation_returns_forbidden() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        headers = {
            "X-User-Id": "user-2",
            "X-Workspace-Id": "workspace-2",
            "X-User-Permissions": "approval:create,approval.read,approval:decide,approval:cancel",
        }

        response = await client.get(
            "/api/v1/workspaces/workspace-1/approval-requests",
            headers=headers,
        )
        assert response.status_code == 403, response.text
        assert response.json()["detail"] == "Workspace access denied"


@pytest.mark.asyncio
async def test_permissions_required_for_action() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # First: create the approval request using only `approval:create` (should succeed)
        create_headers = {
            "X-User-Id": "user-3",
            "X-Workspace-Id": "workspace-3",
            "X-User-Permissions": "approval:create,approval.read",
        }

        create_resp = await client.post(
            "/api/v1/workspaces/workspace-3/approval-requests",
            json={
                "source_type": "script",
                "source_id": "source-456",
                "title": "No decide permission",
                "description": "Should fail",
                "reviewer_user_ids": [],
            },
            headers=create_headers,
        )
        assert create_resp.status_code == 201, create_resp.text
        request_id = create_resp.json()["id"]

        # Second: attempt to make a decision without `approval:decide` (must be forbidden)
        decision_resp = await client.post(
            f"/api/v1/workspaces/workspace-3/approval-requests/{request_id}/decision",
            json={"decision": "approve"},
            headers=create_headers,
        )
        assert decision_resp.status_code == 403, decision_resp.text
        assert decision_resp.json()["detail"] == "Not enough permissions"


@pytest.mark.asyncio
async def test_terminal_status_cannot_be_changed() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        headers = {
            "X-User-Id": "user-4",
            "X-Workspace-Id": "workspace-4",
            "X-User-Permissions": "approval:create,approval.read,approval:decide,approval:cancel",
            "Idempotency-Key": f"terminal-{uuid.uuid4()}",
        }

        create_response = await client.post(
            "/api/v1/workspaces/workspace-4/approval-requests",
            json={
                "source_type": "scenario",
                "source_id": "source-789",
                "title": "Terminal state test",
                "description": "desc",
                "reviewer_user_ids": ["reviewer-a"],
            },
            headers=headers,
        )
        assert create_response.status_code == 201, create_response.text
        request_id = create_response.json()["id"]

        approve_response = await client.post(
            f"/api/v1/workspaces/workspace-4/approval-requests/{request_id}/decision",
            json={"decision": "approve"},
            headers=headers,
        )
        assert approve_response.status_code == 200, approve_response.text

        second_decision_response = await client.post(
            f"/api/v1/workspaces/workspace-4/approval-requests/{request_id}/decision",
            json={"decision": "reject"},
            headers=headers,
        )
        assert second_decision_response.status_code == 400, second_decision_response.text
        assert second_decision_response.json()["detail"] == "Cannot change immutable terminal state"


@pytest.mark.asyncio
async def test_health_and_ready_endpoints() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        health_response = await client.get("/health")
        ready_response = await client.get("/ready")

        assert health_response.status_code == 200
        assert ready_response.status_code == 200
        assert health_response.json() == {"status": "ok"}
        assert ready_response.json() == {"status": "ok"}
