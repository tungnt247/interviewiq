from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import CurrentUser, current_user
from app.db.base import get_db
from app.modules.delivery.service import DeliveryIn, DeliveryService

router = APIRouter(tags=["delivery"])


@router.post("/interviews/{interview_id}/delivery")
async def record_delivery(
    interview_id: str,
    body: DeliveryIn,
    user: CurrentUser = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    """Aggregated, on-device delivery metrics (opt-in). Returns metrics + tip codes."""
    return await DeliveryService(db).record(user.id, interview_id, body)
