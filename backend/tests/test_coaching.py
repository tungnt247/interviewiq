"""Comtor Interpretation Lab · CV Doctor (grounding) · Self-intro coach · Orgs & mentors."""

from app.i18n.languages import get_language
from app.modules.cvdoctor.service import grounded
from app.modules.interpretation.service import latency_label, term_hits
from app.modules.selfintro.service import align
from tests.conftest import COMTOR_JD, auth, make_question_set, run_interview, upload


# ------------------------------------------------------------------ interpretation lab
def test_term_hits_and_latency():
    terms = [
        {"term": "仕様変更", "translation": "thay đổi đặc tả"},
        {"term": "影響範囲", "translation": "phạm vi ảnh hưởng"},
    ]
    hit, miss = term_hits("Do THAY ĐỔI ĐẶC TẢ nên lùi lịch.", terms)
    assert hit == ["仕様変更"] and miss == ["影響範囲"]
    assert [latency_label(x) for x in (800, 2500, 5000, None)] == ["fast", "ok", "slow", None]


async def test_interpretation_lab_flow(client):
    h = await auth(client, "ip1")
    jd = await upload(client, h, "jd", COMTOR_JD)
    assert (
        await client.post(
            "/interpretation/glossaries",
            headers=h,
            json={"source_language": "ja", "target_language": "ja"},
        )
    ).status_code == 422
    g = (
        await client.post(
            "/interpretation/glossaries",
            headers=h,
            json={"source_language": "ja", "target_language": "vi", "jd_id": jd["id"], "count": 5},
        )
    ).json()
    terms = {t["term"] for t in g["terms"]}
    assert "要件定義" in terms and "仕様変更" in terms  # JD terms + ja→vi starter set
    sess = (
        await client.post(
            "/interpretation/sessions", headers=h, json={"glossary_id": g["id"], "count": 2}
        )
    ).json()
    assert len(sess["items"]) == 2 and sess["items"][0]["key_terms"]
    good = (
        "Do thay đổi đặc tả, ngày phát hành sẽ lùi một tuần. Vui lòng kiểm tra phạm vi ảnh hưởng."
    )
    a = (
        await client.post(
            f"/interpretation/sessions/{sess['id']}/items/0/attempts",
            headers=h,
            json={"text": good, "latency_ms": 1200, "duration_ms": 6000},
        )
    ).json()
    assert a["term_rate"] == 1.0 and a["latency"] == "fast" and a["accuracy"] >= 4
    weak = (
        await client.post(
            f"/interpretation/sessions/{sess['id']}/items/0/attempts",
            headers=h,
            json={"text": "Lùi lịch.", "latency_ms": 4200},
        )
    ).json()
    assert weak["term_rate"] == 0.0 and weak["latency"] == "slow" and weak["omissions"]
    stats = (await client.get("/interpretation/stats", headers=h)).json()
    assert stats["attempts"] == 2 and stats["term_rate"] == 0.5
    other = await auth(client, "ip1-other")
    assert (
        await client.get(f"/interpretation/sessions/{sess['id']}", headers=other)
    ).status_code == 404


# ------------------------------------------------------------------ CV doctor
def test_grounding_check():
    corpus = "Built a load balancer module in Spring Boot handling 5k RPS for payments"
    assert grounded("built a load balancer module in Spring Boot", corpus)
    assert not grounded("won the national hackathon gold medal", corpus)
    assert not grounded("Spring", corpus)  # too short to count as evidence


async def test_cv_doctor_keeps_only_grounded_suggestions(client):
    h = await auth(client, "cv1")
    qs = await make_question_set(client, h)
    await run_interview(client, h, qs["id"])
    cv = next(d for d in (await client.get("/documents", headers=h)).json() if d["kind"] == "cv")
    jd = next(d for d in (await client.get("/documents", headers=h)).json() if d["kind"] == "jd")
    r = (
        await client.post("/cv-doctor", headers=h, json={"cv_id": cv["id"], "jd_id": jd["id"]})
    ).json()
    sources = {s["source"] for s in r["suggestions"]}
    assert sources == {"interview", "cv"}
    assert r["dropped_ungrounded"] == 1  # the invented "hackathon" award
    assert all("hackathon" not in s["suggestion"].lower() for s in r["suggestions"])
    other = await auth(client, "cv1-other")
    assert (
        await client.post("/cv-doctor", headers=other, json={"cv_id": cv["id"]})
    ).status_code == 404


# ------------------------------------------------------------------ self-intro
def test_alignment_finds_missed_parts():
    en = get_language("en")
    out = align(
        "I build payment systems with Java and Spring Boot every day",
        "I build systems with Java every day",
        en,
    )
    assert 0.5 < out["coverage"] < 1 and out["missed"]
    ja = get_language("ja")
    assert align("決済システムを開発", "決済システムを開発", ja)["coverage"] == 1.0


async def test_self_intro_coach(client):
    h = await auth(client, "si1")
    cv = await upload(client, h, "cv", "Backend developer, 5 years Java Spring Boot payments")
    intro = (
        await client.post(
            "/self-intro",
            headers=h,
            json={"cv_id": cv["id"], "language": "ja", "duration_s": 60, "formality": "formal"},
        )
    ).json()
    script = intro["script"]["text"]
    assert script and intro["script"]["key_points"]
    half = script[: len(script) // 2]
    a = (
        await client.post(
            f"/self-intro/{intro['id']}/attempts",
            headers=h,
            json={"transcript": half, "duration_ms": 20000},
        )
    ).json()
    assert 0.3 < a["coverage"] < 0.8 and a["missed"] and a["feedback"]
    assert a["pace_per_min"] and a["pace_flag"] in ("slow", "ok", "fast")
    full = (
        await client.post(
            f"/self-intro/{intro['id']}/attempts",
            headers=h,
            json={"transcript": script, "duration_ms": 55000},
        )
    ).json()
    assert full["coverage"] == 1.0 and all(k["covered"] for k in full["key_points"])


# ------------------------------------------------------------------ orgs & mentors
async def test_org_roles_dashboard_and_mentor_review(client):
    admin, mentor, learner, outsider = [
        await auth(client, u) for u in ("o-admin", "o-mentor", "o-learner", "o-out")
    ]
    org = (await client.post("/orgs", headers=admin, json={"name": "Trung tâm Comtor HN"})).json()
    for hdr, name in ((mentor, "Cô Mai"), (learner, "Tzung")):
        r = await client.post(
            "/orgs/join", headers=hdr, json={"code": org["join_code"], "display_name": name}
        )
        assert r.status_code == 200
    await client.patch(
        f"/orgs/{org['id']}/members/o-mentor", headers=admin, json={"role": "mentor"}
    )
    assert (
        await client.patch(
            f"/orgs/{org['id']}/members/o-admin", headers=admin, json={"role": "learner"}
        )
    ).status_code == 409  # last admin
    assert (await client.get(f"/orgs/{org['id']}/dashboard", headers=learner)).status_code == 403
    assert (await client.get(f"/orgs/{org['id']}/dashboard", headers=outsider)).status_code == 404

    qs = await make_question_set(client, learner)
    iv = await run_interview(client, learner, qs["id"])
    dash = (await client.get(f"/orgs/{org['id']}/dashboard", headers=mentor)).json()
    me = next(m for m in dash["members"] if m["user_id"] == "o-learner")
    assert me["sessions"] == 1 and me["avg_score"] is not None and me["weakest"]
    assert "turns" not in str(dash)  # aggregates only

    req = (
        await client.post(
            f"/interviews/{iv['id']}/mentor-reviews",
            headers=learner,
            json={"org_id": org["id"], "note": "Em yếu phần system design"},
        )
    ).json()
    assert len(req["highlights"]) == 3 and req["highlights"][0]["turn_seqs"]
    assert (
        await client.post(
            f"/interviews/{iv['id']}/mentor-reviews", headers=outsider, json={"org_id": org["id"]}
        )
    ).status_code == 404
    assert (await client.get(f"/mentor-reviews/{req['id']}", headers=outsider)).status_code == 404
    queue = (
        await client.get(f"/orgs/{org['id']}/mentor-reviews?status=open", headers=mentor)
    ).json()
    assert [q["id"] for q in queue] == [req["id"]]
    view = (await client.get(f"/mentor-reviews/{req['id']}", headers=mentor)).json()
    assert view["turns"]  # transcript visible because the learner asked
    await client.post(f"/mentor-reviews/{req['id']}/claim", headers=mentor)
    await client.post(
        f"/mentor-reviews/{req['id']}/comments",
        headers=mentor,
        json={"text": "Nên nêu trade-off rõ hơn", "highlight_index": 0},
    )
    done = (
        await client.post(
            f"/mentor-reviews/{req['id']}/complete", headers=mentor, json={"summary": "Tiến bộ tốt"}
        )
    ).json()
    assert done["status"] == "done" and len(done["comments"]) == 2
    mine = (await client.get(f"/interviews/{iv['id']}/mentor-reviews", headers=learner)).json()
    assert mine[0]["comments"][0]["text"] == "Nên nêu trade-off rõ hơn"
