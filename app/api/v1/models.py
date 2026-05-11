from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.schemas.provider import ModelInfo, ModelResponse, ProviderCreate, ProviderResponse
from app.services.provider_registry import (
    list_available_models,
    get_models_for_model_name,
    create_provider,
    list_providers,
)
from app.middleware.auth import require_api_key
from app.models.user import User

router = APIRouter(prefix="/v1", tags=["models"])


@router.get("/models", response_model=ModelResponse)
async def list_models(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_api_key),
):
    models_data = await list_available_models(db)
    models_list = [ModelInfo(**m) for m in models_data]
    return ModelResponse(data=models_list)


@router.post("/providers/contribute", status_code=status.HTTP_201_CREATED)
async def contribute_provider(
    data: ProviderCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_api_key),
):
    provider = await create_provider(db, {
        **data.model_dump(),
        "source": "community",
        "contributed_by": user.id,
    })
    return {"id": provider.id, "name": provider.name, "status": "pending_validation"}


@router.get("/providers", response_model=list[ProviderResponse])
async def list_providers_endpoint(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_api_key),
):
    providers = await list_providers(db)
    return [
        ProviderResponse(
            id=p.id, name=p.name, base_url=p.base_url,
            auth_type=p.auth_type, status=p.status,
            reliability_score=p.reliability_score, source=p.source,
            is_active=p.is_active,
            created_at=p.created_at.isoformat() if p.created_at else "",
        )
        for p in providers
    ]


@router.get("/models/{model_name}/providers")
async def get_model_providers(
    model_name: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_api_key),
):
    results = await get_models_for_model_name(db, model_name)
    return {
        "model": model_name,
        "providers": [
            {
                "name": provider.name,
                "status": provider.status,
                "reliability": provider.reliability_score,
            }
            for provider, _ in results
        ],
    }
