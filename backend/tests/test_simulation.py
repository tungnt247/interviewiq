"""Story bank · Mock onsite · Panel interviews · Live coding · Delivery analytics."""

import base64
import io

from PIL import Image

from tests.conftest import LONG, auth, make_question_set, run_interview, sse_events

STORY = (
    "Khi dự án bị trễ hạn, tôi chủ động họp với khách hàng để thống nhất lại phạm vi. "
    "Tôi chia nhỏ công việc và phân công lại cho team. Kết quả là chúng tôi giao đúng "
    "hạn và khách hàng gia hạn hợp đồng."
)


# ------------------------------------------------------------------ story bank
async def test_stories_extracted_from_answers_and_suggested(client):
    h = await auth(client, "st1")
    qs = await make_question_set(client, h, style="behavioral", persona="engineering_manager")
    await run_interview(client, h, qs["id"], answer=lambda i: STORY)
    stories = (await client.get("/stories", headers=h)).json()
    assert stories, "stories should be extracted after evaluation"
    s = stories[0]
    assert s["source_interview_id"] and "task" in s["missing"]  # never invented
    assert 0 < s["completeness"] < 1

    patched = (
        await client.patch(f"/stories/{s['id']}", headers=h, json={"task": "Giữ deadline"})
    ).json()
    assert "task" not in patched["missing"]
    sug = (
        await client.post(
            "/stories/suggest", headers=h, json={"question": "Kể về lần bạn xử lý xung đột"}
        )
    ).json()
    assert sug and sug[0]["story"]["id"] in {x["id"] for x in stories}

    other = await auth(client, "st1-other")
    assert (await client.get("/stories", headers=other)).json() == []
    assert (await client.delete(f"/stories/{s['id']}", headers=other)).status_code == 404


# ------------------------------------------------------------------ mock onsite
async def test_mock_onsite_runs_in_order_and_reports(client):
    h = await auth(client, "on1")
    qs = await make_question_set(client, h)  # uploads CV/JD
    docs = (await client.get("/documents", headers=h)).json()
    cv = next(d for d in docs if d["kind"] == "cv")
    jd = next(d for d in docs if d["kind"] == "jd")
    loop = (
        await client.post(
            "/onsite",
            headers=h,
            json={"cv_id": cv["id"], "jd_id": jd["id"], "language": "vi", "max_rounds": 3},
        )
    ).json()
    assert loop["status"] == "ready" and len(loop["rounds"]) == 3
    assert [r["persona"] for r in loop["rounds"]] == [
        "hr_talent",
        "backend_architect",
        "engineering_manager",
    ]
    assert all(r["question_set_status"] == "ready" for r in loop["rounds"])
    assert (
        await client.post(f"/onsite/{loop['id']}/rounds/1/start", headers=h, json={"mode": "text"})
    ).status_code == 409  # in order

    for n in range(3):
        iv = (
            await client.post(
                f"/onsite/{loop['id']}/rounds/{n}/start", headers=h, json={"mode": "text"}
            )
        ).json()
        assert iv["onsite_round"] == n and iv["persona"] == loop["rounds"][n]["persona"]
        await client.post(f"/interviews/{iv['id']}/start", headers=h)
        for _ in range(30):
            r = await client.post(
                f"/interviews/{iv['id']}/messages", headers=h, json={"content": LONG}
            )
            if sse_events(r.text)[-1][1]["interview_done"]:
                break
    done = (await client.get(f"/onsite/{loop['id']}", headers=h)).json()
    assert done["status"] == "done"
    assert done["report"]["decision"] in ("strong_hire", "hire", "lean_hire", "lean_no", "no")
    assert done["report"]["overall_score"] is not None
    assert qs  # silence unused


# ------------------------------------------------------------------ panel
async def test_panel_interview_assigns_speakers(client):
    h = await auth(client, "pa1")
    qs = await make_question_set(client, h, question_count=4)
    bad = await client.post(
        "/interviews", headers=h, json={"question_set_id": qs["id"], "panel": ["jp_client_pm"]}
    )
    assert bad.status_code == 422
    iv = await run_interview(client, h, qs["id"], panel=["hr_talent"])
    assert iv["panel"] == ["backend_architect", "hr_talent"]
    greeting = iv["turns"][0]["content"]
    assert "Hoàng Minh" in greeting and "Thu Hà" in greeting
    speakers = {t["speaker"] for t in iv["turns"] if t["role"] == "interviewer"}
    assert speakers == {"backend_architect", "hr_talent"}  # both panelists ask questions


# ------------------------------------------------------------------ live coding
def _png() -> str:
    buf = io.BytesIO()
    Image.new("RGB", (200, 120), "white").save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


async def test_live_coding_round(client):
    h = await auth(client, "co1")
    qs = await make_question_set(client, h, style="live_coding", question_count=6)
    coding = [q for q in qs["questions"] if q["type"] == "coding"]
    assert coding and coding[0]["extra"]["tests"], "live_coding style → runnable coding task"

    iv = (
        await client.post(
            "/interviews", headers=h, json={"question_set_id": qs["id"], "mode": "text"}
        )
    ).json()
    q = coding[0]
    assert (
        await client.post(
            f"/interviews/{iv['id']}/code", headers=h, json={"question_id": q["id"], "code": "x"}
        )
    ).status_code == 409  # not live yet
    await client.post(f"/interviews/{iv['id']}/start", headers=h)
    code = (
        "function sumEven(nums) { return nums.filter(n => n % 2 === 0).reduce((a, b) => a + b, 0) }"
    )
    r = await client.post(
        f"/interviews/{iv['id']}/code",
        headers=h,
        json={
            "question_id": q["id"],
            "language": "javascript",
            "code": code,
            "run_result": {"passed": 3, "total": 3, "results": []},
            "whiteboard_png_b64": _png(),
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["review"]["correctness"] == 5 and body["utterances"]
    subs = (await client.get(f"/interviews/{iv['id']}/code", headers=h)).json()
    assert subs[0]["has_whiteboard"] and subs[0]["run_result"]["passed"] == 3
    detail = (await client.get(f"/interviews/{iv['id']}", headers=h)).json()
    assert any("[Code submission" in t["content"] for t in detail["turns"])
    bad = await client.post(
        f"/interviews/{iv['id']}/code",
        headers=h,
        json={
            "question_id": q["id"],
            "whiteboard_png_b64": base64.b64encode(b"GIF89a....").decode(),
        },
    )
    assert bad.status_code == 422


# ------------------------------------------------------------------ delivery
METRICS = {
    "samples": 600,
    "speaking_time_s": 300,
    "face_visible_pct": 0.95,
    "eye_contact_pct": 0.3,
    "head_movement": 0.2,
    "pause_ratio": 0.2,
    "long_pauses": 4,
    "pitch_variability": 1.0,
    "consent": True,
}


async def test_delivery_metrics_and_tips(client):
    h = await auth(client, "de1")
    qs = await make_question_set(client, h)
    iv = await run_interview(client, h, qs["id"])
    assert (
        await client.post(
            f"/interviews/{iv['id']}/delivery", headers=h, json={**METRICS, "consent": False}
        )
    ).status_code == 409
    r = (await client.post(f"/interviews/{iv['id']}/delivery", headers=h, json=METRICS)).json()
    codes = {t["code"] for t in r["tips"]}
    assert {"eye_contact_low", "long_pauses", "monotone"} <= codes
    assert (await client.get(f"/interviews/{iv['id']}", headers=h)).json()["delivery_metrics"][
        "eye_contact_pct"
    ] == 0.3

    iv2 = await run_interview(client, h, qs["id"], candidate_appearance={"video_mode": "avatar"})
    r2 = (await client.post(f"/interviews/{iv2['id']}/delivery", headers=h, json=METRICS)).json()
    assert r2["eye_contact_pct"] is None  # avatar mode: no visual metrics
    assert (
        await client.post(
            f"/interviews/{iv['id']}/delivery", headers=h, json={**METRICS, "eye_contact_pct": 3}
        )
    ).status_code == 422
