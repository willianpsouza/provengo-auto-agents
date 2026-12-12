"""Integration: real local Llama via host Ollama. Skips if endpoint unreachable."""
import httpx
import pytest

from provengo.providers.llama import LlamaProvider
from provengo.settings import get_settings


def _reachable(url: str) -> bool:
    try:
        httpx.get(f"{url}/api/tags", timeout=5)
        return True
    except Exception:
        return False


@pytest.mark.asyncio
async def test_llama_health_and_models():
    s = get_settings()
    if not _reachable(s.ollama_base_url):
        pytest.skip(f"ollama not reachable at {s.ollama_base_url}")
    p = LlamaProvider(s.ollama_base_url)
    h = await p.health()
    assert h.healthy
    models = await p.list_models()
    assert len(models) > 0
