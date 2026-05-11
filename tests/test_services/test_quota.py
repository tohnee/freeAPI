import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from app.services.quota import check_and_deduct_quota, record_usage, get_user_usage
from app.models.user import User
from app.services.provider_registry import create_provider


@pytest.mark.asyncio
class TestQuota:
    async def test_quota_available_for_new_user(self, db_session: AsyncSession, test_user):
        ok = await check_and_deduct_quota(db_session, test_user.id)
        assert ok is True

    async def test_quota_exhausted(self, db_session: AsyncSession, test_user: User):
        test_user.daily_quota = 10
        provider = await create_provider(db_session, {"name": "P", "base_url": "https://p.com"})
        for _ in range(3):
            await record_usage(db_session, test_user.id, provider.id, "test", prompt_tokens=5, completion_tokens=0, latency_ms=10, success=True)
        ok = await check_and_deduct_quota(db_session, test_user.id)
        assert ok is False

    async def test_get_usage(self, db_session: AsyncSession, test_user):
        provider = await create_provider(db_session, {"name": "P", "base_url": "https://p.com"})
        await record_usage(db_session, test_user.id, provider.id, "test", prompt_tokens=100, completion_tokens=50, latency_ms=200, success=True)

        usage = await get_user_usage(db_session, test_user.id)
        assert usage["total_requests_today"] == 1
        assert usage["prompt_tokens_today"] == 100
        assert usage["completion_tokens_today"] == 50
