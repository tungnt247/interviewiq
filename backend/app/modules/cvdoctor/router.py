from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import CurrentUser, current_user
from app.db.base import get_db
from app.llm.factory import get_llm
from app.modules.cvdoctor.service import CvDoctorIn, CvDoctorService

router = APIRouter(prefix="/cv-doctor", tags=["cv-doctor"])


def _out(r) -> dict:
    return {
        "id": r.id,
        "cv_id": r.cv_id,
        "jd_id": r.jd_id,
        "interview_ids": r.interview_ids,
        "summary": r.summary,
        "suggestions": r.suggestions,
        "dropped_ungrounded": r.dropped_ungrounded,
        "created_at": r.created_at.isoformat(),
    }


@router.post("", status_code=201)
async def review_cv(
    body: CvDoctorIn, user: CurrentUser = Depends(current_user), db: AsyncSession = Depends(get_db)
):
    """Evidence-grounded CV suggestions (from your CV + what you said in interviews)."""
    return _out(await CvDoctorService(db, get_llm()).review(user.id, body))


@router.get("")
async def list_reviews(
    user: CurrentUser = Depends(current_user), db: AsyncSession = Depends(get_db)
):
    return [_out(r) for r in await CvDoctorService(db, get_llm()).list_for(user.id)]
