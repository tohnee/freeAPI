import time
import httpx
from app.adapters.base import BaseAdapter
from app.schemas.chat import ChatRequest, ChatResponse, Choice, ChatMessage, Usage
from app.schemas.embedding import EmbedRequest, EmbedResponse, EmbedData


class OpenAICompatAdapter(BaseAdapter):
    @property
    def supported_models(self) -> list[str]:
        return []

    async def chat_completion(
        self, request: ChatRequest, base_url: str, api_key: str | None
    ) -> ChatResponse:
        url = f"{base_url.rstrip('/')}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        payload = {
            "model": request.model,
            "messages": [{"role": m.role, "content": m.content} for m in request.messages],
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()

        choices = [
            Choice(
                index=i,
                message=ChatMessage(role=c["message"]["role"], content=c["message"]["content"]),
                finish_reason=c.get("finish_reason", "stop"),
            )
            for i, c in enumerate(data.get("choices", []))
        ]
        usage_data = data.get("usage", {})
        usage = Usage(
            prompt_tokens=usage_data.get("prompt_tokens", 0),
            completion_tokens=usage_data.get("completion_tokens", 0),
            total_tokens=usage_data.get("total_tokens", 0),
        )

        return ChatResponse(
            id=data.get("id", f"chatcmpl-{int(time.time())}"),
            created=int(time.time()),
            model=request.model,
            choices=choices,
            usage=usage,
        )

    async def embed(
        self, request: EmbedRequest, base_url: str, api_key: str | None
    ) -> EmbedResponse:
        url = f"{base_url.rstrip('/')}/embeddings"
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        payload = {"model": request.model, "input": request.input}

        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()

        embedding_data = [
            EmbedData(embedding=d["embedding"], index=d.get("index", i))
            for i, d in enumerate(data.get("data", []))
        ]
        return EmbedResponse(data=embedding_data, model=request.model)
