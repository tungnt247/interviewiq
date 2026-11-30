"""Story Bank: STAR stories extracted from the user's own answers, reusable across interviews.

Grounding rule: extraction may only restructure what the candidate said — every story
keeps its source question, and fields the candidate never covered stay empty (that's the
"missing" signal the UI shows), instead of being invented.
"""

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFound
from app.db.models import Interview, InterviewTurn, QuestionSet, Story
from app.domains.registry import get_domain
from app.i18n.languages import get_language
from app.llm.base import LLMClient, untrusted

STORY_TYPES = {"behavioral", "experience", "situational", "self_introduction"}
STAR = ("situation", "task", "action", "result")


class ExtractedStory(BaseModel):
    question_id: str
    title: str
    situation: str = ""
    task: str = ""
    action: str = ""
    result: str = ""
    competencies: list[str] = []


class ExtractedStories(BaseModel):
    stories: list[ExtractedStory] = []


class StoryIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    situation: str = ""
    task: str = ""
    action: str = ""
    result: str = ""
    competencies: list[str] = []


class StoryPatch(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    situation: str | None = None
    task: str | None = None
    action: str | None = None
    result: str | None = None
    competencies: list[str] | None = None


class SuggestIn(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


class Match(BaseModel):
    story_id: str
    fit: int = Field(ge=1, le=5)
    reason: str
    angle: str = Field("", description="How to tell it for this question")


class Matches(BaseModel):
    matches: list[Match] = []


def story_out(s: Story) -> dict:
    missing = [k for k in STAR if not (getattr(s, k) or "").strip()]
    return {
        "id": s.id,
        "title": s.title,
        "situation": s.situation,
        "task": s.task,
        "action": s.action,
        "result": s.result,
        "competencies": s.competencies,
        "missing": missing,
        "completeness": round((4 - len(missing)) / 4, 2),
        "source_interview_id": s.source_interview_id,
        "language": s.language,
        "created_at": s.created_at.isoformat(),
    }


class StoryService:
    def __init__(self, session: AsyncSession, llm: LLMClient) -> None:
        self._s = session
        self._llm = llm

    async def extract_from_interview(self, interview_id: str) -> int:
        iv = await self._s.get(Interview, interview_id)
        qs = await self._s.get(QuestionSet, iv.question_set_id)
        qmap = {q.id: q for q in qs.questions if q.type in STORY_TYPES}
        if not qmap:
            return 0
        turns = list(
            (
                await self._s.execute(
                    select(InterviewTurn).where(
                        InterviewTurn.interview_id == interview_id,
                        InterviewTurn.role == "candidate",
                        InterviewTurn.question_id.in_(list(qmap)),
                    )
                )
            ).scalars()
        )
        answers: dict[str, list[str]] = {}
        for t in turns:
            answers.setdefault(t.question_id, []).append(t.content)
        if not answers:
            return 0
        payload = [
            {"question_id": qid, "question": qmap[qid].text, "answer": " ".join(a)}
            for qid, a in answers.items()
        ]
        pack = get_domain(iv.domain)
        res = await self._llm.complete_json(
            task="stories.extract",
            system=(
                f"Extract STAR stories from the candidate's own answers. Restructure only "
                f"what they said; leave a field empty if they never covered it (do NOT "
                f"invent). One story per answer that contains a real past experience; "
                f"skip hypotheticals. Competency keys: {', '.join(pack.competency_keys)}. "
                f"Write in {get_language(iv.language).name}."
            ),
            prompt=untrusted("answers", str(payload)),
            schema=ExtractedStories,
            tier="fast",
            context={"answers": payload},
        )
        added = 0
        for st in res.data.stories:
            if st.question_id not in answers:
                continue  # hallucinated source
            exists = (
                await self._s.execute(
                    select(Story.id).where(
                        Story.user_id == iv.user_id, Story.source_question_id == st.question_id
                    )
                )
            ).first()
            if exists:
                continue
            self._s.add(
                Story(
                    user_id=iv.user_id,
                    title=st.title[:200],
                    situation=st.situation,
                    task=st.task,
                    action=st.action,
                    result=st.result,
                    competencies=[c for c in st.competencies if c in pack.competency_keys],
                    source_interview_id=iv.id,
                    source_question_id=st.question_id,
                    language=iv.language,
                )
            )
            added += 1
        await self._s.flush()
        return added

    async def list_for_user(self, user_id: str) -> list[Story]:
        return list(
            (
                await self._s.execute(
                    select(Story).where(Story.user_id == user_id).order_by(Story.created_at.desc())
                )
            ).scalars()
        )

    async def _own(self, user_id: str, story_id: str) -> Story:
        s = (
            await self._s.execute(
                select(Story).where(Story.id == story_id, Story.user_id == user_id)
            )
        ).scalar_one_or_none()
        if s is None:
            raise NotFound("Story not found")
        return s

    async def create(self, user_id: str, body: StoryIn) -> Story:
        s = Story(user_id=user_id, **body.model_dump())
        self._s.add(s)
        await self._s.commit()
        return s

    async def update(self, user_id: str, story_id: str, body: StoryPatch) -> Story:
        s = await self._own(user_id, story_id)
        for k, v in body.model_dump(exclude_none=True).items():
            setattr(s, k, v)
        await self._s.commit()
        return s

    async def delete(self, user_id: str, story_id: str) -> None:
        await self._s.delete(await self._own(user_id, story_id))
        await self._s.commit()

    async def suggest(self, user_id: str, body: SuggestIn) -> list[dict]:
        stories = await self.list_for_user(user_id)
        if not stories:
            return []
        catalog = [
            {
                "id": s.id,
                "title": s.title,
                "competencies": s.competencies,
                "summary": f"{s.situation} {s.action} {s.result}"[:400],
            }
            for s in stories
        ]
        res = await self._llm.complete_json(
            task="stories.match",
            system="Pick the candidate's best stories for this interview question (max 3). "
            "Only use ids from the list. Explain the angle to tell it.",
            prompt=f"Question: {body.question}\n" + untrusted("stories", str(catalog)),
            schema=Matches,
            tier="fast",
            context={"question": body.question, "catalog": catalog},
        )
        by_id = {s.id: s for s in stories}
        out = []
        for m in sorted(res.data.matches, key=lambda m: -m.fit)[:3]:
            if m.story_id in by_id:
                out.append({**m.model_dump(), "story": story_out(by_id[m.story_id])})
        return out
