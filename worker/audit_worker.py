import asyncio
import time
from celery import shared_task
from app.database import async_session_factory
from app.models.audit_log import AuditLog
from app.middleware.audit import compute_request_hash


@shared_task
def log_request_async(
    user_id: int,
    provider_id: int,
    model_name: str,
    prompt_tokens: int,
    completion_tokens: int,
    latency_ms: float,
    status_code: int,
    flagged: bool = False,
):
    async def _log():
        async with async_session_factory() as db:
            log = AuditLog(
                user_id=user_id,
                provider_id=provider_id,
                model_name=model_name,
                request_hash=compute_request_hash(user_id, model_name, time.time()),
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                latency_ms=latency_ms,
                status_code=status_code,
                flagged=flagged,
            )
            db.add(log)
            await db.commit()
    asyncio.run(_log())
