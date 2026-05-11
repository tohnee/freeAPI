from abc import ABC, abstractmethod
from app.schemas.chat import ChatRequest, ChatResponse
from app.schemas.embedding import EmbedRequest, EmbedResponse


class BaseAdapter(ABC):
    @abstractmethod
    async def chat_completion(self, request: ChatRequest, base_url: str, api_key: str | None) -> ChatResponse:
        ...

    @abstractmethod
    async def embed(self, request: EmbedRequest, base_url: str, api_key: str | None) -> EmbedResponse:
        ...

    @property
    @abstractmethod
    def supported_models(self) -> list[str]:
        return []
