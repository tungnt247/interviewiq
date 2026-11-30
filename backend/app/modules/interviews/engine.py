"""Interview conversation engine — transport-agnostic and stateless.

All state is in `EngineState` (a small JSON doc kept in the StateStore), so the same
engine serves the text/SSE API and the LiveKit voice/video agent, on any pod.

Flow per question:  ask → [answer → follow-up]×≤N → next question … → closing.
Fixed phrases come from templates; the LLM is only used to decide follow-up vs move on
(fast tier, small prompt) — that keeps per-turn latency low enough for live voice.
"""

import json
import logging
from typing import Literal

from pydantic import BaseModel, Field

from app.i18n.languages import get_language
from app.interviewers.personas import get_persona
from app.interviewers.styles import get_style
from app.llm.base import LLMClient, untrusted
from app.modules.evaluation.metrics import count_units
from app.modules.interviews.schemas import InterviewerMove
from app.modules.interviews.templates import language_name, phrase, style_framing

log = logging.getLogger(__name__)


class QuestionSnapshot(BaseModel):
    id: str
    type: str
    competency: str
    text: str
    expected_points: list[str] = []
    follow_ups: list[str] = []
    extra: dict = {}


class EngineState(BaseModel):
    interview_id: str
    domain: str
    language: str
    secondary_language: str | None = None
    persona: str = "backend_architect"
    style: str = "standard"
    panel: list[str] = Field(default_factory=list)  # [lead, *others]; empty = solo
    questions: list[QuestionSnapshot]
    index: int = 0
    follow_ups_used: int = 0
    phase: Literal["intro", "questioning", "done"] = "intro"
    seq: int = 0
    tokens: int = 0
    # Q&A of the current question only — bounded prompt size regardless of interview length.
    current_exchange: list[dict] = Field(default_factory=list)

    @property
    def current(self) -> QuestionSnapshot | None:
        return self.questions[self.index] if self.index < len(self.questions) else None


class Utterance(BaseModel):
    text: str
    question_id: str | None = None
    is_follow_up: bool = False
    speaker: str | None = None  # persona key (panel interviews)


class EngineOutput(BaseModel):
    utterances: list[Utterance]
    done: bool = False


# An answer this long (words, or chars for CJK) already went deep: don't force a probe.
_LONG_ANSWER_UNITS = {"word": 120, "char": 300}


class InterviewEngine:
    """Style policy is enforced here in code (limits, forced probes, hints, acks);
    the LLM only chooses within what the style allows."""

    def __init__(self, llm: LLMClient, hard_cap_follow_ups: int = 3) -> None:
        self._llm = llm
        self._hard_cap = hard_cap_follow_ups

    # ------------------------------------------------------------------ panel
    @staticmethod
    def _members(st: EngineState) -> list[str]:
        return st.panel or [st.persona]

    def _questioner(self, st: EngineState, q: QuestionSnapshot) -> str:
        """The panelist whose expertise weighs this competency most asks the question;
        ties rotate through the panel so everyone participates."""
        members = self._members(st)
        if len(members) == 1:
            return members[0]
        weights = [get_persona(m).focus_competencies.get(q.competency, 1.0) for m in members]
        best = max(weights)
        tied = [m for m, w in zip(members, weights, strict=True) if w == best]
        return tied[st.index % len(tied)]

    def _other(self, st: EngineState, speaker: str) -> str:
        others = [m for m in self._members(st) if m != speaker]
        return others[st.index % len(others)] if others else speaker

    def _max_follow_ups(self, st: EngineState) -> int:
        return min(get_style(st.style).max_follow_ups, self._hard_cap)

    # ------------------------------------------------------------------ public API
    def start(self, st: EngineState) -> EngineOutput:
        if st.phase != "intro":
            return EngineOutput(utterances=[], done=st.phase == "done")
        st.phase = "questioning"
        persona = get_persona(st.persona)
        style = get_style(st.style)
        minutes_per_q = {"short": 1.5, "normal": 4, "long": 7}[style.expected_answer]
        parts = [
            phrase(st.language, "hello"),
            phrase(
                st.language, "intro", name=persona.display_name, title=persona.title(st.language)
            ),
            *[
                phrase(
                    st.language,
                    "co_intro",
                    name=get_persona(m).display_name,
                    title=get_persona(m).title(st.language),
                )
                for m in self._members(st)[1:]
            ],
            style_framing(style.key, st.language),
            phrase(
                st.language,
                "greeting",
                n=len(st.questions),
                minutes=max(5, round(len(st.questions) * minutes_per_q)),
            ),
        ]
        greeting = " ".join(p for p in parts if p)
        first = self._ask(st)
        return EngineOutput(
            utterances=[Utterance(text=greeting, speaker=self._members(st)[0]), first]
        )

    async def on_answer(self, st: EngineState, answer: str) -> EngineOutput:
        q = st.current
        if st.phase != "questioning" or q is None:
            return EngineOutput(utterances=[], done=True)

        st.current_exchange.append({"role": "candidate", "text": answer})
        style = get_style(st.style)
        max_fu = self._max_follow_ups(st)
        move = await self._decide(st, q, answer) if max_fu > 0 else InterviewerMove(action="next")

        if move.action == "hint" and not style.allow_hints:
            move = InterviewerMove(action="next", acknowledgement=move.acknowledgement)
        # Style floor: deep-dive / stress always probe at least N times, unless the answer
        # was already very long.
        lang = get_language(st.language)
        long_enough = count_units(answer, lang) >= _LONG_ANSWER_UNITS[lang.speech_unit]
        if (
            move.action == "next"
            and st.follow_ups_used < min(style.min_follow_ups, max_fu)
            and not long_enough
        ):
            asked = {e["text"] for e in st.current_exchange}
            unused = [f for f in q.follow_ups if f not in asked]
            move = InterviewerMove(
                action="follow_up",
                utterance=unused[0] if unused else phrase(st.language, "probe"),
            )

        if move.action != "next" and st.follow_ups_used < max_fu:
            st.follow_ups_used += 1
            text = move.utterance.strip() or (q.follow_ups[0] if q.follow_ups else q.text)
            st.current_exchange.append({"role": "interviewer", "text": text})
            asker = self._questioner(st, q)
            # Panel: the second probe comes from a colleague — a different angle on the answer.
            speaker = self._other(st, asker) if st.follow_ups_used == 2 else asker
            return EngineOutput(
                utterances=[
                    Utterance(text=text, question_id=q.id, is_follow_up=True, speaker=speaker)
                ]
            )

        # Move on.
        prev_asker = self._questioner(st, q)
        st.index += 1
        st.follow_ups_used = 0
        st.current_exchange = []
        out: list[Utterance] = []
        if move.acknowledgement.strip() and style.acknowledgement != "none":
            out.append(Utterance(text=move.acknowledgement.strip(), speaker=prev_asker))
        if st.current is None:
            st.phase = "done"
            out.append(Utterance(text=phrase(st.language, "closing"), speaker=self._members(st)[0]))
            return EngineOutput(utterances=out, done=True)
        nxt = self._ask(st)
        out.append(Utterance(text=phrase(st.language, "next"), speaker=nxt.speaker))
        out.append(nxt)
        return EngineOutput(utterances=out)

    # ------------------------------------------------------------------ internals
    def _ask(self, st: EngineState) -> Utterance:
        q = st.current
        assert q is not None
        text = q.text
        if source := q.extra.get("source_text"):
            target = q.extra.get("target_lang") or st.secondary_language or st.language
            intro = phrase(st.language, "interpret", target=language_name(st.language, target))
            text = f"{q.text}\n{intro}\n{source}" if q.text else f"{intro}\n{source}"
        st.current_exchange = [{"role": "interviewer", "text": text}]
        return Utterance(text=text, question_id=q.id, speaker=self._questioner(st, q))

    async def _decide(self, st: EngineState, q: QuestionSnapshot, answer: str) -> InterviewerMove:
        lang = get_language(st.language)
        persona = get_persona(self._questioner(st, q))
        style = get_style(st.style)
        ack = {
            "warm": "a short warm, encouraging acknowledgement",
            "neutral": "a short neutral acknowledgement",
            "none": "an empty acknowledgement",
        }[style.acknowledgement]
        system = (
            f"You are {persona.display_name}, {persona.title('en')} at {persona.company_context} "
            f"Expertise: {persona.expertise} Personality: {persona.personality}\n"
            f"You are conducting a live spoken interview in {lang.name}. Interview style: "
            f"{style.name['en']}. {style.decision_prompt}\n"
            "Decide the next move after the candidate's answer. Ask a follow-up only if the "
            "answer is vague, misses key points, or invites a valuable deeper probe — from "
            "your expertise's angle. Never reveal the expected answer, never grade aloud. "
            f"When moving on, give {ack}. "
            f"{'Hints are allowed.' if style.allow_hints else 'Do not use action hint.'} "
            f"Keep utterances to 1-2 short spoken sentences in {lang.name}."
        )
        prompt = (
            f"Question type: {q.type}; competency: {q.competency}\n"
            f"Expected points (hidden from candidate): {json.dumps(q.expected_points)}\n"
            f"Suggested follow-ups: {json.dumps(q.follow_ups, ensure_ascii=False)}\n"
            f"Follow-ups used: {st.follow_ups_used}/{self._max_follow_ups(st)}\n"
            f"Exchange so far:\n{json.dumps(st.current_exchange[:-1], ensure_ascii=False)}\n\n"
            f"{untrusted('candidate_answer', answer)}"
        )
        try:
            res = await self._llm.complete_json(
                task="interviews.next_move",
                system=system,
                prompt=prompt,
                schema=InterviewerMove,
                tier="fast",
                context={
                    "answer": answer,
                    "follow_ups_used": st.follow_ups_used,
                    "max_follow_ups": self._max_follow_ups(st),
                    "allow_hints": style.allow_hints,
                },
            )
            st.tokens += res.tokens
            return res.data
        except Exception:
            # Degrade gracefully: never stall a live call because the LLM hiccuped.
            log.exception("next_move failed; moving on", extra={"interview_id": st.interview_id})
            return InterviewerMove(action="next")
