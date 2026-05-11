from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.services.quota import get_user_usage
from app.middleware.auth import require_api_key
from app.models.user import User

router = APIRouter(prefix="/v1", tags=["usage"])


@router.get("/usage")
async def usage(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_api_key),
):
    return await get_user_usage(db, user.id)
