import asyncio
import logging
from typing import Any

from app.core.config import Settings
from app.llm.base import (
    ChatMessage,
    LLMOutputError,
    LLMResult,
    T,
    TextResult,
    Tier,
    json_instructions,
    parse_json_output,
)

log = logging.getLogger(__name__)


def _image_block(data: bytes) -> dict:
    import base64

    media = "image/png" if data[:8] == b"\x89PNG\r\n\x1a\n" else "image/jpeg"
    return {
        "type": "image",
        "source": {"type": "base64", "media_type": media, "data": base64.b64encode(data).decode()},
    }


class AnthropicLLM:
    """Claude via the official SDK. Model chosen by tier; one repair retry on bad JSON."""

    def __init__(self, settings: Settings) -> None:
        from anthropic import AsyncAnthropic  # optional dependency

        self._client = AsyncAnthropic(
            api_key=settings.anthropic_api_key,
            timeout=settings.llm_timeout_s,
            max_retries=settings.llm_max_retries,
        )
        self._models = {"fast": settings.llm_model_fast, "smart": settings.llm_model_smart}

    async def _call(
        self, model: str, system: str, messages: list[dict], max_tokens: int
    ) -> tuple[str, int]:
        resp = await self._client.messages.create(
            model=model, max_tokens=max_tokens, system=system, messages=messages
        )
        text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
        return text, resp.usage.input_tokens + resp.usage.output_tokens

    async def complete_json(
        self,
        *,
        task: str,
        system: str,
        prompt: str,
        schema: type[T],
        tier: Tier = "fast",
        context: dict[str, Any] | None = None,
        images: list[bytes] | None = None,
    ) -> LLMResult[T]:
        model = self._models[tier]
        text = {"type": "text", "text": f"{prompt}\n\n{json_instructions(schema)}"}
        content: list[dict] | str = (
            [*(_image_block(b) for b in images), text] if images else text["text"]
        )
        messages = [{"role": "user", "content": content}]
        text, tokens = await self._call(model, system, messages, max_tokens=4096)
        try:
            return LLMResult(parse_json_output(text, schema), model, tokens)
        except LLMOutputError as exc:
            log.warning("llm json repair", extra={"task": task})
            messages += [
                {"role": "assistant", "content": text},
                {
                    "role": "user",
                    "content": f"That was invalid: {exc}. Return only the corrected JSON.",
                },
            ]
            text, more = await self._call(model, system, messages, max_tokens=4096)
            return LLMResult(parse_json_output(text, schema), model, tokens + more)

    async def complete_text(
        self,
        *,
        task: str,
        system: str,
        messages: list[ChatMessage],
        tier: Tier = "fast",
        context: dict[str, Any] | None = None,
    ) -> TextResult:
        model = self._models[tier]
        payload = [{"role": m.role, "content": m.content} for m in messages] or [
            {"role": "user", "content": "(begin)"}
        ]
        text, tokens = await asyncio.wait_for(
            self._call(model, system, payload, max_tokens=600), timeout=30
        )
        return TextResult(text.strip(), model, tokens)
