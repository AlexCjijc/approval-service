# tests/test_requests.py
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from app.main import app
from app.core.database import get_db, Base

# Test database
TEST_DATABASE_URL = "sqlite+aiosqlite:///./test.db"


@pytest_asyncio.fixture
async def db_session():
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async_session = async_sessionmaker(engine, expire_on_commit=False)

    async with async_session() as session:
        yield session

    await engine.dispose()


@pytest_asyncio.fixture
async def async_client(db_session):
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_create_approval_request(async_client):
    workspace_id = "workspace_test"

    response = await async_client.post(
        f"/api/v1/workspaces/{workspace_id}/approval-requests",
        json={
            "source_type": "publication",
            "source_id": "pub_123",
            "title": "Test Request",
            "description": "Test description",
            "reviewer_user_ids": ["user1", "user2"],
            "idempotency_key": "idempotent_123"
        },
        headers={
            "X-Workspace-Id": workspace_id,
            "X-User-Id": "test_user",
            "X-Permissions": "approval:read,approval:create,approval:decide,approval:cancel"
        }
    )

    assert response.status_code == 201
    data = response.json()
    assert data["workspace_id"] == workspace_id
    assert data["source_type"] == "publication"
    assert data["status"] == "pending"
    assert "id" in data


@pytest.mark.asyncio
async def test_idempotent_create(async_client):
    workspace_id = "workspace_test"
    idempotency_key = "idempotent_456"

    # First request
    response1 = await async_client.post(
        f"/api/v1/workspaces/{workspace_id}/approval-requests",
        json={
            "source_type": "publication",
            "source_id": "pub_456",
            "title": "Test Request",
            "description": "Test description",
            "reviewer_user_ids": ["user1"],
            "idempotency_key": idempotency_key
        },
        headers={
            "X-Workspace-Id": workspace_id,
            "X-User-Id": "test_user"
        }
    )

    assert response1.status_code == 201
    request_id = response1.json()["id"]

    # Second request with same idempotency key
    response2 = await async_client.post(
        f"/api/v1/workspaces/{workspace_id}/approval-requests",
        json={
            "source_type": "publication",
            "source_id": "pub_456",
            "title": "Test Request",
            "description": "Test description",
            "reviewer_user_ids": ["user1"],
            "idempotency_key": idempotency_key
        },
        headers={
            "X-Workspace-Id": workspace_id,
            "X-User-Id": "test_user"
        }
    )

    assert response2.status_code == 201
    assert response2.json()["id"] == request_id


@pytest.mark.asyncio
async def test_approve_request(async_client):
    workspace_id = "workspace_test"

    # Create request
    create_response = await async_client.post(
        f"/api/v1/workspaces/{workspace_id}/approval-requests",
        json={
            "source_type": "publication",
            "source_id": "pub_789",
            "title": "Test Request",
            "description": "Test description",
            "reviewer_user_ids": ["user1"]
        },
        headers={
            "X-Workspace-Id": workspace_id,
            "X-User-Id": "test_user"
        }
    )

    assert create_response.status_code == 201
    request_id = create_response.json()["id"]

    # Approve request
    approve_response = await async_client.post(
        f"/api/v1/workspaces/{workspace_id}/approval-requests/{request_id}/approve",
        json={"comment": "Approved!"},
        headers={
            "X-Workspace-Id": workspace_id,
            "X-User-Id": "approver_user"
        }
    )

    assert approve_response.status_code == 200
    data = approve_response.json()
    assert data["status"] == "approved"
    assert data["decision_comment"] == "Approved!"
    assert data["decision_by"] == "approver_user"


@pytest.mark.asyncio
async def test_cannot_approve_twice(async_client):
    workspace_id = "workspace_test"

    # Create request
    create_response = await async_client.post(
        f"/api/v1/workspaces/{workspace_id}/approval-requests",
        json={
            "source_type": "publication",
            "source_id": "pub_101",
            "title": "Test Request",
            "description": "Test description",
            "reviewer_user_ids": ["user1"]
        },
        headers={
            "X-Workspace-Id": workspace_id,
            "X-User-Id": "test_user"
        }
    )

    assert create_response.status_code == 201
    request_id = create_response.json()["id"]

    # Approve once
    approve_response = await async_client.post(
        f"/api/v1/workspaces/{workspace_id}/approval-requests/{request_id}/approve",
        json={"comment": "Approved!"},
        headers={
            "X-Workspace-Id": workspace_id,
            "X-User-Id": "approver_user"
        }
    )
    assert approve_response.status_code == 200

    # Try to approve again
    response = await async_client.post(
        f"/api/v1/workspaces/{workspace_id}/approval-requests/{request_id}/approve",
        json={"comment": "Should fail"},
        headers={
            "X-Workspace-Id": workspace_id,
            "X-User-Id": "approver_user"
        }
    )

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_workspace_isolation(async_client):
    workspace1 = "workspace_1"
    workspace2 = "workspace_2"

    # Create request in workspace 1
    create_response = await async_client.post(
        f"/api/v1/workspaces/{workspace1}/approval-requests",
        json={
            "source_type": "publication",
            "source_id": "pub_111",
            "title": "Workspace 1 Request",
            "description": "Test",
            "reviewer_user_ids": []
        },
        headers={
            "X-Workspace-Id": workspace1,
            "X-User-Id": "test_user"
        }
    )

    assert create_response.status_code == 201
    request_id = create_response.json()["id"]

    # Try to access from workspace 2
    response = await async_client.get(
        f"/api/v1/workspaces/{workspace2}/approval-requests/{request_id}",
        headers={
            "X-Workspace-Id": workspace2,
            "X-User-Id": "test_user"
        }
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_list_requests(async_client):
    import time
    workspace_id = f"workspace_list_test_{int(time.time())}"  # Уникальный ID

    # Create multiple requests
    for i in range(3):
        response = await async_client.post(
            f"/api/v1/workspaces/{workspace_id}/approval-requests",
            json={
                "source_type": "publication",
                "source_id": f"pub_{i}",
                "title": f"Request {i}",
                "description": "Test",
                "reviewer_user_ids": []
            },
            headers={
                "X-Workspace-Id": workspace_id,
                "X-User-Id": "test_user"
            }
        )
        assert response.status_code == 201

    # List requests
    response = await async_client.get(
        f"/api/v1/workspaces/{workspace_id}/approval-requests?limit=10&offset=0",
        headers={
            "X-Workspace-Id": workspace_id,
            "X-User-Id": "test_user"
        }
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 3
    assert len(data["requests"]) == 3


@pytest.mark.asyncio
async def test_reject_request(async_client):
    workspace_id = "workspace_test"

    # Create request
    create_response = await async_client.post(
        f"/api/v1/workspaces/{workspace_id}/approval-requests",
        json={
            "source_type": "publication",
            "source_id": "pub_reject",
            "title": "Test Request",
            "description": "Test description",
            "reviewer_user_ids": ["user1"]
        },
        headers={
            "X-Workspace-Id": workspace_id,
            "X-User-Id": "test_user"
        }
    )

    assert create_response.status_code == 201
    request_id = create_response.json()["id"]

    # Reject request
    reject_response = await async_client.post(
        f"/api/v1/workspaces/{workspace_id}/approval-requests/{request_id}/reject",
        json={"reason": "Brand tone is wrong"},
        headers={
            "X-Workspace-Id": workspace_id,
            "X-User-Id": "approver_user"
        }
    )

    assert reject_response.status_code == 200
    data = reject_response.json()
    assert data["status"] == "rejected"
    assert data["decision_comment"] == "Brand tone is wrong"
    assert data["decision_by"] == "approver_user"


@pytest.mark.asyncio
async def test_cancel_request(async_client):
    workspace_id = "workspace_test"

    # Create request
    create_response = await async_client.post(
        f"/api/v1/workspaces/{workspace_id}/approval-requests",
        json={
            "source_type": "publication",
            "source_id": "pub_cancel",
            "title": "Test Request",
            "description": "Test description",
            "reviewer_user_ids": ["user1"]
        },
        headers={
            "X-Workspace-Id": workspace_id,
            "X-User-Id": "test_user"
        }
    )

    assert create_response.status_code == 201
    request_id = create_response.json()["id"]

    # Cancel request
    cancel_response = await async_client.post(
        f"/api/v1/workspaces/{workspace_id}/approval-requests/{request_id}/cancel",
        json={"reason": "Draft was removed"},
        headers={
            "X-Workspace-Id": workspace_id,
            "X-User-Id": "approver_user"
        }
    )

    assert cancel_response.status_code == 200
    data = cancel_response.json()
    assert data["status"] == "cancelled"
    assert data["decision_comment"] == "Draft was removed"
    assert data["decision_by"] == "approver_user"