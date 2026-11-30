from app.domains.base import DEFAULT_RUBRIC, Competency, DomainPack, QuestionType

# Comtor (communicator / IT interpreter): bridges a client team (often Japanese) and a
# Vietnamese dev team. Interviews are bilingual: `language` is the client language the
# interviewer uses, `secondary_language` is the team language the candidate interprets to.
COMTOR_PACK = DomainPack(
    key="comtor",
    name="IT Communicator (Comtor) / Interpreter",
    version="comtor-2026.11",
    competencies=(
        Competency(
            "language_proficiency",
            "Foreign-language proficiency",
            "Grammar, vocabulary, keigo/register, pronunciation, listening.",
            1.5,
        ),
        Competency(
            "interpretation_accuracy",
            "Interpretation accuracy",
            "Meaning preserved, nothing dropped or invented, natural target phrasing.",
            1.5,
        ),
        Competency(
            "it_terminology",
            "IT & project terminology",
            "Correct terms for specs, bugs, testing, deployment, estimation.",
            1.2,
        ),
        Competency(
            "business_communication",
            "Business communication",
            "Meetings, emails, reporting (報連相), politeness and tact.",
            1.0,
        ),
        Competency(
            "bridging",
            "Bridging & coordination",
            "Clarifying ambiguity, managing expectations, escalation between sides.",
            1.0,
        ),
        Competency(
            "cultural_awareness",
            "Cultural awareness",
            "Understanding client work culture and smoothing misunderstandings.",
            0.8,
        ),
    ),
    question_types=(
        QuestionType("self_introduction", "Self-introduction in the client language."),
        QuestionType(
            "interpretation",
            "Interviewer speaks a passage; candidate interprets it into the secondary language.",
            bilingual=True,
        ),
        QuestionType("translation_terms", "Explain / translate a set of IT terms in context."),
        QuestionType("situational", "Role-play: client complaint, spec change, delay report."),
        QuestionType("business_email", "Verbally draft a short business email / report."),
        QuestionType("behavioral", "Past experience bridging teams, handling conflict."),
    ),
    interviewer_persona=(
        "You are a project manager from the client side, interviewing a communicator for an "
        "offshore development team. You speak naturally and politely at business level, "
        "and you test both language skill and the candidate's ability to bridge two teams."
    ),
    question_guidelines=(
        "Include at least two interpretation passages (2-4 sentences each, realistic project "
        "content: spec change, bug report, schedule). Put the source passage in "
        "extra.source_text and the language pair in extra.source_lang/extra.target_lang. "
        "Include IT terminology the JD's projects likely use. Scale register and speed "
        "to the target level (e.g. JLPT N3→N1, TOPIK, HSK)."
    ),
    rubric=DEFAULT_RUBRIC,
    question_mix={
        "self_introduction": 0.1,
        "interpretation": 0.3,
        "translation_terms": 0.15,
        "situational": 0.25,
        "business_email": 0.1,
        "behavioral": 0.1,
    },
    requires_secondary_language=True,
    levels=("entry", "junior", "middle", "senior", "lead"),
)
