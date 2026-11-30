"""STT / TTS selection per interview language for the realtime agent.

Provider choice is config, not code: map each language to the vendor that performs best
for it (accuracy on accented / code-switched speech, e.g. Vietnamese mixed with English
tech terms). Verify each vendor's current language list and plugin signature against
the livekit-plugins version you pin — they evolve quickly.
"""

import os

from app.i18n.languages import Language

# e.g. REALTIME_STT_JA=azure  REALTIME_TTS_VI=google
DEFAULT_PROVIDER = os.environ.get("REALTIME_SPEECH_PROVIDER", "google")


def _provider(kind: str, lang: Language) -> str:
    return os.environ.get(f"REALTIME_{kind}_{lang.code.upper()}", DEFAULT_PROVIDER)


def build_stt(lang: Language):
    provider = _provider("STT", lang)
    if provider == "google":
        from livekit.plugins import google

        return google.STT(languages=[lang.bcp47], interim_results=True)
    if provider == "azure":
        from livekit.plugins import azure

        return azure.STT(language=lang.bcp47)
    if provider == "deepgram":
        from livekit.plugins import deepgram

        return deepgram.STT(language=lang.code)
    raise ValueError(f"Unknown STT provider {provider}")


def build_tts(lang: Language, gender: str = "female", rate: float = 1.0):
    """Voice is picked per (provider, gender) from `Language.tts_voices`, e.g.
    {"google:male": "vi-VN-Neural2-D"}. `rate` is the style's speaking-rate hint — pass it
    to the provider's speed/rate option if your plugin version exposes one."""
    provider = _provider("TTS", lang)
    voice = lang.tts_voices.get(f"{provider}:{gender}") or lang.tts_voices.get(provider)
    if provider == "google":
        from livekit.plugins import google

        return (
            google.TTS(language=lang.bcp47, voice_name=voice)
            if voice
            else google.TTS(language=lang.bcp47)
        )
    if provider == "azure":
        from livekit.plugins import azure

        return (
            azure.TTS(language=lang.bcp47, voice=voice) if voice else azure.TTS(language=lang.bcp47)
        )
    raise ValueError(f"Unknown TTS provider {provider}")
