from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.router import select_provider, find_alternative_models
from app.services.quota import check_and_deduct_quota, record_usage
from app.adapters.openai_compat import OpenAICompatAdapter
from app.middleware.auth import require_api_key
from app.models.user import User

router = APIRouter(prefix="/v1", tags=["chat"])
adapter = OpenAICompatAdapter()


@router.post("/chat/completions", response_model=ChatResponse)
async def chat_completion(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_api_key),
):
    quota_ok = await check_and_deduct_quota(db, user.id)
    if not quota_ok:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Daily quota exceeded",
        )

    route = await select_provider(db, request.model)
    if not route:
        alternatives = await find_alternative_models(db, request.model)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "error": f"No available provider for model '{request.model}'",
                "suggested_alternatives": alternatives,
            },
        )

    provider = route.provider
    try:
        response = await adapter.chat_completion(
            request, provider.base_url, provider.auth_credential
        )
        response.provider = provider.name
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Provider error: {str(e)}",
        )

    await record_usage(
        db, user_id=user.id, provider_id=provider.id,
        model_name=request.model,
        prompt_tokens=response.usage.prompt_tokens,
        completion_tokens=response.usage.completion_tokens,
        latency_ms=0, success=True,
    )

    return response
