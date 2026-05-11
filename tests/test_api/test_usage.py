import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.database import get_db
from app.services.quota import record_usage
from app.services.provider_registry import create_provider


@pytest.mark.asyncio
async def test_usage_requires_auth(db_session):
    async def override_get_db():
        yield db_session
    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/usage")
    assert resp.status_code == 401
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_usage_returns_quota_info(db_session, test_user):
    async def override_get_db():
        yield db_session
    app.dependency_overrides[get_db] = override_get_db

    provider = await create_provider(db_session, {"name": "P", "base_url": "https://p.com"})
    await record_usage(db_session, test_user.id, provider.id, "test", 50, 25, 100, True)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get(
            "/api/v1/usage",
            headers={"Authorization": "Bearer fk-test-key-123"},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_requests_today"] >= 1
    assert "quota_remaining" in data
    app.dependency_overrides.clear()
