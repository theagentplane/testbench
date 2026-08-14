"""Live providers (behind the ``[live]`` extra).

Same ``LLMClient`` seam as the stub, so the MAS code path is identical whether it runs
offline or against real APIs. Imports are lazy so this module loads even without the SDKs.
Usage is normalized to the neutral ``Usage`` schema.
"""

from __future__ import annotations

from typing import Any

from chronicle import boundary

from .llm import LLMClient, Message, ModelResponse, Usage


class OpenAIClient(LLMClient):
    def __init__(self, model_default: str = "gpt-4o-mini") -> None:
        self._model_default = model_default
        self._client: Any = None

    def _lazy(self) -> Any:
        if self._client is None:
            from openai import OpenAI

            self._client = OpenAI()
        return self._client

    @boundary("openai.chat", kind="llm")  # type: ignore[untyped-decorator]
    def complete(
        self,
        model: str,
        messages: list[Message],
        *,
        max_output_tokens: int | None = None,
    ) -> ModelResponse:
        client = self._lazy()
        resp = client.chat.completions.create(
            model=model or self._model_default,
            messages=[{"role": m.role, "content": m.content} for m in messages],
            max_tokens=max_output_tokens,
        )
        u = resp.usage
        cached = getattr(getattr(u, "prompt_tokens_details", None), "cached_tokens", 0) or 0
        reasoning = (
            getattr(getattr(u, "completion_tokens_details", None), "reasoning_tokens", 0) or 0
        )
        usage = Usage(
            input_tokens=u.prompt_tokens,
            output_tokens=u.completion_tokens,
            cached_tokens=cached,
            reasoning_tokens=reasoning,
        )
        return ModelResponse(text=resp.choices[0].message.content or "", usage=usage, model=model)


class AnthropicClient(LLMClient):
    def __init__(self, model_default: str = "claude-haiku-4-5-20251001") -> None:
        self._model_default = model_default
        self._client: Any = None

    def _lazy(self) -> Any:
        if self._client is None:
            from anthropic import Anthropic

            self._client = Anthropic()
        return self._client

    @boundary("anthropic.chat", kind="llm")  # type: ignore[untyped-decorator]
    def complete(
        self,
        model: str,
        messages: list[Message],
        *,
        max_output_tokens: int | None = None,
    ) -> ModelResponse:
        client = self._lazy()
        system = "\n".join(m.content for m in messages if m.role == "system")
        turns = [
            {"role": m.role, "content": m.content} for m in messages if m.role != "system"
        ]
        resp = client.messages.create(
            model=model or self._model_default,
            system=system,
            messages=turns,
            max_tokens=max_output_tokens or 1024,
        )
        u = resp.usage
        usage = Usage(
            input_tokens=u.input_tokens,
            output_tokens=u.output_tokens,
            cached_tokens=getattr(u, "cache_read_input_tokens", 0) or 0,
        )
        text = "".join(block.text for block in resp.content if block.type == "text")
        return ModelResponse(text=text, usage=usage, model=model)
