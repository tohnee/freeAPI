import time
import statistics
import httpx


async def validate_provider_endpoint(base_url: str, api_key: str | None = None) -> dict:
    url = f"{base_url.rstrip('/')}/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    payload = {
        "model": "test",
        "messages": [{"role": "user", "content": "Say 'ok'"}],
        "max_tokens": 10,
    }

    latencies = []
    for _ in range(3):
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                start = time.monotonic()
                resp = await client.post(url, json=payload, headers=headers)
                elapsed = (time.monotonic() - start) * 1000
                latencies.append(elapsed)
                if resp.status_code != 200:
                    return {"valid": False, "error": f"HTTP {resp.status_code}", "latency_ms": None}
        except Exception as e:
            return {"valid": False, "error": str(e), "latency_ms": None}

    return {
        "valid": True, "latency_ms": statistics.mean(latencies),
        "individual_latencies": latencies, "status_code": 200,
    }
