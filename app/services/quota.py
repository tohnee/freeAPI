import datetime
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import get_settings
from app.models.user import User
from app.models.usage_record import UsageRecord

settings = get_settings()


async def check_and_deduct_quota(db: AsyncSession, user_id: int) -> bool:
    today = datetime.date.today()
    start = datetime.datetime.combine(today, datetime.time.min, tzinfo=datetime.timezone.utc)
    end = datetime.datetime.combine(today, datetime.time.max, tzinfo=datetime.timezone.utc)

    result = await db.execute(
        select(func.coalesce(func.sum(UsageRecord.prompt_tokens + UsageRecord.completion_tokens), 0))
        .where(
            UsageRecord.user_id == user_id,
            UsageRecord.created_at >= start,
            UsageRecord.created_at <= end,
        )
    )
    today_usage = result.scalar() or 0

    user = await db.get(User, user_id)
    if user and today_usage >= user.daily_quota:
        return False
    return True


async def record_usage(
    db: AsyncSession,
    user_id: int,
    provider_id: int,
    model_name: str,
    prompt_tokens: int,
    completion_tokens: int,
    latency_ms: float,
    success: bool,
):
    record = UsageRecord(
        user_id=user_id,
        provider_id=provider_id,
        model_name=model_name,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        latency_ms=latency_ms,
        success=success,
    )
    db.add(record)
    await db.commit()


async def get_user_usage(db: AsyncSession, user_id: int) -> dict:
    today = datetime.date.today()
    start = datetime.datetime.combine(today, datetime.time.min, tzinfo=datetime.timezone.utc)
    end = datetime.datetime.combine(today, datetime.time.max, tzinfo=datetime.timezone.utc)

    result = await db.execute(
        select(
            func.coalesce(func.sum(UsageRecord.prompt_tokens), 0),
            func.coalesce(func.sum(UsageRecord.completion_tokens), 0),
            func.count(UsageRecord.id),
        )
        .where(
            UsageRecord.user_id == user_id,
            UsageRecord.created_at >= start,
            UsageRecord.created_at <= end,
        )
    )
    prompt_tokens, completion_tokens, total_requests = result.one()

    user = await db.get(User, user_id)
    daily_quota = user.daily_quota if user else settings.default_daily_quota
    total_today = prompt_tokens + completion_tokens

    return {
        "total_requests_today": total_requests,
        "prompt_tokens_today": prompt_tokens,
        "completion_tokens_today": completion_tokens,
        "total_tokens_today": total_today,
        "daily_quota": daily_quota,
        "quota_remaining": max(0, daily_quota - total_today),
        "quota_reset": "00:00 UTC",
    }
