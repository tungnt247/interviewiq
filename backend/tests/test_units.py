import pytest

from app.domains.registry import get_domain
from app.i18n.languages import get_language
from app.llm.base import LLMOutputError, parse_json_output
from app.llm.fake import FakeLLM
from app.modules.documents.extract import detect_language
from app.modules.evaluation.metrics import aggregate, communication_metrics, count_fillers
from app.modules.interviews.engine import EngineState, InterviewEngine, QuestionSnapshot
from app.modules.interviews.schemas import InterviewerMove
from app.modules.learning.service import compute_gaps


@pytest.mark.parametrize(
    "text,lang",
    [
        ("Kinh nghiệm phát triển phần mềm với Java và Spring Boot tại Hà Nội", "vi"),
        ("仕様変更により、リリース日を一週間延期します。よろしくお願いします。", "ja"),
        ("我们需要在下周之前完成系统设计和测试工作，谢谢大家", "zh"),
        ("안녕하세요 저는 백엔드 개발자입니다 잘 부탁드립니다", "ko"),
        ("Backend engineer with five years of experience", "en"),
    ],
)
def test_detect_language(text, lang):
    assert detect_language(text) == lang


def test_cjk_metrics_count_characters():
    ja = get_language("ja")
    m = communication_metrics([("えーと、仕様を確認します。", 3000)], 10, ja)
    assert m["unit"] == "char"
    assert m["filler_count"] == 1
    assert m["pace_per_min"] == round(m["avg_answer_length"] / 0.05)


def test_vi_fillers_are_whole_words():
    vi = get_language("vi")
    assert count_fillers("ờ thì là em làm kiểu như vậy", vi) == 3
    assert count_fillers("tôi ứng tuyển", vi) == 0


def test_aggregate_excludes_unassessed_competencies():
    pack = get_domain("it")
    comp, overall = aggregate(
        pack,
        [
            {"competency": "technical_fundamentals", "score": 5, "difficulty": 4},
            {"competency": "technical_fundamentals", "score": 1, "difficulty": 1},
            {"competency": "communication", "score": 3, "difficulty": 2},
        ],
    )
    assert comp["system_design"]["score"] is None
    assert comp["technical_fundamentals"]["score"] == 4.2  # difficulty-weighted
    assert 0 < overall < 100


def test_gaps_prioritise_missing_jd_skills():
    pack = get_domain("it")
    scores = {
        "technical_fundamentals": {"score": 3.6},
        "communication": {"score": 2.0},
        "collaboration": {"score": 4.5},
    }
    gaps = compute_gaps(pack, scores, "middle", missing_skills=["kafka"])
    keys = [g.competency for g in gaps]
    assert keys[0] == "technical_fundamentals" and gaps[0].jd_skills == ["kafka"]
    assert "communication" in keys and "collaboration" not in keys
    assert "system_design" not in keys  # never assessed, not implied by JD


def test_parse_json_output_tolerates_fences():
    out = parse_json_output('Here:\n```json\n{"action": "next"}\n```', InterviewerMove)
    assert out.action == "next"
    with pytest.raises(LLMOutputError):
        parse_json_output("not json", InterviewerMove)


def _state(n=2):
    return EngineState(
        interview_id="i",
        domain="it",
        language="en",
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


async def test_engine_caps_follow_ups():
    engine = InterviewEngine(FakeLLM())  # 'standard' style → 2
    st = _state()
    engine.start(st)
    a = await engine.on_answer(st, "short")
    b = await engine.on_answer(st, "short")
    c = await engine.on_answer(st, "short")  # cap reached → must move on
    assert a.utterances[0].is_follow_up and b.utterances[0].is_follow_up
    assert c.utterances[-1].question_id == "q1"
    assert st.follow_ups_used == 0


async def test_engine_survives_llm_failure():
    class Broken(FakeLLM):
        async def complete_json(self, **kw):
            raise TimeoutError

    engine = InterviewEngine(Broken())
    st = _state(1)
    engine.start(st)
    out = await engine.on_answer(st, "anything")
    assert out.done  # degraded to "next" instead of stalling the call
