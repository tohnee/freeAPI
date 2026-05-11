import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.database import get_db
from app.services.provider_registry import create_provider


@pytest.mark.asyncio
async def test_contribute_provider_requires_auth(db_session):
    async def override_get_db():
        yield db_session
    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post("/api/v1/providers/contribute", json={
            "name": "My Provider",
            "base_url": "https://my-provider.example.com/v1",
        })
    assert resp.status_code == 401
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_contribute_provider_success(db_session, test_user):
    async def override_get_db():
        yield db_session
    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/providers/contribute",
            json={
                "name": "My Provider",
                "base_url": "https://my-provider.example.com/v1",
                "auth_type": "api_key",
                "auth_credential": "sk-test",
            },
            headers={"Authorization": "Bearer fk-test-key-123"},
        )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "My Provider"
    assert data["status"] == "pending_validation"
    assert "id" in data
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_contribute_provider_minimal_fields(db_session, test_user):
    async def override_get_db():
        yield db_session
    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/providers/contribute",
            json={"name": "Minimal", "base_url": "https://minimal.example.com"},
            headers={"Authorization": "Bearer fk-test-key-123"},
        )
    assert resp.status_code == 201
    data = resp.json()
    assert data["status"] == "pending_validation"
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_list_providers_requires_auth(db_session):
    async def override_get_db():
        yield db_session
    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/providers")
    assert resp.status_code == 401
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_list_providers_returns_data(db_session, test_user):
    async def override_get_db():
        yield db_session
    app.dependency_overrides[get_db] = override_get_db

    await create_provider(db_session, {"name": "Test Provider", "base_url": "https://test.com/v1"})

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get(
            "/api/v1/providers",
            headers={"Authorization": "Bearer fk-test-key-123"},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 1
    assert any(p["name"] == "Test Provider" for p in data)
    app.dependency_overrides.clear()
