#!/usr/bin/env python3
"""Host-side agent-runtime bridge (§10).

Runs on the HOST (stdlib only, Python 3.9 OK), where the subscription CLIs (codex, claude)
and their auth live. The containerized platform calls this over HTTP via
host.docker.internal. Credentials never enter the container and are never exposed to agents.

Security:
- Requires a shared secret header X-Bridge-Token (set AGENT_BRIDGE_TOKEN in env + .env).
- Binds 0.0.0.0 because Docker Desktop reaches the host via a gateway, not loopback; the
  token gates every request. Keep the port off untrusted networks (local dev only).

Protocol:
  GET  /health                      -> {"ok":true,"runtimes":{"codex":bool,"claude":bool}}
  POST /run  {runtime,prompt,model?,timeout?} -> {"ok","text","usage","session_id","runtime"}

Usage:
  AGENT_BRIDGE_TOKEN=secret python3 scripts/agent_bridge.py   # default port 8765
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("AGENT_BRIDGE_PORT", "8765"))
TOKEN = os.environ.get("AGENT_BRIDGE_TOKEN", "")
CODEX = os.environ.get("CODEX_CLI_PATH") or shutil.which("codex") or ""
CLAUDE = os.environ.get("CLAUDE_CLI_PATH") or shutil.which("claude") or ""


def _run_codex(prompt: str, model: str | None, timeout: int) -> dict:
    args = [CODEX, "exec", "--json", "--skip-git-repo-check"]
    if model:
        args += ["--model", model]
    args.append(prompt)
    with tempfile.TemporaryDirectory() as cwd:
        proc = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    text, session_id = "", None
    usage = {}
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("type") == "thread.started":
            session_id = ev.get("thread_id")
        elif ev.get("type") == "item.completed":
            item = ev.get("item", {})
            if item.get("type") == "agent_message":
                text = item.get("text", text)
        elif ev.get("type") == "turn.completed":
            u = ev.get("usage", {})
            usage = {"prompt_tokens": u.get("input_tokens"),
                     "completion_tokens": u.get("output_tokens"),
                     "total_tokens": (u.get("input_tokens") or 0) + (u.get("output_tokens") or 0)}
    return {"text": text or proc.stdout.strip()[-4000:], "usage": usage,
            "session_id": session_id, "exit_code": proc.returncode}


def _run_claude(prompt: str, model: str | None, timeout: int) -> dict:
    args = [CLAUDE, "-p", prompt, "--output-format", "json"]
    if model:
        args += ["--model", model]
    with tempfile.TemporaryDirectory() as cwd:
        proc = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    text, session_id, usage = proc.stdout.strip(), None, {}
    try:
        data = json.loads(proc.stdout)
        text = data.get("result", text)
        session_id = data.get("session_id")
        u = data.get("usage", {}) or {}
        usage = {"prompt_tokens": u.get("input_tokens"),
                 "completion_tokens": u.get("output_tokens"),
                 "total_tokens": (u.get("input_tokens") or 0) + (u.get("output_tokens") or 0)}
    except json.JSONDecodeError:
        pass
    return {"text": text, "usage": usage, "session_id": session_id,
            "exit_code": proc.returncode}


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, obj: dict) -> None:
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authed(self) -> bool:
        return bool(TOKEN) and self.headers.get("X-Bridge-Token") == TOKEN

    def log_message(self, *_a):  # quiet
        return

    def do_GET(self):
        if self.path == "/health":
            self._send(200, {"ok": True, "runtimes": {
                "codex": bool(CODEX), "claude": bool(CLAUDE)}})
        else:
            self._send(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        if self.path != "/run":
            return self._send(404, {"ok": False, "error": "not found"})
        if not self._authed():
            return self._send(401, {"ok": False, "error": "bad or missing X-Bridge-Token"})
        length = int(self.headers.get("Content-Length", "0"))
        try:
            req = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return self._send(400, {"ok": False, "error": "invalid json"})
        runtime = req.get("runtime")
        prompt = req.get("prompt", "")
        model = req.get("model")
        timeout = int(req.get("timeout", 300))
        try:
            if runtime == "codex":
                if not CODEX:
                    return self._send(503, {"ok": False, "error": "codex CLI not found"})
                out = _run_codex(prompt, model, timeout)
            elif runtime == "claude":
                if not CLAUDE:
                    return self._send(503, {"ok": False, "error": "claude CLI not found"})
                out = _run_claude(prompt, model, timeout)
            else:
                return self._send(400, {"ok": False, "error": f"unknown runtime: {runtime}"})
        except subprocess.TimeoutExpired:
            return self._send(504, {"ok": False, "error": "runtime timeout"})
        self._send(200, {"ok": out["exit_code"] == 0, "runtime": runtime, **out})


def main() -> None:
    if not TOKEN:
        raise SystemExit("set AGENT_BRIDGE_TOKEN before starting the bridge")
    print(f"agent-bridge on :{PORT}  codex={'yes' if CODEX else 'no'} "
          f"claude={'yes' if CLAUDE else 'no'}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
