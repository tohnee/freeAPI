import asyncio
from celery import shared_task
from app.database import async_session_factory
from app.scanner.validators import validate_provider_endpoint
from app.services.provider_registry import get_provider, update_provider_status


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def scan_provider(self, provider_id: int):
    provider_data = asyncio.run(_get_provider(provider_id))
    if not provider_data:
        return {"error": f"Provider {provider_id} not found"}

    base_url, auth = provider_data
    result = asyncio.run(validate_provider_endpoint(base_url, auth))
    status = "active" if result["valid"] else "failed"

    async def _update():
        async with async_session_factory() as db:
            await update_provider_status(db, provider_id, status)
    asyncio.run(_update())

    return {"provider_id": provider_id, "valid": result["valid"], "latency_ms": result.get("latency_ms"), "status": status}


async def _get_provider(provider_id: int):
    async with async_session_factory() as db:
        provider = await get_provider(db, provider_id)
        if provider:
            return (provider.base_url, provider.auth_credential)
        return None
