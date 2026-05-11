import hashlib
import time
from app.models.audit_log import AuditLog


def compute_request_hash(user_id: int, model: str, timestamp: float) -> str:
    raw = f"{user_id}:{model}:{timestamp}"
    return hashlib.sha256(raw.encode()).hexdigest()


async def log_request(
    db,
    user_id: int,
    provider_id: int,
    model_name: str,
    prompt_tokens: int,
    completion_tokens: int,
    latency_ms: float,
    status_code: int,
    flagged: bool = False,
):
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
