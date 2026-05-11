from pydantic import BaseModel


class EmbedRequest(BaseModel):
    model: str
    input: str


class EmbedData(BaseModel):
    object: str = "embedding"
    index: int = 0
    embedding: list[float]


class EmbedResponse(BaseModel):
    object: str = "list"
    data: list[EmbedData]
    model: str
    provider: str | None = None
