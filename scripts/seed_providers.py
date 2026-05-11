"""Seed free provider(s) into the database.

Auto-discovers local Ollama and seeds ALL cloud free-tier providers
when their API keys are set in .env.

Supported cloud free tiers (all OpenAI-compatible):
  - NVIDIA NIM       (136+ models, 40 rpm)
  - Groq             (fast LPU, 30 rpm)
  - OpenRouter       (11+ free models)
  - GitHub Models    (uses your existing GitHub PAT)
  - Cerebras         (30 rpm, fast)
  - SambaNova        (DeepSeek R1 free)
  - DeepSeek         (5M free tokens)
  - Together AI      ($5 free credits, 100+ models)
  - Cloudflare AI    (10k req/day edge)
  - Fireworks AI     (free tier)
  - Mistral AI       (free tier)
  - Cohere           (free trial)

Usage:
    source .venv/bin/activate
    python scripts/seed_providers.py
"""

import asyncio
import logging
import httpx
from app.config import get_settings
from app.database import async_session_factory
from app.models.provider import Provider
from app.models.model_entry import ModelEntry
from sqlalchemy import select

logger = logging.getLogger(__name__)

OLLAMA_URL = "http://localhost:11434"
OLLAMA_V1_URL = "http://localhost:11434/v1"

OLLAMA_RECOMMENDED = [
    "qwen2.5:0.5b", "qwen2.5:1.5b", "qwen2.5:7b",
    "llama3.2:1b", "llama3.2:3b", "llama3.1:8b",
    "mistral:7b", "gemma2:2b",
]

# ── Cloud free-tier providers (all OpenAI-compatible) ──────────────────────
FREE_PROVIDERS = [
    {
        "name": "NVIDIA NIM",
        "base_url": "https://integrate.api.nvidia.com/v1",
        "api_key_env": "nvidia_api_key",
        "reliability_score": 0.95,
        "models": [
            "meta/llama-3.1-405b-instruct",
            "meta/llama-3.3-70b-instruct",
            "qwen/qwen3.5-397b-a17b-instruct",
            "qwen/qwen3-coder-480b-a35b-instruct",
            "mistralai/mistral-large-3-675b-instruct-2512",
            "nvidia/llama-3.3-nemotron-super-49b-v1",
            "z-ai/glm5",
            "moonshotai/kimi-k2.5",
            "minimaxai/minimax-m2.5",
        ],
    },
    {
        "name": "Groq",
        "base_url": "https://api.groq.com/openai/v1",
        "api_key_env": "groq_api_key",
        "reliability_score": 0.90,
        "models": [
            "llama-3.3-70b-versatile",
            "llama-4-scout-17b-16e-instruct",
            "llama-4-maverick-17b-128e-instruct",
            "deepseek-r1-distill-llama-70b",
            "qwen-3-235b-a22b",
            "mixtral-8x7b-32768",
        ],
    },
    {
        "name": "OpenRouter",
        "base_url": "https://openrouter.ai/api/v1",
        "api_key_env": "openrouter_api_key",
        "reliability_score": 0.85,
        "models": [
            "qwen/qwen-3-235b-a22b:free",
            "meta-llama/llama-4-maverick:free",
            "deepseek/deepseek-r1:free",
            "mistralai/mistral-small-3.1-24b-instruct:free",
            "google/gemma-4-9b-it:free",
        ],
    },
    {
        "name": "GitHub Models",
        "base_url": "https://models.inference.ai.azure.com",
        "api_key_env": "github_token",
        "reliability_score": 0.85,
        "models": [
            "gpt-4o",
            "gpt-4o-mini",
            "Llama-3.3-70B-Instruct",
            "Llama-3.1-8B-Instruct",
            "Mistral-large-2407",
            "Mistral-small-2501",
            "Phi-3.5-MoE-instruct",
            "Phi-3.5-mini-instruct",
            "Cohere-command-r-plus-08-2024",
            "AI21-Jamba-1.5-Mini",
        ],
    },
    {
        "name": "Cerebras",
        "base_url": "https://api.cerebras.ai/v1",
        "api_key_env": "cerebras_api_key",
        "reliability_score": 0.85,
        "models": [
            "llama-3.3-70b",
            "llama-3.1-8b",
            "llama-3.1-70b",
        ],
    },
    {
        "name": "SambaNova",
        "base_url": "https://api.sambanova.ai/v1",
        "api_key_env": "sambanova_api_key",
        "reliability_score": 0.80,
        "models": [
            "Meta-Llama-3.3-70B-Instruct",
            "DeepSeek-R1",
            "Qwen2.5-72B-Instruct",
        ],
    },
    {
        "name": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "api_key_env": "deepseek_api_key",
        "reliability_score": 0.90,
        "models": [
            "deepseek-chat",
            "deepseek-reasoner",
        ],
    },
    {
        "name": "Together AI",
        "base_url": "https://api.together.xyz/v1",
        "api_key_env": "together_api_key",
        "reliability_score": 0.85,
        "models": [
            "meta-llama/Llama-3.3-70B-Instruct-Turbo",
            "meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo",
            "mistralai/Mistral-7B-Instruct-v0.3",
            "Qwen/Qwen2.5-72B-Instruct-Turbo",
            "deepseek-ai/DeepSeek-R1",
            "google/gemma-2-27b-it",
        ],
    },
    {
        "name": "Fireworks AI",
        "base_url": "https://api.fireworks.ai/inference/v1",
        "api_key_env": "fireworks_api_key",
        "reliability_score": 0.85,
        "models": [
            "accounts/fireworks/models/llama-v3p3-70b-instruct",
            "accounts/fireworks/models/llama-v3p1-8b-instruct",
            "accounts/fireworks/models/qwen3-235b-a22b",
            "accounts/fireworks/models/mixtral-8x22b-instruct",
        ],
    },
    {
        "name": "Mistral AI",
        "base_url": "https://api.mistral.ai/v1",
        "api_key_env": "mistral_api_key",
        "reliability_score": 0.85,
        "models": [
            "open-mistral-nemo",
            "mistral-small-latest",
            "mistral-medium-latest",
            "codestral-latest",
        ],
    },
    {
        "name": "Cohere",
        "base_url": "https://api.cohere.com/v1",
        "api_key_env": "cohere_api_key",
        "reliability_score": 0.80,
        "models": [
            "command-r-plus",
            "command-r",
            "command-light",
        ],
    },
    {
        "name": "Cloudflare Workers AI",
        "base_url": "https://api.cloudflare.com/client/v4/accounts/CF_ACCOUNT_ID/ai/v1",
        "api_key_envs": ["cloudflare_api_token", "cloudflare_account_id"],
        "reliability_score": 0.80,
        "models": [
            "@cf/meta/llama-3.3-70b-instruct-fp8-fast",
            "@cf/meta/llama-3.1-8b-instruct",
            "@cf/mistral/mistral-7b-instruct-v0.1",
            "@hf/thebloke/mistral-7b-instruct-v0.1-awq",
        ],
    },
]


def _get_key(settings, spec):
    """Extract credential from settings, handling multi-key specs."""
    if "api_key_envs" in spec:
        keys = [getattr(settings, k, "") for k in spec["api_key_envs"]]
        if not all(keys):
            return None
        return keys[0]  # first key = primary credential
    return getattr(settings, spec.get("api_key_env", ""), "")


def _build_url(spec, settings):
    """Build base_url, substituting env vars for placeholder tokens."""
    url = spec["base_url"]
    if "api_key_envs" in spec:
        keys = [getattr(settings, k, "") for k in spec["api_key_envs"]]
        # Replace CF_ACCOUNT_ID placeholder with actual value
        url = url.replace("CF_ACCOUNT_ID", keys[1])
    return url


async def seed_providers():
    settings = get_settings()
    async with async_session_factory() as db:
        for spec in FREE_PROVIDERS:
            api_key = _get_key(settings, spec)
            if not api_key:
                logger.info("Skipping %s — no API key configured", spec["name"])
                continue

            base_url = _build_url(spec, settings)

            # Upsert provider
            result = await db.execute(
                select(Provider).where(Provider.name == spec["name"])
            )
            provider = result.scalar_one_or_none()

            if provider:
                provider.base_url = base_url
                provider.auth_credential = api_key
                provider.reliability_score = spec["reliability_score"]
                provider.is_active = True
                provider.status = "active"
            else:
                provider = Provider(
                    name=spec["name"],
                    base_url=base_url,
                    auth_credential=api_key,
                    auth_type="api_key",
                    source="system",
                    status="active",
                    is_active=True,
                    reliability_score=spec["reliability_score"],
                )
                db.add(provider)

            await db.flush()

            # Sync model entries: remove old, add current
            existing = (
                await db.execute(
                    select(ModelEntry).where(ModelEntry.provider_id == provider.id)
                )
            ).scalars().all()

            existing_names = {e.model_name for e in existing}
            target_names = set(spec["models"])

            for e in existing:
                if e.model_name not in target_names:
                    await db.delete(e)

            for model_name in spec["models"]:
                if model_name not in existing_names:
                    db.add(
                        ModelEntry(
                            provider_id=provider.id,
                            model_name=model_name,
                            model_type="chat",
                            source="system",
                            is_active=True,
                        )
                    )

            await db.commit()
            logger.info("Seeded %s (%d models)", spec["name"], len(spec["models"]))


async def seed_ollama(db):
    """Auto-discover local Ollama instance — zero registration."""
    import httpx as _httpx

    pulled = []
    try:
        async with _httpx.AsyncClient(timeout=3) as client:
            resp = await client.get(f"{OLLAMA_URL}/api/tags")
            resp.raise_for_status()
            data = resp.json()
            pulled = [m["name"] for m in data.get("models", [])]
    except Exception:
        logger.info("Ollama not running at %s — skipping", OLLAMA_URL)
        return

    # Build full model list: already-pulled + recommended (even if not yet pulled)
    all_models = list(dict.fromkeys(pulled + OLLAMA_RECOMMENDED))

    result = await db.execute(
        select(Provider).where(Provider.name == "Ollama")
    )
    provider = result.scalar_one_or_none()

    if provider:
        provider.base_url = OLLAMA_V1_URL
        provider.auth_credential = None
        provider.auth_type = "none"
        provider.reliability_score = 0.80
        provider.is_active = True
        provider.status = "active"
    else:
        provider = Provider(
            name="Ollama",
            base_url=OLLAMA_V1_URL,
            auth_type="none",
            auth_credential=None,
            source="system",
            status="active",
            is_active=True,
            reliability_score=0.80,
        )
        db.add(provider)

    await db.flush()

    # Sync model entries
    existing = (
        await db.execute(
            select(ModelEntry).where(ModelEntry.provider_id == provider.id)
        )
    ).scalars().all()

    existing_names = {e.model_name for e in existing}
    target_names = set(all_models)

    for e in existing:
        if e.model_name not in target_names:
            await db.delete(e)

    for model_name in all_models:
        if model_name not in existing_names:
            db.add(
                ModelEntry(
                    provider_id=provider.id,
                    model_name=model_name,
                    model_type="chat",
                    source="system",
                    is_active=True,
                )
            )

    await db.commit()
    logger.info(
        "Seeded Ollama (%d models, %d pulled locally)",
        len(all_models),
        len(pulled),
    )


async def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s %(message)s",
    )
    async with async_session_factory() as db:
        await seed_ollama(db)
    await seed_providers()


if __name__ == "__main__":
    asyncio.run(main())
