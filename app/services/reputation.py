from sqlalchemy import select, func, cast, Integer
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.usage_record import UsageRecord
from app.models.provider import Provider


async def compute_reputation(db: AsyncSession, provider_id: int) -> float:
    provider = await db.get(Provider, provider_id)
    if not provider:
        return 0.0

    uptime = provider.reliability_score

    result = await db.execute(
        select(
            func.count(UsageRecord.id),
            func.sum(cast(UsageRecord.success, Integer)),
        ).where(UsageRecord.provider_id == provider_id)
    )
    total, successful = result.one()
    success_rate = (successful / total) if total and total > 0 else 1.0

    result = await db.execute(
        select(func.avg(UsageRecord.latency_ms)).where(
            UsageRecord.provider_id == provider_id,
            UsageRecord.success == True,
        )
    )
    avg_latency = result.scalar() or 5000
    latency_score = 5.0 if avg_latency < 1000 else (4.0 if avg_latency < 3000 else (3.0 if avg_latency < 5000 else 2.0))

    score = (0.25 * (uptime * 5.0) + 0.20 * (success_rate * 5.0) + 0.20 * latency_score + 0.35 * 5.0)
    return round(min(5.0, score), 2)
