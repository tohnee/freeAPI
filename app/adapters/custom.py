import time
import httpx
from app.adapters.base import BaseAdapter
from app.schemas.chat import ChatRequest, ChatResponse, Choice, ChatMessage, Usage
from app.schemas.embedding import EmbedRequest, EmbedResponse, EmbedData


class CustomEndpointAdapter(BaseAdapter):
    def __init__(self, request_template: dict | None = None, response_parser: callable | None = None):
        self._request_template = request_template or {}
        self._response_parser = response_parser

    @property
    def supported_models(self) -> list[str]:
        return []

    async def chat_completion(
        self, request: ChatRequest, base_url: str, api_key: str | None
    ) -> ChatResponse:
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        payload = {
            "model": request.model,
            "prompt": "\n".join(f"{m.role}: {m.content}" for m in request.messages),
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            **self._request_template,
        }

        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(base_url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()

        if self._response_parser:
            content = self._response_parser(data)
        else:
            content = data.get("response") or data.get("text") or str(data)

        return ChatResponse(
            id=f"chatcmpl-{int(time.time())}",
            created=int(time.time()),
            model=request.model,
            choices=[Choice(index=0, message=ChatMessage(role="assistant", content=content))],
            usage=Usage(),
        )

    async def embed(
        self, request: EmbedRequest, base_url: str, api_key: str | None
    ) -> EmbedResponse:
        raise NotImplementedError("Custom embed not implemented")
