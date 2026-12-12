"""Cooperative execution cancellation (§13).

A run cannot be force-killed mid-LLM-call safely, so cancellation is cooperative: a cancel
request flips a per-execution flag, and orchestration nodes check it at entry and short-circuit
to CANCELLED instead of starting the next unit of work. Process-local (one API process);
the flag also survives as the persisted CANCELLED status.
"""
from __future__ import annotations

import asyncio

_cancelled: dict[str, asyncio.Event] = {}


def register(execution_id: str) -> asyncio.Event:
    """Register a running execution so it can be cancelled; idempotent."""
    ev = _cancelled.get(execution_id)
    if ev is None:
        ev = asyncio.Event()
        _cancelled[execution_id] = ev
    return ev


def request_cancel(execution_id: str) -> bool:
    """Request cancellation. Returns True if the execution was known (registered)."""
    ev = _cancelled.get(execution_id)
    if ev is None:
        return False
    ev.set()
    return True


def is_cancelled(execution_id: str) -> bool:
    ev = _cancelled.get(execution_id)
    return bool(ev and ev.is_set())


def clear(execution_id: str) -> None:
    """Drop the flag once a run has finished, so the registry does not grow unbounded."""
    _cancelled.pop(execution_id, None)
