from dataclasses import dataclass
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.provider import Provider
from app.models.model_entry import ModelEntry
from app.scanner.validators import validate_provider_endpoint


@dataclass
class ScanResult:
    provider_id: int
    valid: bool
    latency_ms: float | None
    detected_models: list[str]
    error: str | None = None


async def scan_provider_endpoint(db: AsyncSession, provider_id: int) -> ScanResult:
    provider = await db.get(Provider, provider_id)
    if not provider:
        return ScanResult(provider_id=provider_id, valid=False, latency_ms=None, detected_models=[], error="Provider not found")

    validation = await validate_provider_endpoint(provider.base_url, provider.auth_credential)
    if not validation["valid"]:
        provider.status = "failed"
        await db.commit()
        return ScanResult(provider_id=provider_id, valid=False, latency_ms=None, detected_models=[], error=validation.get("error"))

    detected = await _probe_models(provider.base_url, provider.auth_credential)
    provider.status = "active"

    existing = await db.execute(select(ModelEntry).where(ModelEntry.provider_id == provider_id))
    existing_names = {m.model_name for m in existing.scalars().all()}
    for model_name in detected:
        if model_name not in existing_names:
            db.add(ModelEntry(provider_id=provider_id, model_name=model_name, model_type="chat", source="scanner"))
    await db.commit()

    return ScanResult(provider_id=provider_id, valid=True, latency_ms=validation.get("latency_ms"), detected_models=detected)


async def _probe_models(base_url: str, api_key: str | None = None, limit: int = 5) -> list[str]:
    import httpx

    url = f"{base_url.rstrip('/')}/models"
    headers = {}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code == 200:
                data = resp.json()
                raw = data.get("data", data)
                if isinstance(raw, list):
                    return [m.get("id", m) if isinstance(m, dict) else str(m) for m in raw[:limit]]
    except Exception:
        pass
    return []


async def scan_all_providers(db: AsyncSession) -> list[ScanResult]:
    result = await db.execute(select(Provider).where(Provider.is_active == True))
    providers = result.scalars().all()
    results = []
    for provider in providers:
        scan = await scan_provider_endpoint(db, provider.id)
        results.append(scan)
    return results
