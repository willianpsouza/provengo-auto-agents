"""Canonical project stacks (the house standard).

Defined from the real portfolio so generation is not ad-hoc: ProvengoManager, ProvengoONE and
ProvengoOnFlow all ship a Next.js 16 + React 19 frontend (TypeScript, Tailwind 4, zustand,
vitest) over a Go backend (go-chi), each built on node:24-alpine / golang:1.26-alpine.

A stack is data: the pipeline reads it to prompt the agents and to drive the build/test gate.
Adding a stack must not require engine changes.
"""
from __future__ import annotations

from typing import Any

# The house full-stack standard: Next.js (front) + Go/chi (back).
NEXTJS_GO: dict[str, Any] = {
    "name": "nextjs-go",
    "title": "Next.js 16 + Go (go-chi)",
    "backend": {
        "language": "Go",
        "router": "github.com/go-chi/chi/v5",
        "image": "golang:1.26-alpine",
        "dir": "backend",
        "build": ["go", "build", "./..."],
        "test": ["go", "test", "./...", "-count=1"],
        "tidy": ["go", "mod", "tidy"],
    },
    "frontend": {
        "framework": "Next.js 16 (App Router)",
        "react": "19",
        "language": "TypeScript",
        "css": "Tailwind CSS v4 (@tailwindcss/postcss)",
        "state": "zustand",
        "test_framework": "vitest",
        "image": "node:24-alpine",
        "dir": "frontend",
        "install": ["npm", "install", "--no-audit", "--no-fund"],
        "build": ["npm", "run", "build"],
        "test": ["npm", "run", "test"],
    },
}

STACKS: dict[str, dict[str, Any]] = {NEXTJS_GO["name"]: NEXTJS_GO}
DEFAULT_FULLSTACK = NEXTJS_GO["name"]


def get_stack(name: str | None) -> dict[str, Any]:
    return STACKS.get(name or DEFAULT_FULLSTACK, NEXTJS_GO)
