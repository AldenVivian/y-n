"""Async client for the self-hosted vLLM OpenAI-compatible server.

Streaming is first-class: `stream_chat` yields content deltas as they arrive so the API can
proxy them over SSE. `complete` collects the full text (used by the proactive worker).
"""

from __future__ import annotations

import contextlib
import json
import logging
from collections.abc import AsyncIterator

import httpx

from app.core.config import settings
from app.inference.sampling import SamplingParams

log = logging.getLogger(__name__)

Message = dict[str, str]


class InferenceError(RuntimeError):
    """Raised when the inference endpoint errors or returns an unusable response."""


class InferenceClient:
    def __init__(self) -> None:
        headers = {"Accept": "application/json"}
        if settings.inference_api_key:
            headers["Authorization"] = f"Bearer {settings.inference_api_key}"
        # base_url must end with "/" and request paths must be relative so "/v1" is preserved.
        base = settings.inference_base_url.rstrip("/") + "/"
        self._client = httpx.AsyncClient(
            base_url=base, headers=headers, timeout=settings.inference_timeout_s
        )

    async def __aenter__(self) -> InferenceClient:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._client.aclose()

    def _payload(
        self,
        messages: list[Message],
        model: str | None,
        sampling: SamplingParams | None,
        stream: bool,
    ) -> dict:
        sp = sampling or SamplingParams()
        return {
            "model": model or settings.inference_model,
            "messages": messages,
            "stream": stream,
            **sp.to_payload(),
        }

    async def stream_chat(
        self,
        messages: list[Message],
        *,
        model: str | None = None,
        sampling: SamplingParams | None = None,
    ) -> AsyncIterator[str]:
        """Yield assistant content deltas. Raises InferenceError on HTTP/parse failure."""
        payload = self._payload(messages, model, sampling, stream=True)
        async with self._client.stream("POST", "chat/completions", json=payload) as resp:
            if resp.status_code >= 400:
                body = (await resp.aread()).decode("utf-8", "replace")[:500]
                raise InferenceError(f"inference {resp.status_code}: {body}")
            async for line in resp.aiter_lines():
                if not line or not line.startswith("data:"):
                    continue
                data = line[len("data:") :].strip()
                if data == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                    delta = chunk["choices"][0]["delta"].get("content")
                except (json.JSONDecodeError, KeyError, IndexError):
                    continue
                if delta:
                    yield delta

    async def complete(
        self,
        messages: list[Message],
        *,
        model: str | None = None,
        sampling: SamplingParams | None = None,
    ) -> str:
        """Non-streaming convenience: collect the full assistant message."""
        parts = [tok async for tok in self.stream_chat(messages, model=model, sampling=sampling)]
        text = "".join(parts).strip()
        if not text:
            raise InferenceError("inference returned empty completion")
        return text


@contextlib.asynccontextmanager
async def inference_client() -> AsyncIterator[InferenceClient]:
    """Open a client for the duration of a request/task (loop-safe for the worker)."""
    client = InferenceClient()
    try:
        yield client
    finally:
        await client.aclose()


async def stream_chat(
    messages: list[Message], *, model: str | None = None, sampling: SamplingParams | None = None
) -> AsyncIterator[str]:
    async with inference_client() as client:
        async for tok in client.stream_chat(messages, model=model, sampling=sampling):
            yield tok


async def complete(
    messages: list[Message], *, model: str | None = None, sampling: SamplingParams | None = None
) -> str:
    async with inference_client() as client:
        return await client.complete(messages, model=model, sampling=sampling)
