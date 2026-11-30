"""Retake · mastery (Kalman) · SM-2 · daily drill · tutor quiz · post-evaluation idempotency."""

from datetime import datetime, timedelta

from app.db import base as db
from app.modules.practice.logic import Card, Mastery, observe, sm2, streak
from app.workers.tasks import post_evaluation
from tests.conftest import LONG, auth, make_question_set, run_interview

TODAY = "2026-11-27"


# ------------------------------------------------------------------ pure logic
def test_mastery_converges_and_shrinks_uncertainty():
    m = Mastery()
    for _ in range(12):
        m = observe(m, 4, difficulty=3)
    assert 3.8 < m.mean <= 4.0 and m.std < 0.5 and m.n == 12
    hard, easy = observe(Mastery(), 5, difficulty=5), observe(Mastery(), 5, difficulty=1)
    assert hard.mean > easy.mean  # harder questions are more informative


def test_sm2_schedule():
    c = sm2(Card(), 5)
    assert (c.repetitions, c.interval_days) == (1, 1)
    c = sm2(c, 5)
    assert c.interval_days == 6
    c = sm2(c, 4)
    assert c.interval_days == round(6 * c.ease) or c.interval_days >= 14
    lapse = sm2(c, 2)
    assert (lapse.repetitions, lapse.interval_days) == (0, 1) and lapse.ease < c.ease


def test_streak_counts_consecutive_days():
    d = lambda n: (datetime(2026, 11, 27) - timedelta(days=n)).date().isoformat()  # noqa: E731
    assert streak({d(0), d(1), d(2), d(4)}, TODAY) == 3
    assert streak({d(1), d(2)}, TODAY) == 2  # today not done yet → streak survives
    assert streak({d(2)}, TODAY) == 0


# ------------------------------------------------------------------ end-to-end
def low_then_long(i: int) -> str:
    # Q1: three short answers (follow-ups exhausted) → low score; then strong answers.
    return "Không rõ lắm." if i < 3 else LONG


async def _scored_interview(client, h, **qs_body):
    qs = await make_question_set(client, h, **qs_body)
    iv = await run_interview(client, h, qs["id"], answer=low_then_long)
    assert iv["status"] == "evaluated"
    return qs, iv


async def test_post_evaluation_feeds_mastery_and_reviews_idempotently(client):
    h = await auth(client, "pr1")
    qs, iv = await _scored_interview(client, h)
    skills = (await client.get(f"/skills?today={TODAY}", headers=h)).json()
    assessed = [s for s in skills["skills"] if s["observations"]]
    assert assessed and skills["reviews_due"] == 0  # first review is due tomorrow

    from sqlalchemy import func, select

    from app.db.models import ReviewItem, SkillState

    async with db.SessionLocal() as s:
        reviews = await s.scalar(select(func.count()).select_from(ReviewItem))
        obs = await s.scalar(select(func.sum(SkillState.observations)))
    assert reviews == 1  # the poorly answered first question
    await post_evaluation({}, iv["id"])  # retried job must not double count
    async with db.SessionLocal() as s:
        assert await s.scalar(select(func.sum(SkillState.observations))) == obs


async def test_retake_shows_before_after_and_updates_review(client):
    h = await auth(client, "pr2")
    qs, iv = await _scored_interview(client, h)
    q1 = qs["questions"][0]["id"]
    r = await client.post(
        f"/interviews/{iv['id']}/questions/{q1}/retake",
        headers=h,
        json={"answer": LONG + " " + LONG},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["previous_score"] == 1 and body["score"] > 1
    assert body["result"]["delta"] == body["score"] - 1
    assert len((await client.get(f"/interviews/{iv['id']}/retakes", headers=h)).json()) == 1
    other = await auth(client, "pr2-other")
    assert (
        await client.post(
            f"/interviews/{iv['id']}/questions/{q1}/retake", headers=other, json={"answer": "x"}
        )
    ).status_code == 404


async def test_daily_drill_flow(client):
    h = await auth(client, "pr3")
    await _scored_interview(client, h)
    tomorrow = "2026-11-28"
    from sqlalchemy import update

    from app.db.models import ReviewItem

    async with db.SessionLocal() as s:  # make the review due "tomorrow"
        await s.execute(update(ReviewItem).values(due_at=datetime(2026, 11, 28, 8)))
        await s.commit()

    d1 = (await client.post("/drills/today", headers=h, json={"day": tomorrow})).json()
    d2 = (await client.post("/drills/today", headers=h, json={"day": tomorrow})).json()
    assert d1["id"] == d2["id"]  # idempotent per day
    kinds = [i["kind"] for i in d1["items"]]
    assert kinds.count("review") == 1 and len(kinds) == 5
    for idx in range(len(d1["items"])):
        r = await client.post(
            f"/drills/{d1['id']}/items/{idx}/answer", headers=h, json={"answer": LONG}
        )
        assert r.status_code == 200, r.text
    assert r.json()["status"] == "done"
    assert (
        await client.post(f"/drills/{d1['id']}/items/0/answer", headers=h, json={"answer": LONG})
    ).status_code == 409
    skills = (await client.get(f"/skills?today={tomorrow}", headers=h)).json()
    assert skills["streak"] == 1


async def test_tutor_quiz_gates_task_completion(client):
    h = await auth(client, "pr4")
    _, iv = await _scored_interview(client, h)
    quiz = (await client.post(f"/interviews/{iv['id']}/plan/tasks/1:0/quiz", headers=h)).json()
    assert all("answer_index" not in q and "rubric" not in q for q in quiz["quiz"])  # no leaks
    fail = (
        await client.post(
            f"/quizzes/{quiz['id']}/submit", headers=h, json={"answers": [2, 0, "no"]}
        )
    ).json()
    assert fail["status"] == "failed"
    assert (
        await client.post(f"/quizzes/{quiz['id']}/submit", headers=h, json={"answers": [0, 1, "x"]})
    ).status_code == 409
    quiz2 = (await client.post(f"/interviews/{iv['id']}/plan/tasks/1:0/quiz", headers=h)).json()
    ok = (
        await client.post(
            f"/quizzes/{quiz2['id']}/submit",
            headers=h,
            json={"answers": [0, 1, "It decouples writes from publishing at the cost of latency"]},
        )
    ).json()
    assert ok["status"] == "passed" and ok["score"] == 1.0
    plan = (await client.get(f"/interviews/{iv['id']}/learning-plan", headers=h)).json()
    assert plan["progress"]["1:0"]["verified"] is True
    reply = (
        await client.post(
            "/tutor/ask",
            headers=h,
            json={"interview_id": iv["id"], "task_key": "1:0", "message": "Giải thích giúp mình?"},
        )
    ).json()
    assert "?" in reply["reply"]  # Socratic: asks back
    assert (
        await client.post(f"/interviews/{iv['id']}/plan/tasks/9:9/quiz", headers=h)
    ).status_code == 404
