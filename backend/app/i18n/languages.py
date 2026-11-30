"""Supported interview languages.

Adding a language = adding one entry here (+ voice ids for your TTS vendor).
`speech_unit` matters for metrics: CJK languages are measured in characters/min,
space-delimited languages in words/min.
"""

from dataclasses import dataclass, field
from typing import Literal

from app.core.errors import Unprocessable


@dataclass(frozen=True)
class Language:
    code: str  # ISO 639-1, used everywhere in the API
    bcp47: str  # passed to STT / TTS
    name: str
    native_name: str
    speech_unit: Literal["word", "char"]
    # Comfortable interview pace; used to flag too-fast / too-slow speech.
    pace_range: tuple[int, int]
    filler_words: tuple[str, ...] = ()
    # Provider-specific voice ids — fill in for your TTS vendor.
    tts_voices: dict[str, str] = field(default_factory=dict)


LANGUAGES: dict[str, Language] = {
    lang.code: lang
    for lang in [
        Language(
            "vi",
            "vi-VN",
            "Vietnamese",
            "Tiếng Việt",
            "word",
            (110, 170),
            ("ờ", "ừm", "à", "kiểu", "kiểu như", "thì là", "nói chung là"),
        ),
        Language(
            "en",
            "en-US",
            "English",
            "English",
            "word",
            (110, 160),
            ("um", "uh", "like", "you know", "basically", "actually", "sort of"),
        ),
        Language(
            "ja",
            "ja-JP",
            "Japanese",
            "日本語",
            "char",
            (250, 350),
            ("えーと", "あの", "えー", "まあ", "なんか", "その"),
        ),
        Language(
            "zh",
            "zh-CN",
            "Chinese (Mandarin)",
            "中文",
            "char",
            (180, 260),
            ("那个", "就是", "然后", "嗯", "这个"),
        ),
        Language(
            "ko",
            "ko-KR",
            "Korean",
            "한국어",
            "word",
            (90, 140),
            ("음", "어", "그", "약간", "뭐랄까", "그러니까"),
        ),
    ]
}


def get_language(code: str) -> Language:
    try:
        return LANGUAGES[code]
    except KeyError as exc:
        raise Unprocessable(
            f"Unsupported language '{code}'. Supported: {', '.join(LANGUAGES)}"
        ) from exc
