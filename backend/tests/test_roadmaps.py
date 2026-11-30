import re

from app.interviewers.personas import PERSONAS
from app.modules.learning.roadmaps import (
    COMPETENCY_ROADMAPS,
    ROADMAPS,
    SKILL_ALIASES,
    roadmap_for_skill,
    role_roadmap,
    stages_for,
    study_items,
)
from tests.conftest import auth, sse_events
from tests.test_flow import _prepare

# Verified on roadmap.sh (Nov 2026): projects pages that list projects, and question guides.
VERIFIED_PROJECTS = {"backend", "frontend", "devops"}
VERIFIED_QUESTIONS = {
    "angular",
    "spring-boot",
    "kubernetes",
    "cpp",
    "system-design",
    "rest-api",
    "python",
    "javascript-coding",
    "nodejs",
    "java",
    "sql",
    "sql-queries",
    "javascript",
    "data-science",
    "golang",
    "data-analyst",
    "full-stack",
    "devops",
    "react",
    "backend",
    "frontend",
}


def test_catalog_links_are_consistent():
    for rm in ROADMAPS.values():
        assert re.fullmatch(r"https://roadmap\.sh/[a-z0-9-]+", rm.url)
        assert (rm.projects_url is not None) == (rm.slug in VERIFIED_PROJECTS)
        if rm.questions_slug:
            assert rm.questions_slug in VERIFIED_QUESTIONS
    for slug in SKILL_ALIASES.values():
        assert slug in ROADMAPS
    for persona in PERSONAS.values():
        assert all(s in ROADMAPS for s in persona.roadmaps), persona.key
    for slugs in COMPETENCY_ROADMAPS.values():
        assert all(s in ROADMAPS or s in ("role", "skills") for s in slugs)


def test_skill_and_role_mapping():
    assert roadmap_for_skill("Spring Boot").slug == "spring-boot"
    assert roadmap_for_skill("K8s").slug == "kubernetes"
    assert roadmap_for_skill("PostgreSQL").slug == "sql"
    assert roadmap_for_skill("COBOL") is None
    assert role_roadmap("Senior Frontend Engineer (Vue)").slug == "frontend"
    assert role_roadmap("Software Engineer", ("devops", "docker")).slug == "devops"
    assert role_roadmap("Engineer", (), ["vue", "typescript", "css"]).slug == "frontend"
    assert role_roadmap(None).slug == "backend"


def test_stage_selection_by_score_and_level():
    assert stages_for(0, "junior", assessed=False) == ["beginner", "intermediate"]
    assert stages_for(3.0, "senior", assessed=True) == ["intermediate", "advanced"]
    assert stages_for(4.0, "senior", assessed=True) == ["advanced"]
    assert stages_for(4.0, "fresher", assessed=True) == ["beginner"]  # capped by level


def test_study_items_for_missing_jd_skills():
    items = study_items(
        domain="it",
        competency="technical_fundamentals",
        current=2.0,
        assessed=True,
        level="middle",
        jd_title="Backend Engineer",
        missing_skills=["Redis", "Kubernetes", "COBOL"],
        persona_roadmaps=(),
    )
    slugs = [i["roadmap"] for i in items]
    assert slugs[0] == "backend" and {"redis", "kubernetes"} <= set(slugs)
    redis = next(i for i in items if i["roadmap"] == "redis")
    assert redis["skills"] == ["Redis"] and redis["url"] == "https://roadmap.sh/redis"
    assert redis["topics"]  # our own stage checkpoints


def test_comtor_terminology_uses_beginner_stage_only():
    items = study_items(
        domain="comtor",
        competency="it_terminology",
        current=1.0,
        assessed=True,
        level="senior",
        jd_title="IT Comtor",
        missing_skills=[],
        persona_roadmaps=("qa",),
    )
    assert items and {i["stage"] for i in items} == {"beginner"}
    assert (
        study_items(
            domain="comtor",
            competency="bridging",
            current=1,
            assessed=True,
            level="junior",
            jd_title=None,
            missing_skills=[],
            persona_roadmaps=(),
        )
        == []
    )  # soft skill → curated, not roadmap


async def test_learning_plan_links_roadmaps_and_covers_jd_skills(client):
    h = await auth(client, "rm-user")
    _, _, qs = await _prepare(client, h, language="vi", question_count=4, style="standard")
    iv = (await client.post("/interviews", headers=h, json={"question_set_id": qs["id"]})).json()
    await client.post(f"/interviews/{iv['id']}/start", headers=h)
    for _ in range(12):
        r = await client.post(
            f"/interviews/{iv['id']}/messages", headers=h, json={"content": "short answer"}
        )
        if sse_events(r.text)[-1][1]["interview_done"]:
            break
    plan = (await client.get(f"/interviews/{iv['id']}/learning-plan", headers=h)).json()
    assert plan["status"] == "done"
    used = {
        r["roadmap"]
        for w in plan["plan"]["weeks"]
        for t in w["tasks"]
        for r in t["resources"]
        if r.get("source") == "roadmap.sh"
    }
    # JD requires Kafka/Kubernetes/Redis, CV lacks them → each has a roadmap task.
    assert {"redis", "kubernetes", "system-design"} <= used
    assert {r["slug"] for r in plan["plan"]["roadmaps"]} == used
    backend = next(r for r in plan["plan"]["roadmaps"] if r["slug"] == "backend")
    assert backend["projects_url"] == "https://roadmap.sh/backend/projects"
    assert "roadmap.sh" in plan["plan"]["source_note"]
    tech_gap = next(g for g in plan["gaps"] if g["competency"] == "technical_fundamentals")
    assert tech_gap["roadmaps"][0] == "backend"
