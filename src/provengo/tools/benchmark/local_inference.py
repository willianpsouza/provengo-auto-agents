"""Local inference benchmark (§24). Measures TTFT, latency, tokens/sec at concurrency 1/2/4."""
from __future__ import annotations

import asyncio
import statistics
import time

from provengo.providers.base import ChatMessage, ChatRequest
from provengo.providers.llama import LlamaProvider
from provengo.settings import get_settings

PROMPT = "Explain idempotency in distributed systems in two sentences."


async def _one(provider: LlamaProvider, model: str) -> dict[str, float]:
    req = ChatRequest(model=model, messages=[ChatMessage(role="user", content=PROMPT)],
                      temperature=0.2, timeout_seconds=120)
    start = time.perf_counter()
    first_at = None
    chunks = 0
    async for _ in provider.stream(req):
        if first_at is None:
            first_at = time.perf_counter()
        chunks += 1
    end = time.perf_counter()
    ttft = ((first_at or end) - start) * 1000
    total = (end - start) * 1000
    tps = chunks / (end - (first_at or start)) if first_at and end > first_at else 0.0
    return {"ttft_ms": ttft, "total_ms": total, "tokens_per_sec": tps}


async def _level(provider: LlamaProvider, model: str, n: int) -> dict[str, float]:
    results = await asyncio.gather(*[_one(provider, model) for _ in range(n)])
    return {
        "concurrency": float(n),
        "avg_ttft_ms": statistics.mean(r["ttft_ms"] for r in results),
        "avg_total_ms": statistics.mean(r["total_ms"] for r in results),
        "avg_tokens_per_sec": statistics.mean(r["tokens_per_sec"] for r in results),
    }


async def main() -> None:
    s = get_settings()
    provider = LlamaProvider(s.ollama_base_url)
    model = s.llama_default_model
    print(f"# Local inference benchmark — model={model}")
    for n in (1, 2, 4):
        out = await _level(provider, model, n)
        print(f"concurrency={n}  ttft={out['avg_ttft_ms']:.0f}ms  "
              f"total={out['avg_total_ms']:.0f}ms  tps={out['avg_tokens_per_sec']:.1f}")


if __name__ == "__main__":
    asyncio.run(main())
