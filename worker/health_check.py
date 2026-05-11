import asyncio
import logging
from celery import shared_task
from app.database import async_session_factory
from app.services.provider_registry import list_providers, get_provider
from app.services.health_monitor import update_health_state, compute_latency_percentiles
from app.services.reputation import compute_reputation
from app.scanner.validators import validate_provider_endpoint

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=2)
def check_provider_health(self, provider_id: int):
    result = asyncio.run(_check_and_update(provider_id))
    return result


async def _check_and_update(provider_id: int) -> dict:
    async with async_session_factory() as db:
        provider = await get_provider(db, provider_id)
        if not provider:
            return {"provider_id": provider_id, "error": "Provider not found"}

        probe_result = await validate_provider_endpoint(
            provider.base_url,
            provider.auth_credential,
        )

        latencies = probe_result.get("individual_latencies", [])
        is_healthy = probe_result.get("valid", False)

        new_status = await update_health_state(
            provider, db,
            is_healthy=is_healthy,
            latencies=latencies,
        )

        result = {
            "provider_id": provider_id,
            "valid": is_healthy,
            "status": new_status,
            "latency": probe_result.get("latency_ms"),
        }

        percentile = compute_latency_percentiles(latencies)
        result["latency_percentiles"] = percentile

        if probe_result.get("error"):
            result["error"] = probe_result["error"]

        return result


@shared_task
def run_all_health_checks():
    providers = asyncio.run(_fetch_active_providers())
    results = []
    for provider in providers:
        result = check_provider_health.delay(provider.id)
        results.append(result.id)
    return {"dispatched": len(providers), "task_ids": results}


async def _fetch_active_providers():
    async with async_session_factory() as db:
        return await list_providers(db, active_only=True)


@shared_task
def update_reputation_scores():
    providers = asyncio.run(_fetch_active_providers())
    results = []
    for provider in providers:
        async def _recompute(pid=provider.id):
            async with async_session_factory() as db:
                return {"provider_id": pid, "score": await compute_reputation(db, pid)}
        results.append(asyncio.run(_recompute()))
    return results
