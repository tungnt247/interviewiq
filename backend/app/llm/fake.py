# ruff: noqa: E501  (multilingual sample strings)
"""Deterministic LLM double for local dev and tests (LLM_PROVIDER=fake).

It produces schema-valid, context-aware output so the whole pipeline
(CV → questions → interview → evaluation → plan) runs offline with no API key.
"""

import re
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel

from app.llm.base import ChatMessage, LLMResult, T, TextResult, Tier

KNOWN_SKILLS = [
    "java",
    "spring boot",
    "python",
    "fastapi",
    "django",
    "go",
    "node.js",
    "typescript",
    "javascript",
    "vue",
    "react",
    "angular",
    "sql",
    "postgresql",
    "mysql",
    "mongodb",
    "redis",
    "kafka",
    "rabbitmq",
    "docker",
    "kubernetes",
    "aws",
    "gcp",
    "azure",
    "microservices",
    "ci/cd",
    "git",
    "rest",
    "graphql",
    "testing",
    "junit",
    "linux",
    "jlpt",
    "n1",
    "n2",
    "n3",
    "topik",
    "hsk",
    "ielts",
    "toeic",
    "brse",
    "comtor",
]


def _skills_in(text: str) -> list[str]:
    low = text.lower()
    return [s for s in KNOWN_SKILLS if re.search(rf"(?<![a-z]){re.escape(s)}(?![a-z])", low)]


def _years(text: str) -> float:
    m = re.search(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|năm|年)", text.lower())
    return float(m.group(1)) if m else 1.0


def _level_for(years: float) -> str:
    return (
        "fresher" if years < 1 else "junior" if years < 3 else "middle" if years < 5 else "senior"
    )


def _extract_cv(ctx: dict) -> dict:
    text = ctx.get("text", "")
    years = _years(text)
    return {
        "headline": text.strip().splitlines()[0][:120] if text.strip() else "",
        "years_experience": years,
        "seniority": _level_for(years),
        "skills": [{"name": s, "level": 3} for s in _skills_in(text)],
        "languages": [
            {"code": "ja", "level": lv.upper()} for lv in ("n1", "n2", "n3") if lv in text.lower()
        ][:1],
        "projects": [],
        "summary": "Auto-extracted (fake LLM).",
    }


def _extract_jd(ctx: dict) -> dict:
    text = ctx.get("text", "")
    low = text.lower()
    domain = (
        "comtor"
        if any(k in low for k in ("comtor", "communicator", "phiên dịch", "通訳", "interpreter"))
        else "it"
    )
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return {
        "title": lines[0][:120] if lines else "Untitled role",
        "seniority": _level_for(_years(text)),
        "domain": domain,
        "required_skills": _skills_in(text),
        "nice_to_have": [],
        "responsibilities": lines[1:4],
        "years_required": _years(text),
    }


def _match(ctx: dict) -> dict:
    cv = {s.lower() for s in ctx.get("cv_skills", [])}
    jd = [s.lower() for s in ctx.get("jd_skills", [])]
    matched = [s for s in jd if s in cv]
    missing = [s for s in jd if s not in cv]
    fit = int(100 * len(matched) / len(jd)) if jd else 60
    return {
        "fit_score": fit,
        "inferred_level": ctx.get("level") or "junior",
        "matched_skills": matched,
        "missing_skills": missing,
        "focus_competencies": ctx.get("competencies", [])[:3],
        "summary": f"{len(matched)}/{len(jd) or 0} required skills evidenced in CV.",
    }


def _allocate(mix: dict[str, float], count: int) -> list[str]:
    """Largest-remainder allocation of `count` questions over the type mix."""
    raw = {t: s * count for t, s in mix.items()}
    alloc = {t: int(v) for t, v in raw.items()}
    missing = count - sum(alloc.values())
    for t in sorted(raw, key=lambda t: raw[t] - alloc[t], reverse=True)[:missing]:
        alloc[t] += 1
    return [t for t in mix for _ in range(alloc[t])]


def _generate(ctx: dict) -> dict:
    count = ctx["count"]
    types: list[str] = _allocate(ctx["mix"], count) if ctx.get("mix") else ctx["question_types"]
    comps: list[str] = ctx["competencies"]
    skills: list[str] = (ctx.get("missing_skills") or []) + (ctx.get("matched_skills") or [])
    lang = ctx.get("language", "vi")
    prefix = {"vi": "Câu hỏi", "en": "Question", "ja": "質問", "zh": "问题", "ko": "질문"}.get(
        lang, "Question"
    )
    out = []
    for i in range(count):
        qtype = types[i % len(types)]
        topic = skills[i % len(skills)] if skills else comps[i % len(comps)]
        extra: dict = {}
        if qtype == "coding":
            extra = {
                "language": "javascript",
                "function_name": "sumEven",
                "starter_code": "function sumEven(nums) {\n  // TODO\n}\n",
                "tests": [
                    {"args": [[1, 2, 3, 4]], "expected": 6},
                    {"args": [[]], "expected": 0},
                    {"args": [[2, 2, 5]], "expected": 4},
                ],
            }
            topic = "sumEven(nums) — return the sum of the even numbers"
        if qtype == "interpretation":
            extra = {
                "source_lang": lang,
                "target_lang": ctx.get("secondary_language") or "vi",
                "source_text": "仕様変更により、リリース日を一週間延期します。",
            }
        out.append(
            {
                "type": qtype,
                "competency": comps[i % len(comps)],
                "difficulty": max(1, min(5, 2 + i // 3 + ctx.get("difficulty_shift", 0))),
                "text": f"{prefix} {i + 1}: {topic} — please walk me through your experience.",
                "expected_points": [f"definition of {topic}", "concrete example", "trade-offs"],
                "follow_ups": [f"What would you do differently with {topic}?"],
                "extra": extra,
            }
        )
    return {"questions": out}


_STUCK = ("don't know", "không biết", "わかりません", "不知道", "모르겠")


def _next_move(ctx: dict) -> dict:
    answer: str = ctx.get("answer", "")
    if ctx.get("allow_hints") and any(s in answer.lower() for s in _STUCK):
        return {
            "action": "hint",
            "acknowledgement": "",
            "utterance": "Hint: think about how the data flows between the components.",
        }
    if len(answer.split()) < 12 and ctx.get("follow_ups_used", 0) < ctx.get("max_follow_ups", 2):
        return {
            "action": "follow_up",
            "acknowledgement": "",
            "utterance": "Could you give a concrete example from your work?",
        }
    return {"action": "next", "acknowledgement": "Thank you.", "utterance": ""}


def _score_question(ctx: dict) -> dict:
    answer: str = ctx.get("answer", "")
    words = len(answer.split())
    expected: list[str] = ctx.get("expected_points", [])
    hits = sum(1 for p in expected if any(w in answer.lower() for w in p.lower().split()[:2]))
    score = max(1, min(5, 1 + words // 25 + hits))
    return {
        "score": score,
        "evidence": answer[:160],
        "strengths": ["Relevant answer"] if score >= 3 else [],
        "improvements": [] if score >= 4 else ["Add a concrete example and trade-offs"],
        "better_answer": "Define the concept, give a real example, discuss trade-offs.",
        "language_notes": [],
    }


def _summary(ctx: dict) -> dict:
    overall = ctx.get("overall_score", 0)
    signal = (
        "strong_yes"
        if overall >= 85
        else "yes"
        if overall >= 70
        else "lean_yes"
        if overall >= 60
        else "lean_no"
        if overall >= 45
        else "no"
    )
    weak = ctx.get("weak_competencies", [])
    return {
        "headline": f"Overall {overall}/100.",
        "strengths": ctx.get("strong_competencies", [])[:3] or ["Completed the interview"],
        "improvements": weak[:3] or ["Go deeper with concrete examples"],
        "next_steps": [f"Practise {w}" for w in weak[:3]] or ["Try a harder question set"],
        "hiring_signal": signal,
    }


def _plan(ctx: dict) -> dict:
    gaps: list[dict] = ctx.get("gaps", [])
    catalog: list[dict] = ctx.get("catalog", [])
    weeks = []
    for i, gap in enumerate(
        gaps[: ctx.get("weeks", 4)] or [{"competency": "general", "name": "General"}]
    ):
        res = [r["id"] for r in catalog if r["competency"] == gap["competency"]][:2]
        weeks.append(
            {
                "week": i + 1,
                "focus": gap["name"],
                "goals": [f"Raise {gap['name']} to target level"],
                "tasks": [
                    {
                        "title": f"Study & practise {gap['name']}",
                        "competency": gap["competency"],
                        "est_hours": 6,
                        "resource_ids": res,
                        "practice": "Mock answer, recorded",
                    }
                ],
            }
        )
    return {
        "summary": f"{len(weeks)}-week plan targeting {len(gaps)} gaps.",
        "weeks": weeks,
        "milestone_check": "Re-take a mock interview with the same JD.",
    }


def _quiz(ctx: dict) -> dict:
    topic = (ctx.get("topics") or ["the topic"])[0]
    return {
        "questions": [
            {
                "id": "q1",
                "kind": "mcq",
                "prompt": f"Which statement about {topic} is correct?",
                "options": ["A correct statement", "A common misconception", "Unrelated"],
                "answer_index": 0,
            },
            {
                "id": "q2",
                "kind": "mcq",
                "prompt": f"When would you NOT use {topic}?",
                "options": ["Never", "When the trade-off isn't worth it", "Always"],
                "answer_index": 1,
            },
            {
                "id": "q3",
                "kind": "short",
                "prompt": f"Explain {topic} in one sentence.",
                "rubric": "mentions purpose and one trade-off",
            },
        ]
    }


def _grade_short(ctx: dict) -> dict:
    ok = len(ctx.get("answer", "").split()) >= 5
    return {"correct": ok, "feedback": "Good." if ok else "Too short — add the trade-off."}


def _stories(ctx: dict) -> dict:
    out = []
    for a in ctx.get("answers", []):
        text = a["answer"]
        if len(text.split()) < 12:
            continue
        sentences = [x.strip() for x in text.replace(";", ".").split(".") if x.strip()]
        out.append(
            {
                "question_id": a["question_id"],
                "title": sentences[0][:60],
                "situation": sentences[0],
                "task": "",
                "action": sentences[1] if len(sentences) > 1 else "",
                "result": sentences[2] if len(sentences) > 2 else "",
                "competencies": ["collaboration"],
            }
        )
    return {"stories": out}


def _story_match(ctx: dict) -> dict:
    return {
        "matches": [
            {
                "story_id": c["id"],
                "fit": 4 - i,
                "reason": "Relevant experience",
                "angle": "Lead with the result",
            }
            for i, c in enumerate(ctx.get("catalog", [])[:2])
        ]
    }


def _blueprint(ctx: dict) -> dict:
    experts = ctx.get("experts", [])
    pick = [e for e in ("hr_talent", "backend_architect", "engineering_manager") if e in experts]
    pick = pick or experts[:1]
    names = {
        "hr_talent": "HR screen",
        "backend_architect": "Technical deep-dive",
        "engineering_manager": "Hiring manager",
    }
    styles = {
        "hr_talent": "supportive",
        "backend_architect": "deep_dive",
        "engineering_manager": "behavioral",
    }
    return {
        "company_type": "Product company",
        "summary": "Typical 3-round loop.",
        "rounds": [
            {
                "name": names.get(k, k),
                "persona": k,
                "style": styles.get(k, "standard"),
                "focus": "fit" if k == "hr_talent" else "depth",
                "question_count": 3,
            }
            for k in pick[: ctx.get("max_rounds", 3)]
        ],
    }


def _onsite_report(ctx: dict) -> dict:
    o = ctx.get("overall", 0)
    d = "hire" if o >= 70 else "lean_hire" if o >= 60 else "lean_no" if o >= 45 else "no"
    return {
        "decision": d,
        "summary": f"Average {o}/100 across rounds.",
        "strengths": ["Consistent communication"],
        "risks": ["Depth on missing skills"],
        "per_round": [f"{r['round']}: {r['score']}" for r in ctx.get("rounds", [])],
    }


def _code_review(ctx: dict) -> dict:
    passed, total = ctx.get("passed"), ctx.get("total")
    correct = 5 if total and passed == total else 3 if passed else 2
    return {
        "correctness": correct,
        "readability": 4,
        "complexity": "O(n) time, O(1) space",
        "bugs": [] if correct == 5 else ["Fails some tests"],
        "edge_cases": ["empty input", "negative numbers"],
        "summary": f"Tests {passed}/{total}." if total else "Reviewed without tests.",
        "follow_up": "How does it behave with negative numbers?",
    }


def _glossary(ctx: dict) -> dict:
    n = min(ctx.get("count", 5), 5)
    base = [
        ("要件定義", "ようけんていぎ", "định nghĩa yêu cầu", "spec"),
        ("リリース", "リリース", "phát hành", "release"),
        ("障害", "しょうがい", "sự cố", "bug"),
        ("工数", "こうすう", "công số", "estimate"),
        ("議事録", "ぎじろく", "biên bản họp", "meeting"),
    ]
    return {
        "terms": [
            {"term": t, "reading": r, "translation": tr, "category": c} for t, r, tr, c in base[:n]
        ]
    }


def _passages(ctx: dict) -> dict:
    n = ctx.get("count", 3)
    return {
        "passages": [
            {
                "source_text": "仕様変更により、リリース日を一週間延期します。影響範囲を確認してください。",
                "reference": "Do thay đổi đặc tả, ngày phát hành sẽ lùi một tuần. Vui lòng kiểm tra phạm vi "
                "ảnh hưởng.",
                "key_terms": [
                    {"term": "仕様変更", "translation": "thay đổi đặc tả"},
                    {"term": "影響範囲", "translation": "phạm vi ảnh hưởng"},
                ],
                "context": f"Client PM, passage {i + 1}",
            }
            for i in range(n)
        ]
    }


def _interp_score(ctx: dict) -> dict:
    attempt, ref = ctx.get("attempt", ""), ctx.get("reference", "")
    overlap = len(set(attempt.lower().split()) & set(ref.lower().split()))
    acc = max(1, min(5, 1 + overlap // 3))
    return {
        "accuracy": acc,
        "fluency": 4,
        "formality": 4,
        "omissions": [] if acc >= 4 else ["phạm vi ảnh hưởng"],
        "additions": [],
        "mistranslations": [],
        "register_notes": [],
        "back_translation": attempt,
        "better_version": ref,
    }


def _cv_review(ctx: dict) -> dict:
    answers: list[str] = ctx.get("answers", [])
    cv: str = ctx.get("cv", "")
    sugg = []
    if answers:
        quote = " ".join(answers[0].split()[:12])
        sugg.append(
            {
                "kind": "add",
                "section": "Experience",
                "suggestion": "Add a bullet about the outbox pattern with Kafka you described.",
                "evidence": quote,
                "source": "interview",
                "jd_requirement": (ctx.get("jd_skills") or [""])[0],
            }
        )
    line = next((ln for ln in cv.splitlines() if len(ln.split()) >= 4), "")
    if line:
        sugg.append(
            {
                "kind": "rewrite",
                "section": "Summary",
                "original": line,
                "suggestion": line + " — with measurable impact.",
                "evidence": line,
                "source": "cv",
            }
        )
    # An ungrounded one the server must drop:
    sugg.append(
        {
            "kind": "add",
            "section": "Awards",
            "suggestion": "Won a national hackathon",
            "evidence": "won the national hackathon gold medal in 2024",
            "source": "cv",
        }
    )
    return {"summary": "Bring interview strengths onto the CV.", "suggestions": sugg}


def _intro_script(ctx: dict) -> dict:
    texts = {
        "ja": "はじめまして。グエンと申します。バックエンドエンジニアとして五年間、JavaとSpring Bootで"
        "決済システムを開発してまいりました。御社のプロジェクトに貢献したいと考えております。"
        "よろしくお願いいたします。",
        "en": "Hello, I'm Nguyen. I have five years of experience as a backend engineer building "
        "payment systems with Java and Spring Boot. I'd love to contribute to your team.",
        "vi": "Xin chào, tôi là Nguyễn. Tôi có năm năm kinh nghiệm backend với Java và Spring Boot, "
        "xây dựng hệ thống thanh toán. Tôi mong được đóng góp cho đội ngũ.",
    }
    lang = ctx.get("language", "en")
    return {
        "text": texts.get(lang, texts["en"]),
        "key_points": ["Java", "Spring Boot", "payment systems"]
        if lang != "ja"
        else ["Java", "Spring Boot", "決済システム"],
        "phrases": [{"phrase": "よろしくお願いいたします", "meaning": "Rất mong được giúp đỡ"}],
        "reading": "",
    }


def _intro_feedback(ctx: dict) -> dict:
    cov = ctx.get("coverage", 0)
    return {
        "feedback": f"Bạn đã nói được {round(cov * 100)}% kịch bản.",
        "tips": ["Luyện lại đoạn bị bỏ sót"] if ctx.get("missed") else ["Rất tốt!"],
    }


# ---------------------------------------------------------------- FEAT-001 SDLC simulation
_SDLC_FACTS = [
    ("F1", "Bệnh nhân đặt lịch khám theo khung 30 phút, giờ làm việc 8:00–17:00", "functional"),
    ("F2", "Mỗi bác sĩ tối đa 16 lượt mỗi ngày", "constraint"),
    ("F3", "Huỷ lịch miễn phí trước 2 giờ, sau đó tính phí", "functional"),
    ("F4", "Gửi SMS nhắc lịch trước 24 giờ", "functional"),
    ("F5", "Giờ cao điểm 2.000 lượt đặt mỗi phút", "nfr"),
    ("F6", "Dữ liệu bệnh nhân lưu tại Việt Nam, mã hoá khi lưu", "constraint"),
    ("F7", "Hai người đặt cùng một khung giờ thì chỉ một người thành công", "edge_case"),
]
_SDLC_CHECKS = [
    ("T1", "Đặt lịch thành công vào khung còn trống", "happy"),
    ("T2", "Khung giờ cuối ngày 16:30 và ngoài giờ làm việc", "boundary"),
    ("T3", "Bác sĩ đã đủ 16 lượt thì từ chối", "boundary"),
    ("T4", "Hai yêu cầu đồng thời cùng khung giờ (race condition)", "negative"),
    ("T5", "Huỷ trước và sau mốc 2 giờ", "boundary"),
    ("T6", "Tải 2.000 lượt/phút, p95 dưới 500 ms", "nfr"),
]


def _sdlc_scenario(ctx: dict) -> dict:
    return {
        "title": "Hệ thống đặt lịch khám cho chuỗi phòng khám",
        "brief": "Chúng tôi muốn bệnh nhân tự đặt lịch khám online thay vì gọi điện. Bạn giúp làm nhé!",
        "context": "Chuỗi 12 phòng khám, 80 bác sĩ, hiện đặt lịch qua tổng đài.",
        "stakeholder": "Chị Mai — Product Owner",
        "facts": [{"id": i, "text": t, "category": c} for i, t, c in _SDLC_FACTS],
        "test_checklist": [{"id": i, "text": t, "kind": k} for i, t, k in _SDLC_CHECKS],
        "design_rubric": [
            "Chống đặt trùng (khoá / unique constraint)",
            "Hàng đợi gửi SMS",
            "Mở rộng khi cao điểm",
            "Mã hoá dữ liệu bệnh nhân",
        ],
        "deploy_rubric": [
            "Migration không khoá bảng",
            "Feature flag theo phòng khám",
            "Theo dõi tỉ lệ lỗi đặt lịch",
            "Kế hoạch rollback",
        ],
        "coding": {
            "function_name": "countAvailableSlots",
            "prompt": "Viết countAvailableSlots(booked, maxPerDay): số lượt còn trống của bác sĩ "
            "(booked = mảng giờ đã đặt, có thể trùng; không âm).",
            "starter_code": "function countAvailableSlots(booked, maxPerDay) {\n  // TODO\n}\n",
            "tests": [
                {"args": [["08:00", "08:30"], 16], "expected": 14},
                {"args": [[], 16], "expected": 16},
                {"args": [["08:00", "08:00"], 16], "expected": 15},
                {"args": [new_list(20), 16], "expected": 0},
            ],
        },
    }


def new_list(n: int) -> list[str]:
    return [f"{8 + i // 2:02d}:{'00' if i % 2 == 0 else '30'}" for i in range(n)]


def _words(text: str) -> set[str]:
    return {w.strip(".,?!:;()").lower() for w in text.split() if len(w.strip(".,?!:;()")) > 2}


def _sdlc_stakeholder(ctx: dict) -> dict:
    """Reveal the facts whose keywords appear in the question (deterministic)."""
    q = _words(ctx.get("question", ""))
    hits = [f for f in ctx.get("facts", []) if len(q & _words(f["text"])) >= 1]
    if not hits:
        return {
            "reply": "Phần đó chúng tôi chưa quyết định. Bạn đề xuất thế nào?",
            "revealed_fact_ids": [],
        }
    return {
        "reply": " ".join(f["text"] + "." for f in hits[:2]),
        "revealed_fact_ids": [f["id"] for f in hits[:2]],
    }


def _sdlc_score(ctx: dict) -> dict:
    text = ctx.get("text", "")
    n = len(text.split())
    score = 2 if n < 30 else 3 if n < 80 else 4
    covered = []
    if ctx.get("stage") == "test_cases":
        t = _words(text)
        covered = [c["id"] for c in ctx.get("checklist", []) if len(t & _words(c["text"])) >= 2]
    return {
        "score": score,
        "strengths": ["Cấu trúc rõ ràng"] if n >= 30 else [],
        "gaps": ["Cần thêm chi tiết và số liệu"] if n < 80 else [],
        "feedback": f"Bài nộp {n} từ cho pha {ctx.get('stage')}.",
        "covered_ids": covered,
    }


def _sdlc_report(ctx: dict) -> dict:
    return {
        "summary": "Bạn đi hết chuỗi SDLC; mạnh ở cấu trúc, cần khai thác yêu cầu sâu hơn.",
        "next_steps": ["Luyện đặt câu hỏi về ràng buộc và NFR", "Bổ sung test biên và đồng thời"],
    }


_RESPONDERS: dict[str, Callable[[dict], dict]] = {
    "documents.extract_cv": _extract_cv,
    "documents.extract_jd": _extract_jd,
    "question_bank.match": _match,
    "question_bank.generate": _generate,
    "interviews.next_move": _next_move,
    "evaluation.score_question": _score_question,
    "evaluation.summary": _summary,
    "learning.plan": _plan,
    "drills.generate": _generate,
    "tutor.quiz": _quiz,
    "tutor.grade_short": _grade_short,
    "stories.extract": _stories,
    "stories.match": _story_match,
    "onsite.blueprint": _blueprint,
    "onsite.report": _onsite_report,
    "coding.review": _code_review,
    "interpretation.glossary": _glossary,
    "interpretation.passages": _passages,
    "interpretation.score": _interp_score,
    "cvdoctor.review": _cv_review,
    "selfintro.script": _intro_script,
    "selfintro.feedback": _intro_feedback,
    "sdlc.scenario": _sdlc_scenario,
    "sdlc.stakeholder": _sdlc_stakeholder,
    "sdlc.score_stage": _sdlc_score,
    "sdlc.report": _sdlc_report,
}


class FakeLLM:
    model = "fake-1"

    async def complete_json(
        self,
        *,
        task: str,
        system: str,
        prompt: str,
        schema: type[T],
        tier: Tier = "fast",
        context: dict[str, Any] | None = None,
        images: list[bytes] | None = None,
    ) -> LLMResult[T]:
        responder = _RESPONDERS.get(task)
        if responder is None:
            raise KeyError(f"FakeLLM has no responder for task '{task}'")
        data: BaseModel = schema.model_validate(responder(context or {}))
        return LLMResult(data, self.model, tokens=len(prompt) // 4)

    async def complete_text(
        self,
        *,
        task: str,
        system: str,
        messages: list[ChatMessage],
        tier: Tier = "fast",
        context: dict[str, Any] | None = None,
    ) -> TextResult:
        if task == "tutor.ask":
            topic = (context or {}).get("topic", "this topic")
            return TextResult(
                f"Hãy nghĩ về {topic} qua một ví dụ cụ thể: … Bạn thử giải thích "
                f"lại bằng lời của mình xem — khi nào thì không nên dùng nó?",
                self.model,
                tokens=40,
            )
        return TextResult("OK", self.model, tokens=10)
