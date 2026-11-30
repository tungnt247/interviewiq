"""Starter catalog. In production this is admin-managed content (+ embeddings for RAG)."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import LearningResource

SEED: list[dict] = [
    # ---- IT
    {
        "domain": "it",
        "competency": "technical_fundamentals",
        "language": "en",
        "kind": "article",
        "title": "Spring Boot reference documentation",
        "url": "https://docs.spring.io/spring-boot/",
        "level": 2,
        "est_hours": 6,
        "tags": ["java", "spring boot"],
    },
    {
        "domain": "it",
        "competency": "technical_fundamentals",
        "language": "en",
        "kind": "article",
        "title": "Vue.js guide",
        "url": "https://vuejs.org/guide/",
        "level": 2,
        "est_hours": 6,
        "tags": ["vue"],
    },
    {
        "domain": "it",
        "competency": "system_design",
        "language": "en",
        "kind": "article",
        "title": "System Design Primer",
        "url": "https://github.com/donnemartin/system-design-primer",
        "level": 3,
        "est_hours": 10,
    },
    {
        "domain": "it",
        "competency": "problem_solving",
        "language": "en",
        "kind": "practice",
        "title": "NeetCode roadmap (patterns-based DSA practice)",
        "url": "https://neetcode.io/roadmap",
        "level": 2,
        "est_hours": 15,
    },
    {
        "domain": "it",
        "competency": "engineering_practices",
        "language": "en",
        "kind": "article",
        "title": "Refactoring.Guru — design patterns & refactoring",
        "url": "https://refactoring.guru",
        "level": 2,
        "est_hours": 6,
    },
    {
        "domain": "it",
        "competency": "engineering_practices",
        "language": "en",
        "kind": "article",
        "title": "OWASP Top 10",
        "url": "https://owasp.org/www-project-top-ten/",
        "level": 2,
        "est_hours": 3,
    },
    {
        "domain": "it",
        "competency": "communication",
        "language": "en",
        "kind": "practice",
        "title": "STAR answers: record 3 project stories and self-review",
        "url": None,
        "level": 1,
        "est_hours": 3,
    },
    {
        "domain": "it",
        "competency": "collaboration",
        "language": "vi",
        "kind": "practice",
        "title": "Chuẩn bị 3 câu chuyện về teamwork / xử lý xung đột theo STAR",
        "url": None,
        "level": 1,
        "est_hours": 2,
    },
    # ---- Comtor
    {
        "domain": "comtor",
        "competency": "language_proficiency",
        "language": "ja",
        "kind": "practice",
        "title": "JLPT official sample questions",
        "url": "https://www.jlpt.jp/e/samples/forlearners.html",
        "level": 3,
        "est_hours": 8,
    },
    {
        "domain": "comtor",
        "competency": "interpretation_accuracy",
        "language": "ja",
        "kind": "practice",
        "title": "Shadowing + consecutive interpretation drills on IT meeting recordings",
        "url": None,
        "level": 3,
        "est_hours": 10,
    },
    {
        "domain": "comtor",
        "competency": "it_terminology",
        "language": "ja",
        "kind": "practice",
        "title": "IT用語 flashcards: 仕様・不具合・テスト・リリース・見積 (Anki deck)",
        "url": None,
        "level": 2,
        "est_hours": 6,
    },
    {
        "domain": "comtor",
        "competency": "business_communication",
        "language": "ja",
        "kind": "practice",
        "title": "ビジネスメール & 報連相 templates — write 5 real reports",
        "url": None,
        "level": 2,
        "est_hours": 5,
    },
    {
        "domain": "comtor",
        "competency": "bridging",
        "language": "vi",
        "kind": "practice",
        "title": "Role-play: thay đổi spec / báo trễ deadline giữa khách hàng và team",
        "url": None,
        "level": 2,
        "est_hours": 3,
    },
    {
        "domain": "comtor",
        "competency": "cultural_awareness",
        "language": "vi",
        "kind": "article",
        "title": "Văn hoá làm việc với khách hàng Nhật: horenso, nemawashi",
        "url": None,
        "level": 1,
        "est_hours": 2,
    },
]


async def seed_resources(session: AsyncSession) -> int:
    if await session.scalar(select(func.count()).select_from(LearningResource)):
        return 0
    session.add_all(LearningResource(**r) for r in SEED)
    await session.commit()
    return len(SEED)
