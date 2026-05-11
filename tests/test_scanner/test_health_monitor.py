import pytest
from app.services.health_monitor import (
    evaluate_health,
    compute_latency_percentiles,
    update_health_state,
    DEGRADED_AFTER_FAILURES,
    DOWN_AFTER_FAILURES,
    RECOVERY_AFTER_SUCCESSES,
)
from app.services.provider_registry import create_provider


class TestEvaluateHealth:
    def test_active_keeps_active_below_threshold(self):
        status = evaluate_health("active", consecutive_failures=1, consecutive_successes=0)
        assert status == "active"

    def test_active_to_degraded_after_threshold(self):
        status = evaluate_health("active", consecutive_failures=DEGRADED_AFTER_FAILURES, consecutive_successes=0)
        assert status == "degraded"

    def test_degraded_to_down_after_threshold(self):
        status = evaluate_health("degraded", consecutive_failures=DOWN_AFTER_FAILURES, consecutive_successes=0)
        assert status == "down"

    def test_degraded_to_active_after_recovery(self):
        status = evaluate_health("degraded", consecutive_failures=0, consecutive_successes=RECOVERY_AFTER_SUCCESSES)
        assert status == "active"

    def test_degraded_stays_degraded_in_between(self):
        status = evaluate_health("degraded", consecutive_failures=1, consecutive_successes=1)
        assert status == "degraded"

    def test_down_stays_down_below_recovery(self):
        status = evaluate_health("down", consecutive_failures=0, consecutive_successes=RECOVERY_AFTER_SUCCESSES - 1)
        assert status == "down"

    def test_down_to_active_after_recovery(self):
        status = evaluate_health("down", consecutive_failures=0, consecutive_successes=RECOVERY_AFTER_SUCCESSES)
        assert status == "active"

    def test_pending_validation_unchanged(self):
        assert evaluate_health("pending_validation", 0, 0) == "pending_validation"

    def test_failed_unchanged(self):
        assert evaluate_health("failed", 0, 0) == "failed"


class TestComputeLatencyPercentiles:
    def test_empty_list(self):
        p = compute_latency_percentiles([])
        assert p == {"p50": 0.0, "p95": 0.0, "p99": 0.0}

    def test_single_value(self):
        p = compute_latency_percentiles([100.0])
        assert p["p50"] == 100.0

    def test_multiple_values(self):
        p = compute_latency_percentiles([50.0, 100.0, 200.0, 500.0, 1000.0])
        assert p["p50"] > 0
        assert p["p95"] >= p["p50"]
        assert p["p99"] >= p["p95"]

    def test_all_percentiles_returned(self):
        p = compute_latency_percentiles([10, 20, 30, 40, 50])
        assert set(p.keys()) == {"p50", "p95", "p99"}


@pytest.mark.asyncio
class TestUpdateHealthState:
    async def test_healthy_check_resets_consecutive_failures(self, db_session):
        provider = await create_provider(db_session, {
            "name": "Healthy", "base_url": "https://healthy.com",
        })
        provider.consecutive_failures = 5
        provider.consecutive_successes = 0
        await db_session.commit()

        new_status = await update_health_state(
            provider, db_session, is_healthy=True, latencies=[100, 200],
        )
        assert provider.consecutive_failures == 0
        assert provider.consecutive_successes == 1
        assert provider.last_health_check_at is not None
        assert new_status in ("active", "degraded")

    async def test_unhealthy_check_resets_consecutive_successes(self, db_session):
        provider = await create_provider(db_session, {
            "name": "Unhealthy", "base_url": "https://unhealthy.com",
        })
        provider.consecutive_successes = 10
        await db_session.commit()

        new_status = await update_health_state(
            provider, db_session, is_healthy=False, latencies=[],
        )
        assert provider.consecutive_successes == 0
        assert provider.consecutive_failures == 1

    async def test_state_transition_degraded_to_down(self, db_session):
        provider = await create_provider(db_session, {
            "name": "Failing", "base_url": "https://failing.com",
            "status": "degraded",
        })
        provider.consecutive_failures = DOWN_AFTER_FAILURES - 1
        provider.consecutive_successes = 0
        await db_session.commit()

        new_status = await update_health_state(
            provider, db_session, is_healthy=False, latencies=[],
        )
        assert new_status == "down"
