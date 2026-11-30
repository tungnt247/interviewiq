"""Live coding round: the browser runs the tests (sandboxed Web Worker, JS), the server
keeps the submission, asks the LLM for a code review (whiteboards via vision), and feeds a
summary into the interview so the interviewer can ask about the actual code."""

import asyncio
import base64
import io

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflict, NotFound, Unprocessable
from app.db.models import CodeSubmission, QuestionSet
from app.i18n.languages import get_language
from app.infra.queue import TaskQueue
from app.infra.state_store import StateStore
from app.infra.storage import BlobStore
from app.llm.base import LLMClient, untrusted
from app.modules.common import owned_interview
from app.modules.interviews.service import InterviewService

MAX_CODE = 20_000
MAX_WHITEBOARD_BYTES = 2 * 1024 * 1024


class RunResult(BaseModel):
    passed: int = Field(ge=0)
    total: int = Field(ge=0)
    results: list[dict] = Field(default_factory=list, max_length=50)
    error: str | None = None


class CodeSubmitIn(BaseModel):
    question_id: str
    language: str = Field("javascript", max_length=16)
    code: str = Field("", max_length=MAX_CODE)
    run_result: RunResult | None = None
    whiteboard_png_b64: str | None = Field(None, description="Whiteboard snapshot (PNG)")


class CodeReview(BaseModel):
    correctness: int = Field(ge=1, le=5)
    readability: int = Field(ge=1, le=5)
    complexity: str = Field(description="Time/space complexity, e.g. O(n) time, O(1) space")
    bugs: list[str] = []
    edge_cases: list[str] = Field(default_factory=list, description="Missed edge cases")
    summary: str
    follow_up: str = Field("", description="One question the interviewer should ask next")


def _whiteboard_png(b64: str) -> bytes:
    from PIL import Image, UnidentifiedImageError

    try:
        raw = base64.b64decode(b64.split(",")[-1], validate=True)
    except ValueError as exc:
        raise Unprocessable("Invalid whiteboard image") from exc
    if len(raw) > MAX_WHITEBOARD_BYTES:
        raise Unprocessable("Whiteboard image too large")
    try:
        with Image.open(io.BytesIO(raw)) as img:
            if img.format != "PNG" or img.width * img.height > 8_000_000:
                raise Unprocessable("Whiteboard must be a PNG of reasonable size")
            out = io.BytesIO()
            img.convert("RGB").save(out, format="PNG", optimize=True)  # strips metadata
            return out.getvalue()
    except UnidentifiedImageError as exc:
        raise Unprocessable("Invalid whiteboard image") from exc


class CodingService:
    def __init__(
        self,
        session: AsyncSession,
        state: StateStore,
        queue: TaskQueue,
        llm: LLMClient,
        blobs: BlobStore,
    ) -> None:
        self._s = session
        self._state = state
        self._queue = queue
        self._llm = llm
        self._blobs = blobs

    async def submit(self, user_id: str, interview_id: str, body: CodeSubmitIn) -> dict:
        iv = await owned_interview(self._s, interview_id, user_id)
        if iv.status != "live":
            raise Conflict("Interview is not live")
        qs = await self._s.get(QuestionSet, iv.question_set_id)
        q = next((x for x in qs.questions if x.id == body.question_id), None)
        if q is None:
            raise NotFound("Question not found")
        if not body.code.strip() and not body.whiteboard_png_b64:
            raise Unprocessable("Submit code or a whiteboard")

        images: list[bytes] = []
        wb_key = None
        if body.whiteboard_png_b64:
            png = await asyncio.to_thread(_whiteboard_png, body.whiteboard_png_b64)
            images.append(png)
            wb_key = f"users/{user_id}/whiteboards/{iv.id}-{q.id}.png"
            await self._blobs.put(wb_key, png, "image/png")

        run = body.run_result
        res = await self._llm.complete_json(
            task="coding.review",
            system=(
                "You are a senior engineer reviewing a candidate's live-coding answer. "
                "Judge correctness using the test results when given; note complexity, "
                "bugs and missed edge cases; suggest ONE follow-up question. If a "
                "whiteboard image is attached, review the design drawn. Write in "
                f"{get_language(iv.language).name}."
            ),
            prompt=(
                f"Task: {q.text}\nSpec: {q.extra}\n"
                f"Test results: {run.model_dump() if run else 'not run'}\n"
                + untrusted("code", f"```{body.language}\n{body.code}\n```")
            ),
            schema=CodeReview,
            tier="smart",
            images=images or None,
            context={
                "code": body.code,
                "passed": run.passed if run else None,
                "total": run.total if run else None,
            },
        )
        sub = CodeSubmission(
            interview_id=iv.id,
            question_id=q.id,
            language=body.language,
            code=body.code,
            run_result=run.model_dump() if run else None,
            whiteboard_key=wb_key,
            review=res.data.model_dump(),
        )
        self._s.add(sub)
        await self._s.commit()

        # The interviewer "sees" the submission as the candidate's answer turn.
        tests = f"Tests {run.passed}/{run.total} passed." if run else "Tests not run."
        answer = (
            f"[Code submission · {body.language}] {tests}\n```{body.language}\n"
            f"{body.code[:4000]}\n```"
            if body.code.strip()
            else "[Whiteboard submitted]"
        )
        out = await InterviewService(self._s, self._state, self._queue, self._llm).answer(
            iv.id, answer
        )
        return {
            "submission_id": sub.id,
            "review": sub.review,
            "utterances": [u.model_dump() for u in out.utterances],
            "done": out.done,
        }

    async def list_for(self, user_id: str, interview_id: str) -> list[CodeSubmission]:
        await owned_interview(self._s, interview_id, user_id)
        return list(
            (
                await self._s.execute(
                    select(CodeSubmission)
                    .where(CodeSubmission.interview_id == interview_id)
                    .order_by(CodeSubmission.created_at)
                )
            ).scalars()
        )
