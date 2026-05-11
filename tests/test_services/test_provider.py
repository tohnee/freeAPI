import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from app.services.provider_registry import (
    create_provider, get_provider, list_providers,
    get_models_for_model_name, list_available_models,
)
from app.models.model_entry import ModelEntry


@pytest.mark.asyncio
class TestProviderRegistry:
    async def test_create_provider(self, db_session: AsyncSession):
        provider = await create_provider(db_session, {
            "name": "Test Provider",
            "base_url": "https://api.test.com/v1",
            "auth_type": "api_key",
        })
        assert provider.id is not None
        assert provider.name == "Test Provider"

    async def test_get_provider(self, db_session: AsyncSession):
        provider = await create_provider(db_session, {
            "name": "Test", "base_url": "https://api.test.com/v1"
        })
        found = await get_provider(db_session, provider.id)
        assert found is not None
        assert found.name == "Test"

    async def test_list_providers(self, db_session: AsyncSession):
        await create_provider(db_session, {"name": "A", "base_url": "https://a.com"})
        await create_provider(db_session, {"name": "B", "base_url": "https://b.com"})
        providers = await list_providers(db_session)
        assert len(providers) == 2

    async def test_get_models_for_model_name(self, db_session: AsyncSession):
        provider = await create_provider(db_session, {
            "name": "Test", "base_url": "https://api.test.com/v1"
        })
        model = ModelEntry(provider_id=provider.id, model_name="llama3-70b", model_type="chat")
        db_session.add(model)
        await db_session.commit()

        results = await get_models_for_model_name(db_session, "llama3-70b")
        assert len(results) == 1
        assert results[0][0].name == "Test"
        assert results[0][1].model_name == "llama3-70b"

    async def test_list_available_models(self, db_session: AsyncSession):
        p1 = await create_provider(db_session, {"name": "P1", "base_url": "https://p1.com"})
        p2 = await create_provider(db_session, {"name": "P2", "base_url": "https://p2.com"})
        db_session.add(ModelEntry(provider_id=p1.id, model_name="gpt-4", model_type="chat"))
        db_session.add(ModelEntry(provider_id=p2.id, model_name="gpt-4", model_type="chat"))
        db_session.add(ModelEntry(provider_id=p2.id, model_name="claude-3", model_type="chat"))
        await db_session.commit()

        models = await list_available_models(db_session)
        assert len(models) == 2
        gpt4 = [m for m in models if m["id"] == "gpt-4"][0]
        assert len(gpt4["providers"]) == 2
