"""Default look of each interviewer expert, and demeanor per interview style."""

from app.appearance.schemas import AvatarSpec, Demeanor, InterviewerAppearance, Scene

_A = AvatarSpec

PERSONA_LOOKS: dict[str, tuple[AvatarSpec, Scene]] = {
    "backend_architect": (
        _A(
            skin_tone="medium",
            hair_style="side_part",
            hair_color="black",
            eyewear="square",
            outfit="blazer",
            outfit_color="navy",
        ),
        "modern_office",
    ),
    "frontend_lead": (
        _A(
            skin_tone="fair",
            hair_style="long_straight",
            hair_color="dark_brown",
            outfit="sweater",
            outfit_color="beige",
            accessory="earrings",
            age="young",
        ),
        "coworking",
    ),
    "devops_sre": (
        _A(
            skin_tone="tan",
            hair_style="buzz",
            hair_color="black",
            facial_hair="stubble",
            outfit="hoodie",
            outfit_color="charcoal",
            accessory="headset",
        ),
        "coworking",
    ),
    "startup_cto": (
        _A(
            skin_tone="medium",
            hair_style="short",
            hair_color="dark_brown",
            outfit="polo",
            outfit_color="green",
            age="young",
        ),
        "coworking",
    ),
    "engineering_manager": (
        _A(
            skin_tone="light",
            hair_style="bob",
            hair_color="brown",
            eyewear="round",
            outfit="blazer",
            outfit_color="burgundy",
        ),
        "meeting_room",
    ),
    "qa_lead": (
        _A(
            skin_tone="olive",
            hair_style="short",
            hair_color="black",
            outfit="shirt",
            outfit_color="white",
            accessory="lanyard",
        ),
        "modern_office",
    ),
    "data_ai_engineer": (
        _A(
            skin_tone="medium",
            hair_style="curly",
            hair_color="black",
            eyewear="round",
            facial_hair="beard",
            outfit="sweater",
            outfit_color="green",
        ),
        "home_office",
    ),
    "hr_talent": (
        _A(
            skin_tone="fair",
            hair_style="bun",
            hair_color="dark_brown",
            outfit="blazer",
            outfit_color="white",
            accessory="lanyard",
        ),
        "meeting_room",
    ),
    "jp_client_pm": (
        _A(
            skin_tone="light",
            hair_style="side_part",
            hair_color="gray",
            eyewear="square",
            outfit="suit",
            outfit_color="charcoal",
            age="senior",
        ),
        "japanese_office",
    ),
    "kr_client_pm": (
        _A(
            skin_tone="light",
            hair_style="short",
            hair_color="black",
            outfit="suit",
            outfit_color="navy",
        ),
        "modern_office",
    ),
    "brse_lead": (
        _A(
            skin_tone="fair",
            hair_style="ponytail",
            hair_color="black",
            outfit="shirt",
            outfit_color="light_blue",
            accessory="headset",
        ),
        "home_office",
    ),
}

STYLE_DEMEANOR: dict[str, Demeanor] = {
    "supportive": "warm",
    "standard": "neutral",
    "deep_dive": "neutral",
    "behavioral": "warm",
    "rapid_fire": "neutral",
    "stress": "serious",
    "case_study": "neutral",
    "live_coding": "neutral",
}


def persona_default(persona: str, style: str) -> InterviewerAppearance:
    avatar, scene = PERSONA_LOOKS.get(persona, (AvatarSpec(), "modern_office"))
    return InterviewerAppearance(
        avatar=avatar.model_copy(), background=scene, demeanor=STYLE_DEMEANOR.get(style, "neutral")
    )
