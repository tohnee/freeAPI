import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from app.services.router import (
    select_provider, RouteResult, find_alternative_models,
    SmartStrategy, ReliabilityFirstStrategy,
)
from app.models.provider import Provider
from app.models.model_entry import ModelEntry
from app.services.provider_registry import create_provider


class TestScoring:
    def test_smart_strategy_prefers_active_reliable(self):
        latencies = {1: 200, 2: 500}
        scorer = SmartStrategy(latencies)
        p1 = Provider(id=1, name="Fast", status="active", reliability_score=0.99, base_url="")
        p2 = Provider(id=2, name="Slow", status="degraded", reliability_score=0.5, base_url="")
        assert scorer.score(p1) > scorer.score(p2)

    def test_reliability_first(self):
        scorer = ReliabilityFirstStrategy()
        p1 = Provider(id=1, name="A", reliability_score=0.9, status="active", base_url="")
        p2 = Provider(id=2, name="B", reliability_score=0.5, status="active", base_url="")
        assert scorer.score(p1) > scorer.score(p2)


@pytest.mark.asyncio
class TestRouter:
    async def test_select_provider_found(self, db_session: AsyncSession):
        provider = await create_provider(db_session, {
            "name": "Test", "base_url": "https://api.test.com/v1"
        })
        model = ModelEntry(provider_id=provider.id, model_name="llama3-70b", model_type="chat")
        db_session.add(model)
        await db_session.commit()

        result = await select_provider(db_session, "llama3-70b")
        assert result is not None
        assert isinstance(result, RouteResult)
        assert result.provider.id == provider.id

    async def test_select_provider_not_found(self, db_session: AsyncSession):
        result = await select_provider(db_session, "nonexistent-model")
        assert result is None

    async def test_excludes_providers(self, db_session: AsyncSession):
        p = await create_provider(db_session, {"name": "P", "base_url": "https://p.com"})
        db_session.add(ModelEntry(provider_id=p.id, model_name="test-model", model_type="chat"))
        await db_session.commit()

        result = await select_provider(db_session, "test-model", excluded_providers={p.id})
        assert result is None

    async def test_prefers_higher_reliability(self, db_session: AsyncSession):
        p1 = await create_provider(db_session, {"name": "Stable", "base_url": "https://stable.com"})
        p2 = await create_provider(db_session, {"name": "Unstable", "base_url": "https://unstable.com"})
        p1.reliability_score = 0.99
        p2.reliability_score = 0.3
        db_session.add(ModelEntry(provider_id=p1.id, model_name="test-model", model_type="chat"))
        db_session.add(ModelEntry(provider_id=p2.id, model_name="test-model", model_type="chat"))
        await db_session.commit()

        result = await select_provider(db_session, "test-model", strategy="reliability_first")
        assert result is not None
        assert result.provider.id == p1.id

    async def test_find_alternative_models(self, db_session: AsyncSession):
        p = await create_provider(db_session, {"name": "P", "base_url": "https://p.com"})
        db_session.add(ModelEntry(provider_id=p.id, model_name="target", model_type="chat"))
        db_session.add(ModelEntry(provider_id=p.id, model_name="alt-1", model_type="chat"))
        db_session.add(ModelEntry(provider_id=p.id, model_name="alt-2", model_type="chat"))
        await db_session.commit()

        alternatives = await find_alternative_models(db_session, "target")
        assert len(alternatives) > 0
        assert "target" not in alternatives
