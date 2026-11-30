from app.domains.registry import get_domain
from app.interviewers.personas import recommend_persona
from app.interviewers.styles import STYLES, get_style, question_count, question_mix
from app.llm.fake import FakeLLM
from app.modules.interviews.engine import EngineState, InterviewEngine, QuestionSnapshot
from tests.conftest import COMTOR_JD, CV_TEXT, JD_TEXT, auth, sse_events, upload

FRONTEND_JD = "Frontend Engineer (Vue)\nRequired: Vue, TypeScript, CSS. 3 years."


# ------------------------------------------------------------------ meta / selection
async def test_meta_lists_interviewers_and_styles(client):
    it = (await client.get("/meta/interviewers?domain=it&language=vi")).json()
    keys = {p["key"] for p in it}
    assert {"backend_architect", "frontend_lead", "hr_talent"} <= keys
    assert next(p for p in it if p["key"] == "backend_architect")["title"] == "Kiến trúc sư Backend"

    jp = {
        p["key"] for p in (await client.get("/meta/interviewers?domain=comtor&language=ja")).json()
    }
    assert "jp_client_pm" in jp and "kr_client_pm" not in jp  # language-specific experts

    arch = next(p for p in it if p["key"] == "backend_architect")
    assert arch["appearance"]["avatar"]["eyewear"] == "square"  # face for the picker card
    styles = (await client.get("/meta/styles")).json()
    assert {s["key"] for s in styles} == set(STYLES)


def test_recommend_persona_from_jd_title():
    assert (
        recommend_persona("it", "vi", "Senior Backend Engineer", "senior").key
        == "backend_architect"
    )
    assert recommend_persona("it", "en", "Frontend Engineer (Vue)", "junior").key == "frontend_lead"
    assert recommend_persona("it", "en", "DevOps Engineer", None).key == "devops_sre"
    assert recommend_persona("comtor", "ko", "Korean communicator", None).key == "kr_client_pm"
    # Nothing matches → a technical expert, not HR.
    assert recommend_persona("it", "en", "Engineer", None).key != "hr_talent"


async def test_persona_must_fit_domain_and_language(client):
    h = await auth(client, "p1")
    jd = await upload(client, h, "jd", COMTOR_JD)
    r = await client.post(
        "/question-sets",
        headers=h,
        json={
            "jd_id": jd["id"],
            "domain": "comtor",
            "language": "vi",
            "secondary_language": "ja",
            "persona": "jp_client_pm",
        },
    )
    assert r.status_code == 422  # Tanaka-san interviews in Japanese only
    r = await client.post(
        "/question-sets",
        headers=h,
        json={"jd_id": jd["id"], "domain": "it", "language": "en", "persona": "jp_client_pm"},
    )
    assert r.status_code == 422
    r = await client.post(
        "/question-sets", headers=h, json={"jd_id": jd["id"], "domain": "it", "style": "nope"}
    )
    assert r.status_code == 422


async def test_auto_persona_and_default_style(client):
    h = await auth(client, "p2")
    jd = await upload(client, h, "jd", FRONTEND_JD)
    qs = (await client.post("/question-sets", headers=h, json={"jd_id": jd["id"]})).json()
    assert qs["persona"] == "frontend_lead" and qs["style"] == "standard"


# ------------------------------------------------------------------ styles shape questions
def test_question_count_and_mix_follow_style():
    assert question_count(8, get_style("rapid_fire")) == 14
    assert question_count(8, get_style("case_study")) == 4
    assert question_count(3, get_style("case_study")) == 3  # floor
    pack = get_domain("it")
    mix = question_mix(pack.question_mix, {}, get_style("behavioral"))
    assert mix["behavioral"] + mix["experience"] > 0.8
    assert abs(sum(mix.values()) - 1) < 0.01


async def test_behavioral_style_generates_behavioral_questions(client):
    h = await auth(client, "p3")
    cv = await upload(client, h, "cv", CV_TEXT)
    qs = (
        await client.post(
            "/question-sets",
            headers=h,
            json={
                "cv_id": cv["id"],
                "style": "behavioral",
                "persona": "engineering_manager",
                "question_count": 6,
            },
        )
    ).json()
    types = [q["type"] for q in qs["questions"]]
    assert sum(t in ("behavioral", "experience") for t in types) >= 5


# ------------------------------------------------------------------ styles drive the engine
def _state(style: str, n: int = 2, persona: str = "backend_architect") -> EngineState:
    return EngineState(
        interview_id="i",
        domain="it",
        language="en",
        persona=persona,
        style=style,
        questions=[
            QuestionSnapshot(
                id=f"q{i}",
                type="technical",
                competency="technical_fundamentals",
                text=f"Q{i}?",
                follow_ups=["Example?"],
            )
            for i in range(n)
        ],
    )


MEDIUM = " ".join(["detail"] * 40)  # ≥12 words (fake wouldn't probe) but < long threshold
LONG = " ".join(["detail"] * 130)


async def test_rapid_fire_never_follows_up():
    eng, st = InterviewEngine(FakeLLM()), _state("rapid_fire")
    eng.start(st)
    out = await eng.on_answer(st, "short")
    assert not out.utterances[0].is_follow_up
    assert out.utterances[-1].question_id == "q1"


async def test_deep_dive_forces_a_probe_unless_answer_is_long():
    eng, st = InterviewEngine(FakeLLM()), _state("deep_dive")
    eng.start(st)
    out = await eng.on_answer(st, MEDIUM)  # LLM says "next", style floor forces a probe
    assert out.utterances[0].is_follow_up and out.utterances[0].text == "Example?"
    out = await eng.on_answer(st, MEDIUM)  # floor (1) met → moves on
    assert out.utterances[-1].question_id == "q1"
    out = await eng.on_answer(st, LONG)  # very long answer → no forced probe
    assert out.done


async def test_supportive_gives_hints_standard_does_not():
    eng = InterviewEngine(FakeLLM())
    st = _state("supportive")
    eng.start(st)
    out = await eng.on_answer(st, "Sorry, I don't know")
    assert out.utterances[0].is_follow_up and out.utterances[0].text.startswith("Hint")

    st2 = _state("standard")
    eng.start(st2)
    out2 = await eng.on_answer(st2, "Sorry, I don't know")
    assert not out2.utterances[0].text.startswith("Hint")


async def test_stress_style_drops_acknowledgements_and_frames_session():
    eng, st = InterviewEngine(FakeLLM()), _state("stress", n=2)
    greeting = eng.start(st).utterances[0].text
    assert "Hoàng Minh" in greeting and "push back" in greeting
    await eng.on_answer(st, MEDIUM)  # forced probe
    out = await eng.on_answer(st, MEDIUM)  # moves on
    assert all(u.text != "Thank you." for u in out.utterances)


async def test_interview_can_override_persona_and_style(client):
    h = await auth(client, "p4")
    cv = await upload(client, h, "cv", CV_TEXT)
    jd = await upload(client, h, "jd", JD_TEXT)
    qs = (
        await client.post(
            "/question-sets",
            headers=h,
            json={"cv_id": cv["id"], "jd_id": jd["id"], "language": "vi", "style": "standard"},
        )
    ).json()
    iv = (
        await client.post(
            "/interviews",
            headers=h,
            json={"question_set_id": qs["id"], "persona": "hr_talent", "style": "supportive"},
        )
    ).json()
    assert (iv["persona"], iv["style"]) == ("hr_talent", "supportive")
    r = await client.post(f"/interviews/{iv['id']}/start", headers=h)
    greeting = [d for e, d in sse_events(r.text) if e == "turn"][0]["text"]
    assert "Thu Hà" in greeting and "gợi ý" in greeting
    bad = await client.post(
        "/interviews", headers=h, json={"question_set_id": qs["id"], "persona": "jp_client_pm"}
    )
    assert bad.status_code == 422
