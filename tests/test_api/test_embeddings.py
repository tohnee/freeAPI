import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.database import get_db


@pytest.mark.asyncio
async def test_embedding_no_auth_returns_401(db_session):
    async def override_get_db():
        yield db_session
    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post("/api/v1/embeddings", json={
            "model": "text-embedding-3", "input": "Hello"
        })
    assert resp.status_code == 401
    app.dependency_overrides.clear()
