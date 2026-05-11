from dataclasses import dataclass
from typing import Protocol
from sqlalchemy.ext.asyncio import AsyncSession
from app.services.provider_registry import get_models_for_model_name
from app.models.provider import Provider
from app.models.model_entry import ModelEntry


@dataclass
class RouteResult:
    provider: Provider
    model_entry: ModelEntry
    score: float


class RoutingStrategy(Protocol):
    def score(self, provider: Provider) -> float: ...


class LatencyFirstStrategy:
    def __init__(self, latencies: dict[int, float]):
        self.latencies = latencies

    def score(self, provider: Provider) -> float:
        latency = self.latencies.get(provider.id, 5000)
        return -latency


class ReliabilityFirstStrategy:
    def __init__(self, latencies: dict[int, float] | None = None):
        self.latencies = latencies or {}

    def score(self, provider: Provider) -> float:
        return provider.reliability_score


class SmartStrategy:
    def __init__(self, latencies: dict[int, float]):
        self.latencies = latencies

    def score(self, provider: Provider) -> float:
        latency = self.latencies.get(provider.id, 5000)
        normalized_latency = max(0, 1 - (latency / 10000))
        return (
            0.4 * provider.reliability_score
            + 0.3 * normalized_latency
            + 0.3 * (1.0 if provider.status == "active" else 0.5)
        )


STRATEGIES = {
    "latency_first": LatencyFirstStrategy,
    "reliability_first": ReliabilityFirstStrategy,
    "smart": SmartStrategy,
}


async def select_provider(
    db: AsyncSession,
    model_name: str,
    strategy: str = "smart",
    latencies: dict[int, float] | None = None,
    excluded_providers: set[int] | None = None,
) -> RouteResult | None:
    if latencies is None:
        latencies = {}
    if excluded_providers is None:
        excluded_providers = set()

    results = await get_models_for_model_name(db, model_name)
    if not results:
        return None

    strategy_cls = STRATEGIES.get(strategy, SmartStrategy)
    scorer = strategy_cls(latencies)

    candidates = [
        (provider, model_entry)
        for provider, model_entry in results
        if provider.id not in excluded_providers
    ]
    if not candidates:
        return None

    candidates.sort(key=lambda x: scorer.score(x[0]), reverse=True)
    provider, model_entry = candidates[0]
    return RouteResult(provider=provider, model_entry=model_entry, score=scorer.score(provider))


async def find_alternative_models(
    db: AsyncSession, model_name: str, max_suggestions: int = 3
) -> list[str]:
    from sqlalchemy import select as sel, func
    from app.models.model_entry import ModelEntry as ME
    from app.models.provider import Provider as Prov

    query = (
        sel(ME.model_name, func.count(ME.id).label("count"))
        .join(Prov, ME.provider_id == Prov.id)
        .where(Prov.is_active == True, Prov.status.in_(["active", "degraded"]))
        .group_by(ME.model_name)
        .order_by(func.count(ME.id).desc())
        .limit(max_suggestions + 1)
    )
    result = await db.execute(query)
    models = [row[0] for row in result.all() if row[0] != model_name]
    return models[:max_suggestions]
