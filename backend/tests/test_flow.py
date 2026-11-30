"""End-to-end: CV + JD → question set → interview (text mode) → evaluation → plan."""

from app.infra.state_store import get_state_store
from tests.conftest import COMTOR_JD, CV_TEXT, JD_TEXT, auth, sse_events, upload

LONG_ANSWER = (
    "In my payment platform we used Spring Boot services with PostgreSQL. For example we "
    "introduced an outbox table and Kafka to publish events reliably; the trade-off was "
    "extra latency and operational cost, but we gained at-least-once delivery and could "
    "replay events. I measured p99 latency and tuned connection pools accordingly."
)


async def _prepare(client, headers, *, jd_text=JD_TEXT, **qs_body):
    cv = await upload(client, headers, "cv", CV_TEXT)
    jd = await upload(client, headers, "jd", jd_text)
    assert cv["status"] == "parsed" and jd["status"] == "parsed"
    r = await client.post(
        "/question-sets", headers=headers, json={"cv_id": cv["id"], "jd_id": jd["id"], **qs_body}
    )
    assert r.status_code == 202, r.text
    qs = r.json()
    assert qs["status"] == "ready", qs
    return cv, jd, qs


async def test_full_pipeline(client):
    h = await auth(client, "user-a")
    cv, jd, qs = await _prepare(
        client, h, domain="it", language="vi", question_count=4, style="standard"
    )
    assert qs["persona"] == "backend_architect"  # auto-picked from "Senior Backend Engineer"

    assert "kafka" in jd["profile"]["required_skills"]
    assert "kafka" in qs["match_analysis"]["missing_skills"]
    assert len(qs["questions"]) == 4
    assert qs["questions"][0]["text"].startswith("Câu hỏi 1")  # generated in Vietnamese

    iv = (
        await client.post(
            "/interviews", headers=h, json={"question_set_id": qs["id"], "mode": "text"}
        )
    ).json()
    assert iv["status"] == "created"

    r = await client.post(f"/interviews/{iv['id']}/start", headers=h)
    events = sse_events(r.text)
    turns = [d for e, d in events if e == "turn"]
    assert turns[0]["text"].startswith("Xin chào")
    assert turns[1]["question_id"] == qs["questions"][0]["id"]

    # Q1: short answer → follow-up; then a full answer moves on.
    r = await client.post(
        f"/interviews/{iv['id']}/messages",
        headers=h,
        json={"content": "I used Spring.", "duration_ms": 2000},
    )
    t = [d for e, d in sse_events(r.text) if e == "turn"]
    assert t[0]["is_follow_up"] is True

    done = False
    for _ in range(10):
        r = await client.post(
            f"/interviews/{iv['id']}/messages",
            headers=h,
            json={"content": LONG_ANSWER, "duration_ms": 30000},
        )
        ev = sse_events(r.text)
        done = ev[-1][1]["interview_done"]
        if done:
            assert ev[-2][1]["text"].startswith("Buổi phỏng vấn đến đây là kết thúc")
            break
    assert done

    detail = (await client.get(f"/interviews/{iv['id']}", headers=h)).json()
    assert detail["status"] == "evaluated"
    seqs = [t["seq"] for t in detail["turns"]]
    assert seqs == list(range(len(seqs)))  # gap-free, ordered transcript

    evaluation = (await client.get(f"/interviews/{iv['id']}/evaluation", headers=h)).json()
    assert evaluation["status"] == "done"
    assert 0 <= evaluation["overall_score"] <= 100
    assert len(evaluation["question_scores"]) == 4
    assert evaluation["communication"]["pace_per_min"] is not None
    assert evaluation["feedback"]["hiring_signal"]
    assert detail["overall_score"] == evaluation["overall_score"]

    plan = (await client.get(f"/interviews/{iv['id']}/learning-plan", headers=h)).json()
    assert plan["status"] == "done"
    gap_keys = [g["competency"] for g in plan["gaps"]]
    assert "technical_fundamentals" in gap_keys  # JD skills missing from CV → gap
    assert plan["plan"]["weeks"]
    assert plan["plan"]["total_hours"] > 0
    resources = [r for w in plan["plan"]["weeks"] for t in w["tasks"] for r in t["resources"]]
    assert resources and all(r["id"] for r in resources)  # only real catalog items

    history = (await client.get("/interviews", headers=h)).json()
    assert [i["id"] for i in history] == [iv["id"]]


async def test_comtor_bilingual_interpretation(client):
    h = await auth(client, "comtor-user")
    jd = await upload(client, h, "jd", COMTOR_JD)
    assert jd["profile"]["domain"] == "comtor"

    r = await client.post(
        "/question-sets", headers=h, json={"jd_id": jd["id"], "domain": "comtor", "language": "ja"}
    )
    assert r.status_code == 422  # secondary_language required for comtor

    r = await client.post(
        "/question-sets",
        headers=h,
        json={
            "jd_id": jd["id"],
            "domain": "comtor",
            "language": "ja",
            "secondary_language": "vi",
            "question_count": 4,
        },
    )
    qs = r.json()
    interp = [q for q in qs["questions"] if q["type"] == "interpretation"]
    assert interp and interp[0]["extra"]["target_lang"] == "vi"

    iv = (
        await client.post(
            "/interviews", headers=h, json={"question_set_id": qs["id"], "mode": "voice"}
        )
    ).json()
    r = await client.post(f"/interviews/{iv['id']}/start", headers=h)
    turns = [d for e, d in sse_events(r.text) if e == "turn"]
    assert turns[0]["text"].startswith("本日は")  # Japanese greeting

    # Walk to the interpretation question and check the source passage is spoken.
    seen_source = False
    for _ in range(12):
        r = await client.post(
            f"/interviews/{iv['id']}/messages", headers=h, json={"content": " ".join(["回答"] * 20)}
        )
        events = sse_events(r.text)
        if any("ベトナム語に通訳" in d.get("text", "") for e, d in events if e == "turn"):
            seen_source = True
        if events[-1][1]["interview_done"]:
            break
    assert seen_source


async def test_state_loss_rehydrates_from_transcript(client):
    h = await auth(client, "user-r")
    _, _, qs = await _prepare(client, h, question_count=3)
    iv = (
        await client.post(
            "/interviews", headers=h, json={"question_set_id": qs["id"], "mode": "text"}
        )
    ).json()
    await client.post(f"/interviews/{iv['id']}/start", headers=h)
    await client.post(f"/interviews/{iv['id']}/messages", headers=h, json={"content": LONG_ANSWER})

    await get_state_store().delete(iv["id"])  # simulate Redis eviction / pod restart

    r = await client.post(
        f"/interviews/{iv['id']}/messages", headers=h, json={"content": LONG_ANSWER}
    )
    assert r.status_code == 200
    detail = (await client.get(f"/interviews/{iv['id']}", headers=h)).json()
    seqs = [t["seq"] for t in detail["turns"]]
    assert seqs == list(range(len(seqs)))  # no duplicate / clobbered seq after rehydrate


async def test_end_early_without_answers_is_abandoned(client):
    h = await auth(client, "user-e")
    _, _, qs = await _prepare(client, h, question_count=3)
    iv = (await client.post("/interviews", headers=h, json={"question_set_id": qs["id"]})).json()
    await client.post(f"/interviews/{iv['id']}/start", headers=h)
    r = await client.post(f"/interviews/{iv['id']}/end", headers=h)
    assert r.json()["status"] == "abandoned"
