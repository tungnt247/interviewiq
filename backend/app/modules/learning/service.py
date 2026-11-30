import json
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFound
from app.db.models import (
    Document,
    Evaluation,
    Interview,
    LearningPlan,
    LearningResource,
    QuestionSet,
)
from app.domains.base import DomainPack
from app.domains.registry import get_domain
from app.i18n.languages import get_language
from app.interviewers.personas import get_persona
from app.llm.base import LLMClient
from app.modules.learning.roadmaps import ROADMAPS, study_items
from app.modules.learning.schemas import Gap, GeneratedPlan

log = logging.getLogger(__name__)

# Target competency level (1..5 rubric) expected at each seniority.
LEVEL_TARGET = {
    "intern": 2.5,
    "fresher": 2.5,
    "entry": 2.5,
    "junior": 3.0,
    "middle": 3.5,
    "senior": 4.0,
    "lead": 4.5,
}


def compute_gaps(
    pack: DomainPack, competency_scores: dict, level: str, missing_skills: list[str]
) -> list[Gap]:
    """Rule-based (not LLM) so gaps are explainable and stable across re-runs."""
    target = LEVEL_TARGET.get(level, 3.0)
    primary = pack.competencies[0].key  # technical / language skill — where JD skills land
    gaps: list[Gap] = []
    for c in pack.competencies:
        score = (competency_scores.get(c.key) or {}).get("score")
        current = float(score) if score is not None else 0.0
        jd_skills = missing_skills if c.key == primary else []
        if current >= target and not jd_skills:
            continue
        if score is None and not jd_skills:
            continue  # not assessed and nothing in the JD points at it
        delta = target - current
        priority = (
            "high"
            if delta >= 1.5 or (jd_skills and c.key == primary)
            else "medium"
            if delta >= 0.75
            else "low"
        )
        gaps.append(
            Gap(
                competency=c.key,
                name=c.name,
                current=round(current, 2),
                target=target,
                priority=priority,
                jd_skills=jd_skills,
            )
        )
    order = {"high": 0, "medium": 1, "low": 2}
    # JD-required skills first within a priority band: they decide whether you get the job.
    return sorted(gaps, key=lambda g: (order[g.priority], not g.jd_skills, g.current))


SOURCE_NOTE = {
    "vi": "Tài liệu & theo dõi tiến độ trên roadmap.sh (liên kết, không sao chép nội dung).",
    "en": "Study materials and progress tracking on roadmap.sh (linked, not copied).",
    "ja": "学習教材と進捗管理は roadmap.sh へのリンクです（内容の転載はしていません）。",
    "zh": "学习资料与进度跟踪链接至 roadmap.sh（仅链接，不复制内容）。",
    "ko": "학습 자료와 진도 관리는 roadmap.sh 링크입니다(내용은 복제하지 않음).",
}
_STUDY = {
    "vi": "Học trên roadmap.sh: {title} — {topics}",
    "en": "Study on roadmap.sh: {title} — {topics}",
    "ja": "roadmap.shで学習: {title} — {topics}",
    "zh": "在 roadmap.sh 学习：{title} — {topics}",
    "ko": "roadmap.sh에서 학습: {title} — {topics}",
}
_PRACTICE = {
    "vi": "Làm 1 project và luyện bộ câu hỏi phỏng vấn liên quan trên roadmap.sh",
    "en": "Build one project and practise the related interview questions on roadmap.sh",
    "ja": "roadmap.shでプロジェクトを1つ作り、関連する面接質問を練習する",
    "zh": "在 roadmap.sh 完成一个项目并练习相关面试题",
    "ko": "roadmap.sh에서 프로젝트 1개를 만들고 관련 면접 질문을 연습하기",
}


def _ensure_roadmap_coverage(data: dict, gaps: list[Gap], items: list[dict], language: str) -> None:
    """Guarantee coverage even if the LLM skipped something:
    * every high/medium gap that has a roadmap gets at least one roadmap task;
    * every JD-required skill with its own roadmap (Redis, Kubernetes…) gets one too —
      those decide whether the candidate gets the job.
    Each addition goes to the lightest week, earliest stage first."""
    used = {r["id"] for w in data["weeks"] for t in w["tasks"] for r in t["resources"]}
    used_roadmaps = {i["roadmap"] for i in items if i["id"] in used}

    def add(item: dict) -> None:
        week = min(data["weeks"], key=lambda w: sum(t["est_hours"] for t in w["tasks"]))
        week["tasks"].append(
            {
                "title": _STUDY.get(language, _STUDY["en"]).format(
                    title=item["title"], topics=", ".join(item["topics"]) or item["url"]
                ),
                "competency": item["competency"],
                "est_hours": item["est_hours"],
                "resource_ids": [item["id"]],
                "resources": [item],
                "practice": _PRACTICE.get(language, _PRACTICE["en"])
                if (item["projects_url"] or item["questions_url"])
                else "",
            }
        )
        used.add(item["id"])
        used_roadmaps.add(item["roadmap"])

    for g in gaps:
        if g.priority == "low":
            continue
        mine = [i for i in items if i["competency"] == g.competency]
        if mine and not any(i["id"] in used for i in mine):
            add(mine[0])
    for item in items:  # items are ordered beginner → advanced per roadmap
        if item["skills"] and item["roadmap"] not in used_roadmaps:
            add(item)


def _roadmap_summary(items: list[dict]) -> list[dict]:
    out: dict[str, dict] = {}
    for i in items:
        rm = ROADMAPS[i["roadmap"]]
        entry = out.setdefault(
            rm.slug,
            {
                "slug": rm.slug,
                "title": rm.title,
                "url": rm.url,
                "projects_url": rm.projects_url,
                "questions_url": rm.questions_url,
                "stages": [],
            },
        )
        if i["stage"] and i["stage"] not in entry["stages"]:
            entry["stages"].append(i["stage"])
    return list(out.values())


class LearningService:
    def __init__(self, session: AsyncSession, llm: LLMClient) -> None:
        self._s = session
        self._llm = llm

    async def get_for_user(self, interview_id: str, user_id: str) -> LearningPlan:
        res = await self._s.execute(
            select(LearningPlan).where(
                LearningPlan.interview_id == interview_id, LearningPlan.user_id == user_id
            )
        )
        plan = res.scalar_one_or_none()
        if plan is None:
            raise NotFound("Learning plan not available yet")
        return plan

    async def build(self, interview_id: str) -> None:
        iv = await self._s.get(Interview, interview_id)
        ev = (
            await self._s.execute(select(Evaluation).where(Evaluation.interview_id == interview_id))
        ).scalar_one_or_none()
        if iv is None or ev is None or ev.status != "done":
            return
        plan = (
            await self._s.execute(
                select(LearningPlan).where(LearningPlan.interview_id == interview_id)
            )
        ).scalar_one_or_none()
        if plan is not None and plan.status == "done":
            return
        if plan is None:
            plan = LearningPlan(user_id=iv.user_id, interview_id=interview_id)
            self._s.add(plan)

        try:
            pack = get_domain(iv.domain)
            lang = get_language(iv.language)
            persona = get_persona(iv.persona)
            qs = await self._s.get(QuestionSet, iv.question_set_id)
            level = qs.target_level or "junior"
            missing = (qs.match_analysis or {}).get("missing_skills", [])
            jd = await self._profile(qs.jd_id)
            cv = await self._profile(qs.cv_id)
            gaps = compute_gaps(pack, ev.competency_scores, level, missing)

            # 1) roadmap.sh study items per gap (links + our stage checkpoints).
            roadmap_items: list[dict] = []
            for g in gaps:
                items = study_items(
                    domain=pack.key,
                    competency=g.competency,
                    current=g.current,
                    assessed=g.current > 0,
                    level=level,
                    jd_title=jd.get("title"),
                    missing_skills=g.jd_skills,
                    persona_roadmaps=persona.roadmaps,
                    cv_skills=[sk["name"] for sk in cv.get("skills", [])],
                )
                g.roadmaps = list(dict.fromkeys(i["roadmap"] for i in items))
                roadmap_items += [
                    i for i in items if i["id"] not in {r["id"] for r in roadmap_items}
                ]

            # 2) curated catalog (soft skills, language practice, …).
            langs = {iv.language, "en", "vi"} | (
                {iv.secondary_language} if iv.secondary_language else set()
            )
            catalog_rows = list(
                (
                    await self._s.execute(
                        select(LearningResource)
                        .where(
                            LearningResource.domain == pack.key,
                            LearningResource.competency.in_([g.competency for g in gaps] or [""]),
                            LearningResource.language.in_(langs),
                        )
                        .limit(60)
                    )
                ).scalars()
            )
            curated = [
                {
                    "id": r.id,
                    "source": "curated",
                    "competency": r.competency,
                    "title": r.title,
                    "kind": r.kind,
                    "level": r.level,
                    "est_hours": r.est_hours,
                    "language": r.language,
                    "url": r.url,
                }
                for r in catalog_rows
            ]
            catalog = roadmap_items + curated
            weeks = max(2, min(8, sum(g.priority != "low" for g in gaps) + 1))

            gen = await self._llm.complete_json(
                task="learning.plan",
                system=(
                    f"You are a career coach for {pack.name}, working with "
                    f"{persona.display_name} ({persona.title('en')}) who interviewed the "
                    f"candidate. Build a realistic weekly study plan (~8-10 hours/week) that "
                    f"closes the gaps for a {level} role. Use ONLY ids from the catalog. "
                    "For technical gaps prefer roadmap.sh items (source=roadmap.sh): order "
                    "them beginner → advanced, name the listed topics in the task, and add a "
                    "practice task using projects_url / questions_url when present. For soft "
                    "skills use curated items or a concrete practice exercise. "
                    f"Write in {lang.name}."
                ),
                prompt=(
                    f"Weeks: {weeks}\nGaps (highest priority first): "
                    f"{json.dumps([g.model_dump() for g in gaps], ensure_ascii=False)}\n"
                    f"Interview feedback: {json.dumps(ev.feedback, ensure_ascii=False)}\n"
                    f"Catalog: {json.dumps(catalog, ensure_ascii=False)}"
                ),
                schema=GeneratedPlan,
                tier="smart",
                context={
                    "gaps": [g.model_dump() for g in gaps],
                    "catalog": catalog,
                    "weeks": weeks,
                },
            )

            by_id = {c["id"]: c for c in catalog}
            data = gen.data.model_dump()
            for week in data["weeks"]:
                for task in week["tasks"]:
                    # Drop hallucinated ids; inline the resource for the frontend.
                    task["resources"] = [by_id[i] for i in task["resource_ids"] if i in by_id]
                    task["resource_ids"] = [r["id"] for r in task["resources"]]
            _ensure_roadmap_coverage(data, gaps, roadmap_items, iv.language)
            data["total_hours"] = sum(t["est_hours"] for w in data["weeks"] for t in w["tasks"])
            used = {r["id"] for w in data["weeks"] for t in w["tasks"] for r in t["resources"]}
            data["roadmaps"] = _roadmap_summary([i for i in roadmap_items if i["id"] in used])
            data["source_note"] = SOURCE_NOTE.get(iv.language, SOURCE_NOTE["en"])

            plan.gaps = [g.model_dump() for g in gaps]
            plan.plan = data
            plan.status, plan.error = "done", None
            iv.tokens_used += gen.tokens
        except Exception as exc:
            log.exception("learning plan failed", extra={"interview_id": interview_id})
            plan.status, plan.error = "failed", str(exc)[:500]
        await self._s.commit()

    async def _profile(self, doc_id: str | None) -> dict:
        if not doc_id:
            return {}
        doc = await self._s.get(Document, doc_id)
        return (doc.profile or {}) if doc else {}
