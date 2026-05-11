import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.database import get_db
from app.services.provider_registry import create_provider
from app.models.model_entry import ModelEntry


@pytest.mark.asyncio
async def test_list_models_requires_auth(db_session):
    async def override_get_db():
        yield db_session
    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/models")
    assert resp.status_code == 401
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_list_models_returns_providers(db_session, test_user):
    async def override_get_db():
        yield db_session
    app.dependency_overrides[get_db] = override_get_db

    p = await create_provider(db_session, {"name": "P1", "base_url": "https://p1.com"})
    db_session.add(ModelEntry(provider_id=p.id, model_name="gpt-4", model_type="chat"))
    await db_session.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get(
            "/api/v1/models",
            headers={"Authorization": "Bearer fk-test-key-123"},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["data"]) >= 1
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_model_providers_endpoint(db_session, test_user):
    async def override_get_db():
        yield db_session
    app.dependency_overrides[get_db] = override_get_db

    p = await create_provider(db_session, {"name": "P1", "base_url": "https://p1.com"})
    db_session.add(ModelEntry(provider_id=p.id, model_name="llama3-70b", model_type="chat"))
    await db_session.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get(
            "/api/v1/models/llama3-70b/providers",
            headers={"Authorization": "Bearer fk-test-key-123"},
        )
    assert resp.status_code == 200
    assert resp.json()["model"] == "llama3-70b"
    assert len(resp.json()["providers"]) == 1
    app.dependency_overrides.clear()
