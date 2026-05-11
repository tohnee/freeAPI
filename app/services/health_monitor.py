import datetime
import logging
from statistics import median, quantiles
from typing import Literal

logger = logging.getLogger(__name__)

ProviderStatus = Literal["active", "degraded", "down", "pending_validation", "failed"]

DEGRADED_AFTER_FAILURES = 2
DOWN_AFTER_FAILURES = 5
RECOVERY_AFTER_SUCCESSES = 3


def evaluate_health(
    current_status: ProviderStatus,
    consecutive_failures: int,
    consecutive_successes: int,
    error_rate_10s: float = 0.0,
) -> str:
    """State machine: determines next status based on health check results.

    active -> 2+ fails -> degraded
    degraded -> 5+ fails -> down
    degraded -> 3+ successes -> active
    down -> 3+ successes -> active
    """
    if current_status in ("pending_validation", "failed"):
        return current_status

    if current_status == "down":
        return "active" if consecutive_successes >= RECOVERY_AFTER_SUCCESSES else "down"

    if current_status == "degraded":
        if consecutive_failures >= DOWN_AFTER_FAILURES:
            return "down"
        if consecutive_successes >= RECOVERY_AFTER_SUCCESSES:
            return "active"
        return "degraded"

    if consecutive_failures >= DEGRADED_AFTER_FAILURES:
        return "degraded"

    return "active"


def compute_latency_percentiles(latencies: list[float]) -> dict[str, float]:
    """Compute p50, p95, p99 from a list of latency values (ms)."""
    if not latencies:
        return {"p50": 0.0, "p95": 0.0, "p99": 0.0}
    sorted_latencies = sorted(latencies)
    p50 = median(sorted_latencies)

    if len(sorted_latencies) >= 3:
        try:
            qs = quantiles(sorted_latencies, n=20)
            p95 = qs[18]
            p99 = qs[19]
        except (ValueError, IndexError):
            p95 = sorted_latencies[-1]
            p99 = sorted_latencies[-1]
    else:
        p95 = sorted_latencies[-1]
        p99 = sorted_latencies[-1]

    return {"p50": round(p50, 2), "p95": round(p95, 2), "p99": round(p99, 2)}


async def update_health_state(
    provider,
    db_session,
    *,
    is_healthy: bool,
    latencies: list[float],
) -> str:
    """Update provider's health tracking fields and compute new status.

    Call this after each health check cycle. Returns the new status.
    """
    from app.services.provider_registry import update_provider_status

    provider.consecutive_successes = (provider.consecutive_successes + 1) if is_healthy else 0
    provider.consecutive_failures = (provider.consecutive_failures + 1) if not is_healthy else 0
    provider.last_health_check_at = datetime.datetime.now(datetime.timezone.utc)

    percentile = compute_latency_percentiles(latencies) if is_healthy else {"p50": 0.0, "p95": 0.0, "p99": 0.0}
    error_rate = (
        provider.consecutive_failures / max(1, provider.consecutive_failures + provider.consecutive_successes)
    )

    new_status = evaluate_health(
        current_status=provider.status,
        consecutive_failures=provider.consecutive_failures,
        consecutive_successes=provider.consecutive_successes,
        error_rate_10s=error_rate,
    )

    if new_status != provider.status:
        logger.info(
            "Provider %d (%s) state: %s -> %s (fail=%d success=%d)",
            provider.id, provider.name, provider.status, new_status,
            provider.consecutive_failures, provider.consecutive_successes,
        )
        await update_provider_status(db_session, provider.id, new_status)

    provider.status = new_status
    await db_session.commit()

    return new_status
