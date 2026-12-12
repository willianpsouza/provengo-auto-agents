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
GO = os.environ.get("GO_PATH") or shutil.which("go") or ""
# Host path that maps to the container's /app/workspaces (bind mount).
WORKSPACES = os.path.abspath(os.environ.get("AGENT_BRIDGE_WORKSPACES", "./workspaces"))
# Build/test tools allowed through /sandbox (no arbitrary host exec).
_SANDBOX_BINARIES = {"go", "gofmt"}


def _ws_dir(name: str) -> str:
    p = os.path.abspath(os.path.join(WORKSPACES, name or ""))
    if not (p == WORKSPACES or p.startswith(WORKSPACES + os.sep)):
        raise ValueError("workspace escapes root")
    os.makedirs(p, exist_ok=True)
    return p


def _run_codex(prompt: str, model: str | None, timeout: int,
               workspace: str | None = None, write: bool = False) -> dict:
    args = [CODEX, "exec", "--json", "--skip-git-repo-check"]
    # workspace-write lets codex create/edit files in the task workspace (agent codegen).
    args += ["--sandbox", "workspace-write" if write else "read-only"]
    if model:
        args += ["--model", model]
    args.append(prompt)
    tmp = None
    if workspace:
        cwd = _ws_dir(workspace)
    else:
        tmp = tempfile.TemporaryDirectory()
        cwd = tmp.name
    try:
        proc = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    finally:
        if tmp:
            tmp.cleanup()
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


def _run_sandbox(argv: list, workspace: str, timeout: int) -> dict:
    if not argv or argv[0] not in _SANDBOX_BINARIES:
        return {"ok": False, "error": "binary not allowed", "exit_code": -1,
                "stdout": "", "stderr": ""}
    binary = GO if argv[0] in ("go", "gofmt") else argv[0]
    cwd = _ws_dir(workspace)
    env = dict(os.environ, GOFLAGS="-mod=mod", GOCACHE=os.path.join(cwd, ".gocache"))
    try:
        proc = subprocess.run([binary, *argv[1:]], cwd=cwd, env=env,
                              capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "timeout", "exit_code": -1, "stdout": "", "stderr": ""}
    return {"ok": proc.returncode == 0, "exit_code": proc.returncode,
            "stdout": proc.stdout[-16000:], "stderr": proc.stderr[-16000:]}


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
                "codex": bool(CODEX), "claude": bool(CLAUDE), "go": bool(GO)}})
        else:
            self._send(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        if self.path not in ("/run", "/sandbox"):
            return self._send(404, {"ok": False, "error": "not found"})
        if not self._authed():
            return self._send(401, {"ok": False, "error": "bad or missing X-Bridge-Token"})
        length = int(self.headers.get("Content-Length", "0"))
        try:
            req = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return self._send(400, {"ok": False, "error": "invalid json"})

        if self.path == "/sandbox":
            if not GO:
                return self._send(503, {"ok": False, "error": "go toolchain not found"})
            try:
                out = _run_sandbox(req.get("argv", []), req.get("workspace", ""),
                                   int(req.get("timeout", 300)))
            except ValueError as exc:
                return self._send(400, {"ok": False, "error": str(exc)})
            return self._send(200, out)

        runtime = req.get("runtime")
        prompt = req.get("prompt", "")
        model = req.get("model")
        timeout = int(req.get("timeout", 300))
        workspace = req.get("workspace")
        write = bool(req.get("write", False))
        try:
            if runtime == "codex":
                if not CODEX:
                    return self._send(503, {"ok": False, "error": "codex CLI not found"})
                out = _run_codex(prompt, model, timeout, workspace=workspace, write=write)
            elif runtime == "claude":
                if not CLAUDE:
                    return self._send(503, {"ok": False, "error": "claude CLI not found"})
                out = _run_claude(prompt, model, timeout)
            else:
                return self._send(400, {"ok": False, "error": f"unknown runtime: {runtime}"})
        except subprocess.TimeoutExpired:
            return self._send(504, {"ok": False, "error": "runtime timeout"})
        except ValueError as exc:
            return self._send(400, {"ok": False, "error": str(exc)})
        self._send(200, {"ok": out["exit_code"] == 0, "runtime": runtime, **out})


def main() -> None:
    if not TOKEN:
        raise SystemExit("set AGENT_BRIDGE_TOKEN before starting the bridge")
    print(f"agent-bridge on :{PORT}  codex={'yes' if CODEX else 'no'} "
          f"claude={'yes' if CLAUDE else 'no'}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
