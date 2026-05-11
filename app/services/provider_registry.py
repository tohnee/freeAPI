from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.provider import Provider
from app.models.model_entry import ModelEntry


async def list_providers(db: AsyncSession, active_only: bool = True) -> list[Provider]:
    query = select(Provider)
    if active_only:
        query = query.where(Provider.is_active == True)
    result = await db.execute(query.order_by(Provider.name))
    return list(result.scalars().all())


async def get_provider(db: AsyncSession, provider_id: int) -> Provider | None:
    return await db.get(Provider, provider_id)


async def create_provider(db: AsyncSession, data: dict) -> Provider:
    provider = Provider(**data)
    db.add(provider)
    await db.commit()
    await db.refresh(provider)
    return provider


async def update_provider_status(db: AsyncSession, provider_id: int, status: str):
    await db.execute(
        update(Provider).where(Provider.id == provider_id).values(status=status)
    )
    await db.commit()


async def get_models_for_model_name(db: AsyncSession, model_name: str) -> list[tuple[Provider, ModelEntry]]:
    query = (
        select(Provider, ModelEntry)
        .join(ModelEntry, ModelEntry.provider_id == Provider.id)
        .where(
            ModelEntry.model_name == model_name,
            ModelEntry.is_active == True,
            Provider.is_active == True,
            Provider.status.in_(["active", "degraded"]),
        )
    )
    result = await db.execute(query)
    return list(result.all())


async def list_available_models(db: AsyncSession) -> list[dict]:
    query = (
        select(Provider, ModelEntry)
        .join(ModelEntry, ModelEntry.provider_id == Provider.id)
        .where(ModelEntry.is_active == True, Provider.is_active == True)
    )
    result = await db.execute(query)
    models = {}
    for provider, model_entry in result.all():
        key = model_entry.model_name
        if key not in models:
            models[key] = {
                "id": model_entry.model_name,
                "type": model_entry.model_type,
                "providers": [],
            }
        models[key]["providers"].append({
            "name": provider.name,
            "status": provider.status,
            "reliability": provider.reliability_score,
        })
    return list(models.values())
