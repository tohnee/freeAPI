from pydantic import BaseModel


class ProviderResponse(BaseModel):
    id: int
    name: str
    base_url: str
    auth_type: str
    status: str
    reliability_score: float
    source: str
    is_active: bool
    created_at: str


class ProviderCreate(BaseModel):
    name: str
    base_url: str
    auth_type: str = "api_key"
    auth_credential: str | None = None
    source: str = "manual"


class ModelInfo(BaseModel):
    id: str
    type: str
    providers: list[dict]


class ModelResponse(BaseModel):
    object: str = "list"
    data: list[ModelInfo]
