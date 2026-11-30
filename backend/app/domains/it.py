from app.domains.base import DEFAULT_RUBRIC, Competency, DomainPack, QuestionType

IT_PACK = DomainPack(
    key="it",
    name="Information Technology",
    version="it-2026.11",
    competencies=(
        Competency(
            "technical_fundamentals",
            "Technical fundamentals",
            "Language/framework knowledge, CS basics, correctness of concepts.",
            1.5,
        ),
        Competency(
            "system_design",
            "System design",
            "Architecture, scalability, data modelling, trade-offs.",
            1.2,
        ),
        Competency(
            "problem_solving",
            "Problem solving",
            "Breaking down problems, algorithms, debugging approach.",
            1.3,
        ),
        Competency(
            "engineering_practices",
            "Engineering practices",
            "Testing, code quality, CI/CD, security, observability.",
            1.0,
        ),
        Competency(
            "communication",
            "Communication",
            "Clarity, structure (STAR), explaining technical ideas to others.",
            0.8,
        ),
        Competency(
            "collaboration",
            "Collaboration & ownership",
            "Teamwork, conflict handling, ownership, agile practice.",
            0.8,
        ),
    ),
    question_types=(
        QuestionType("technical", "Concept or hands-on question about a required skill."),
        QuestionType("system_design", "Design or architecture discussion scaled to level."),
        QuestionType("problem_solving", "Verbal algorithm / debugging walk-through."),
        QuestionType("experience", "Deep-dive into a project listed in the CV."),
        QuestionType("behavioral", "STAR-style situational question."),
        QuestionType(
            "coding",
            "Live coding: implement one function in the editor; put extra.language, "
            "extra.function_name, extra.starter_code and 2-5 extra.tests "
            "[{args: [...], expected: ...}] so tests can run.",
        ),
    ),
    interviewer_persona=(
        "You are a senior engineer and hiring manager at a software company. You are "
        "friendly but rigorous: you probe for depth, ask for concrete examples, and push "
        "on trade-offs. You never give away answers during the interview."
    ),
    question_guidelines=(
        "Prioritise skills that the JD marks as required and the CV claims, then JD skills "
        "the CV lacks (to expose gaps). Scale difficulty to the target level: fresher=1-2, "
        "junior=2-3, middle=3-4, senior/lead=4-5. Reference real CV projects in experience "
        "questions. System design only for middle and above."
    ),
    rubric=DEFAULT_RUBRIC,
    question_mix={
        "technical": 0.35,
        "experience": 0.2,
        "problem_solving": 0.15,
        "system_design": 0.15,
        "behavioral": 0.15,
    },
)
