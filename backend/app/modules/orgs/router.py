from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import CurrentUser, current_user
from app.db.base import get_db
from app.modules.orgs.service import (
    CommentIn,
    CompleteIn,
    JoinIn,
    OrgIn,
    OrgService,
    ReviewRequestIn,
    RoleIn,
)

router = APIRouter(tags=["organisations"])


def _svc(db: AsyncSession = Depends(get_db)) -> OrgService:
    return OrgService(db)


@router.post("/orgs", status_code=201)
async def create_org(
    body: OrgIn, user: CurrentUser = Depends(current_user), svc: OrgService = Depends(_svc)
):
    org = await svc.create(user.id, body)
    return {
        "id": org.id,
        "name": org.name,
        "kind": org.kind,
        "join_code": org.join_code,
        "role": "admin",
    }


@router.post("/orgs/join")
async def join_org(
    body: JoinIn, user: CurrentUser = Depends(current_user), svc: OrgService = Depends(_svc)
):
    m = await svc.join(user.id, body)
    return {"org_id": m.org_id, "role": m.role}


@router.get("/orgs/mine")
async def my_orgs(user: CurrentUser = Depends(current_user), svc: OrgService = Depends(_svc)):
    return await svc.mine(user.id)


@router.patch("/orgs/{org_id}/members/{member_id}")
async def set_role(
    org_id: str,
    member_id: str,
    body: RoleIn,
    user: CurrentUser = Depends(current_user),
    svc: OrgService = Depends(_svc),
):
    m = await svc.set_role(org_id, user.id, member_id, body.role)
    return {"user_id": m.user_id, "role": m.role}


@router.get("/orgs/{org_id}/dashboard")
async def dashboard(
    org_id: str, user: CurrentUser = Depends(current_user), svc: OrgService = Depends(_svc)
):
    """Admins/mentors: aggregate progress per member (no transcripts)."""
    return await svc.dashboard(org_id, user.id)


@router.get("/orgs/{org_id}/mentor-reviews")
async def review_queue(
    org_id: str,
    status: str | None = None,
    user: CurrentUser = Depends(current_user),
    svc: OrgService = Depends(_svc),
):
    return [svc.review_out(r) for r in await svc.queue(org_id, user.id, status)]


@router.post("/interviews/{interview_id}/mentor-reviews", status_code=201)
async def request_review(
    interview_id: str,
    body: ReviewRequestIn,
    user: CurrentUser = Depends(current_user),
    svc: OrgService = Depends(_svc),
):
    """Learner asks a human mentor to review; AI pre-selects the moments worth watching."""
    return svc.review_out(await svc.request_review(user.id, interview_id, body))


@router.get("/interviews/{interview_id}/mentor-reviews")
async def reviews_for_interview(
    interview_id: str, user: CurrentUser = Depends(current_user), svc: OrgService = Depends(_svc)
):
    return [svc.review_out(r) for r in await svc.for_interview(interview_id, user.id)]


@router.get("/mentor-reviews/{review_id}")
async def get_review(
    review_id: str, user: CurrentUser = Depends(current_user), svc: OrgService = Depends(_svc)
):
    return await svc.review_view(review_id, user.id)


@router.post("/mentor-reviews/{review_id}/claim")
async def claim(
    review_id: str, user: CurrentUser = Depends(current_user), svc: OrgService = Depends(_svc)
):
    return svc.review_out(await svc.claim(review_id, user.id))


@router.post("/mentor-reviews/{review_id}/comments")
async def comment(
    review_id: str,
    body: CommentIn,
    user: CurrentUser = Depends(current_user),
    svc: OrgService = Depends(_svc),
):
    return svc.review_out(await svc.comment(review_id, user.id, body))


@router.post("/mentor-reviews/{review_id}/complete")
async def complete(
    review_id: str,
    body: CompleteIn,
    user: CurrentUser = Depends(current_user),
    svc: OrgService = Depends(_svc),
):
    return svc.review_out(await svc.complete(review_id, user.id, body))
