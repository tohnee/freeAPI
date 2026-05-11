import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from app.services.reputation import compute_reputation
from app.services.provider_registry import create_provider
from app.services.quota import record_usage


@pytest.mark.asyncio
async def test_reputation_default_high(db_session: AsyncSession):
    provider = await create_provider(db_session, {
        "name": "Good", "base_url": "https://good.com", "reliability_score": 1.0,
    })
    score = await compute_reputation(db_session, provider.id)
    assert score > 4.0
    assert score <= 5.0


@pytest.mark.asyncio
async def test_reputation_with_failures(db_session: AsyncSession, test_user):
    provider = await create_provider(db_session, {"name": "Unstable", "base_url": "https://unstable.com"})
    for _ in range(10):
        await record_usage(db_session, test_user.id, provider.id, "test", 10, 5, 3000, success=False)
    score = await compute_reputation(db_session, provider.id)
    assert score < 5.0


@pytest.mark.asyncio
async def test_reputation_nonexistent_provider(db_session: AsyncSession):
    score = await compute_reputation(db_session, 9999)
    assert score == 0.0
