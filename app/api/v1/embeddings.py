from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.schemas.embedding import EmbedRequest, EmbedResponse
from app.services.router import select_provider
from app.services.quota import check_and_deduct_quota, record_usage
from app.adapters.openai_compat import OpenAICompatAdapter
from app.middleware.auth import require_api_key
from app.models.user import User

router = APIRouter(prefix="/v1", tags=["embeddings"])
adapter = OpenAICompatAdapter()


@router.post("/embeddings", response_model=EmbedResponse)
async def create_embedding(
    request: EmbedRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_api_key),
):
    quota_ok = await check_and_deduct_quota(db, user.id)
    if not quota_ok:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Daily quota exceeded")

    route = await select_provider(db, request.model)
    if not route:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=f"No available provider for '{request.model}'")

    try:
        response = await adapter.embed(request, route.provider.base_url, route.provider.auth_credential)
        response.provider = route.provider.name
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Provider error: {str(e)}")

    await record_usage(db, user_id=user.id, provider_id=route.provider.id, model_name=request.model,
                       prompt_tokens=0, completion_tokens=0, latency_ms=0, success=True)
    return response
