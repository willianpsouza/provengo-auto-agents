"""Local Llama provider via native Ollama on host (§7, §24). Primary, local, free."""
from __future__ import annotations

import time
from collections.abc import AsyncIterator

import httpx

from provengo.providers.base import (
    BillingMode,
    Capabilities,
    ChatRequest,
    ChatResponse,
    ChatUsage,
    HealthStatus,
    ModelInfo,
    ModelProvider,
)


class LlamaProvider(ModelProvider):
    """OpenAI-incompatible native Ollama API client (/api/chat, /api/tags)."""

    billing_mode = BillingMode.LOCAL

    def __init__(self, base_url: str, provider_id: str = "llama") -> None:
        self.id = provider_id
        self.base_url = base_url.rstrip("/")

    async def health(self) -> HealthStatus:
        start = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                r = await client.get(f"{self.base_url}/api/tags")
                r.raise_for_status()
            latency = (time.perf_counter() - start) * 1000
            return HealthStatus(healthy=True, detail="ollama reachable", latency_ms=latency)
        except Exception as exc:  # noqa: BLE001
            return HealthStatus(healthy=False, detail=f"{type(exc).__name__}: {exc}")

    async def list_models(self) -> list[ModelInfo]:
        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.get(f"{self.base_url}/api/tags")
            r.raise_for_status()
            data = r.json()
        models: list[ModelInfo] = []
        for m in data.get("models", []):
            ctx = (m.get("details") or {}).get("context_length")
            models.append(
                ModelInfo(
                    id=m["name"],
                    context_tokens=ctx,
                    # Capability-aware: local tool-calling/schema not assumed (§9).
                    capabilities=Capabilities(streaming=True, structured_output=False),
                )
            )
        return models

    async def chat(self, request: ChatRequest) -> ChatResponse:
        start = time.perf_counter()
        payload = {
            "model": request.model,
            "messages": [m.model_dump() for m in request.messages],
            "stream": False,
            "options": {"temperature": request.temperature},
        }
        if request.json_schema is not None:
            payload["format"] = request.json_schema  # Ollama structured output
        if request.max_output_tokens:
            payload["options"]["num_predict"] = request.max_output_tokens  # type: ignore[index]
        async with httpx.AsyncClient(timeout=request.timeout_seconds) as client:
            r = await client.post(f"{self.base_url}/api/chat", json=payload)
            r.raise_for_status()
            data = r.json()
        latency = (time.perf_counter() - start) * 1000
        return ChatResponse(
            text=data.get("message", {}).get("content", ""),
            model=request.model,
            provider_id=self.id,
            usage=ChatUsage(
                prompt_tokens=data.get("prompt_eval_count"),
                completion_tokens=data.get("eval_count"),
                total_tokens=(data.get("prompt_eval_count") or 0) + (data.get("eval_count") or 0),
            ),
            latency_ms=latency,
        )

    async def stream(self, request: ChatRequest) -> AsyncIterator[str]:
        payload = {
            "model": request.model,
            "messages": [m.model_dump() for m in request.messages],
            "stream": True,
            "options": {"temperature": request.temperature},
        }
        async with httpx.AsyncClient(timeout=request.timeout_seconds) as client:
            async with client.stream("POST", f"{self.base_url}/api/chat", json=payload) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line.strip():
                        continue
                    import json

                    chunk = json.loads(line)
                    piece = chunk.get("message", {}).get("content", "")
                    if piece:
                        yield piece
