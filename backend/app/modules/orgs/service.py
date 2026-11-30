"""B2B: organisations (schools, Comtor training centres, company teams) and human mentors.

Privacy model:
* Admins/mentors see AGGREGATES for members (sessions, average score, weakest skill) — never
  transcripts by default.
* A mentor sees an interview's transcript only after the learner explicitly requests a
  review in that organisation (MentorReview). The AI pre-selects the moments most worth a
  human's time so a mentor can review in minutes."""

import secrets
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflict, DomainError, NotFound, Unprocessable
from app.db.base import utcnow
from app.db.models import (
    Interview,
    InterviewTurn,
    MentorReview,
    Organization,
    OrgMember,
    SkillState,
)
from app.modules.common import evaluation_for, owned_interview

Role = Literal["admin", "mentor", "learner"]
HIGHLIGHTS = 3


class Forbidden(DomainError):
    status_code = 403
    code = "forbidden"


class OrgIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    kind: Literal["school", "center", "company"] = "center"
    display_name: str | None = Field(None, max_length=120)


class JoinIn(BaseModel):
    code: str = Field(min_length=4, max_length=16)
    display_name: str | None = Field(None, max_length=120)


class RoleIn(BaseModel):
    role: Role


class ReviewRequestIn(BaseModel):
    org_id: str
    note: str | None = Field(None, max_length=1000)


class CommentIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    turn_seq: int | None = None
    highlight_index: int | None = None


class CompleteIn(BaseModel):
    summary: str | None = Field(None, max_length=4000)


class OrgService:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    # ------------------------------------------------------------------ membership
    async def _membership(self, org_id: str, user_id: str) -> OrgMember | None:
        return (
            await self._s.execute(
                select(OrgMember).where(OrgMember.org_id == org_id, OrgMember.user_id == user_id)
            )
        ).scalar_one_or_none()

    async def require(self, org_id: str, user_id: str, *roles: str) -> OrgMember:
        m = await self._membership(org_id, user_id)
        if m is None:
            raise NotFound("Organisation not found")  # don't reveal existence
        if roles and m.role not in roles:
            raise Forbidden(f"Requires role: {', '.join(roles)}")
        return m

    async def create(self, user_id: str, body: OrgIn) -> Organization:
        org = Organization(
            name=body.name,
            kind=body.kind,
            created_by=user_id,
            join_code=secrets.token_hex(4).upper(),
        )
        self._s.add(org)
        await self._s.flush()
        self._s.add(
            OrgMember(org_id=org.id, user_id=user_id, role="admin", display_name=body.display_name)
        )
        await self._s.commit()
        return org

    async def join(self, user_id: str, body: JoinIn) -> OrgMember:
        org = (
            await self._s.execute(
                select(Organization).where(Organization.join_code == body.code.strip().upper())
            )
        ).scalar_one_or_none()
        if org is None:
            raise NotFound("Invalid join code")
        if await self._membership(org.id, user_id):
            raise Conflict("Already a member")
        m = OrgMember(
            org_id=org.id, user_id=user_id, role="learner", display_name=body.display_name
        )
        self._s.add(m)
        await self._s.commit()
        return m

    async def mine(self, user_id: str) -> list[dict]:
        rows = (
            await self._s.execute(
                select(Organization, OrgMember)
                .join(OrgMember, OrgMember.org_id == Organization.id)
                .where(OrgMember.user_id == user_id)
            )
        ).all()
        return [
            {
                "id": o.id,
                "name": o.name,
                "kind": o.kind,
                "role": m.role,
                "join_code": o.join_code if m.role == "admin" else None,
            }
            for o, m in rows
        ]

    async def set_role(self, org_id: str, actor: str, member_user: str, role: str) -> OrgMember:
        await self.require(org_id, actor, "admin")
        m = await self._membership(org_id, member_user)
        if m is None:
            raise NotFound("Member not found")
        if m.role == "admin" and role != "admin":
            admins = await self._s.scalar(
                select(func.count())
                .select_from(OrgMember)
                .where(OrgMember.org_id == org_id, OrgMember.role == "admin")
            )
            if admins <= 1:
                raise Conflict("An organisation needs at least one admin")
        m.role = role
        await self._s.commit()
        return m

    # ------------------------------------------------------------------ dashboard
    async def dashboard(self, org_id: str, user_id: str) -> dict:
        await self.require(org_id, user_id, "admin", "mentor")
        members = list(
            (await self._s.execute(select(OrgMember).where(OrgMember.org_id == org_id))).scalars()
        )
        uids = [m.user_id for m in members]
        stats = {
            uid: (n, avg, last)
            for uid, n, avg, last in (
                await self._s.execute(
                    select(
                        Interview.user_id,
                        func.count(Interview.id),
                        func.avg(Interview.overall_score),
                        func.max(Interview.created_at),
                    )
                    .where(Interview.user_id.in_(uids))
                    .group_by(Interview.user_id)
                )
            ).all()
        }
        weakest: dict[str, tuple[str, float]] = {}
        for st in (
            await self._s.execute(select(SkillState).where(SkillState.user_id.in_(uids)))
        ).scalars():
            if st.user_id not in weakest or st.mastery < weakest[st.user_id][1]:
                weakest[st.user_id] = (st.competency, st.mastery)
        out = []
        for m in members:
            n, avg, last = stats.get(m.user_id, (0, None, None))
            w = weakest.get(m.user_id)
            out.append(
                {
                    "user_id": m.user_id,
                    "display_name": m.display_name or m.user_id,
                    "role": m.role,
                    "sessions": n,
                    "avg_score": round(avg) if avg is not None else None,
                    "last_activity": last.isoformat() if last else None,
                    "weakest": {"competency": w[0], "mastery": round(w[1], 2)} if w else None,
                }
            )
        open_reviews = await self._s.scalar(
            select(func.count())
            .select_from(MentorReview)
            .where(MentorReview.org_id == org_id, MentorReview.status != "done")
        )
        learners = [x for x in out if x["role"] == "learner"]
        scored = [x["avg_score"] for x in learners if x["avg_score"] is not None]
        return {
            "members": out,
            "open_reviews": open_reviews,
            "summary": {
                "learners": len(learners),
                "active": sum(1 for x in learners if x["sessions"]),
                "avg_score": round(sum(scored) / len(scored)) if scored else None,
            },
        }

    # ------------------------------------------------------------------ mentor reviews
    async def request_review(
        self, user_id: str, interview_id: str, body: ReviewRequestIn
    ) -> MentorReview:
        iv = await owned_interview(self._s, interview_id, user_id)
        await self.require(body.org_id, user_id)
        ev = await evaluation_for(self._s, iv.id)
        existing = (
            await self._s.execute(
                select(MentorReview).where(
                    MentorReview.interview_id == iv.id,
                    MentorReview.org_id == body.org_id,
                    MentorReview.status != "done",
                )
            )
        ).scalar_one_or_none()
        if existing:
            raise Conflict("A review is already open for this interview")
        turns = list(
            (
                await self._s.execute(
                    select(InterviewTurn)
                    .where(InterviewTurn.interview_id == iv.id)
                    .order_by(InterviewTurn.seq)
                )
            ).scalars()
        )
        # AI triage: the lowest-scored answers are where a human adds the most value.
        worst = sorted(ev.question_scores, key=lambda q: (q["score"], -q["difficulty"]))
        highlights = []
        for q in worst[:HIGHLIGHTS]:
            seqs = [t.seq for t in turns if t.question_id == q["question_id"]]
            highlights.append(
                {
                    "question_id": q["question_id"],
                    "question": q["question"],
                    "competency": q["competency"],
                    "ai_score": q["score"],
                    "ai_evidence": q.get("evidence", ""),
                    "ai_improvements": q.get("improvements", []),
                    "turn_seqs": seqs,
                    "why": "lowest_score" if q["score"] <= 2 else "below_target",
                }
            )
        r = MentorReview(
            org_id=body.org_id,
            interview_id=iv.id,
            learner_id=user_id,
            highlights=highlights,
            comments=[],
            note=body.note,
        )
        self._s.add(r)
        await self._s.commit()
        return r

    async def _review(self, review_id: str) -> MentorReview:
        r = await self._s.get(MentorReview, review_id)
        if r is None:
            raise NotFound("Review not found")
        return r

    async def review_view(self, review_id: str, user_id: str) -> dict:
        r = await self._review(review_id)
        if r.learner_id != user_id:
            await self.require(r.org_id, user_id, "admin", "mentor")
        turns = [
            {"seq": t.seq, "role": t.role, "content": t.content, "question_id": t.question_id}
            for t in (
                await self._s.execute(
                    select(InterviewTurn)
                    .where(InterviewTurn.interview_id == r.interview_id)
                    .order_by(InterviewTurn.seq)
                )
            ).scalars()
        ]
        return {**self.review_out(r), "turns": turns}

    @staticmethod
    def review_out(r: MentorReview) -> dict:
        return {
            "id": r.id,
            "org_id": r.org_id,
            "interview_id": r.interview_id,
            "learner_id": r.learner_id,
            "mentor_id": r.mentor_id,
            "status": r.status,
            "highlights": r.highlights,
            "comments": r.comments,
            "note": r.note,
            "created_at": r.created_at.isoformat(),
        }

    async def queue(self, org_id: str, user_id: str, status: str | None) -> list[MentorReview]:
        await self.require(org_id, user_id, "admin", "mentor")
        q = select(MentorReview).where(MentorReview.org_id == org_id)
        if status:
            q = q.where(MentorReview.status == status)
        return list((await self._s.execute(q.order_by(MentorReview.created_at))).scalars())

    async def claim(self, review_id: str, user_id: str) -> MentorReview:
        r = await self._review(review_id)
        await self.require(r.org_id, user_id, "admin", "mentor")
        if r.status == "done":
            raise Conflict("Review already completed")
        if r.mentor_id and r.mentor_id != user_id:
            raise Conflict("Already claimed by another mentor")
        r.mentor_id, r.status = user_id, "in_review"
        await self._s.commit()
        return r

    async def comment(self, review_id: str, user_id: str, body: CommentIn) -> MentorReview:
        r = await self._review(review_id)
        await self.require(r.org_id, user_id, "admin", "mentor")
        if r.status == "done":
            raise Conflict("Review already completed")
        if body.highlight_index is not None and not 0 <= body.highlight_index < len(r.highlights):
            raise Unprocessable("No such highlight")
        r.comments = [
            *r.comments,
            {**body.model_dump(), "author": user_id, "at": utcnow().isoformat()},
        ]
        if r.status == "open":
            r.status, r.mentor_id = "in_review", r.mentor_id or user_id
        await self._s.commit()
        return r

    async def complete(self, review_id: str, user_id: str, body: CompleteIn) -> MentorReview:
        r = await self._review(review_id)
        await self.require(r.org_id, user_id, "admin", "mentor")
        if body.summary:
            r.comments = [
                *r.comments,
                {
                    "text": body.summary,
                    "summary": True,
                    "author": user_id,
                    "at": utcnow().isoformat(),
                },
            ]
        r.status = "done"
        await self._s.commit()
        return r

    async def for_interview(self, interview_id: str, user_id: str) -> list[MentorReview]:
        await owned_interview(self._s, interview_id, user_id)
        return list(
            (
                await self._s.execute(
                    select(MentorReview).where(MentorReview.interview_id == interview_id)
                )
            ).scalars()
        )
