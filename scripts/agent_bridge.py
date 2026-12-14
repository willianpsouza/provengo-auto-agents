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
DOCKER = os.environ.get("DOCKER_PATH") or shutil.which("docker") or ""
# Host path that maps to the container's /app/workspaces (bind mount).
WORKSPACES = os.path.abspath(os.environ.get("AGENT_BRIDGE_WORKSPACES", "./workspaces"))
# Root under which local projects may be registered/scanned/onboarded (confined).
PROJECTS_ROOT = os.path.abspath(
    os.environ.get("AGENT_BRIDGE_PROJECTS", os.path.expanduser("~/Programas")))
# Build/test tools allowed through /sandbox (no arbitrary host exec).
_SANDBOX_GO_BINARIES = {"go", "gofmt"}
# Node toolchain (frontend build/test). Matches the house standard (Next.js on node:24-alpine).
_SANDBOX_NODE_BINARIES = {"npm", "npx", "node"}
_SANDBOX_BINARIES = _SANDBOX_GO_BINARIES | _SANDBOX_NODE_BINARIES
# Container sandbox: run build/test in an ephemeral hardened container (no DinD in the app —
# the host bridge, which already has docker, orchestrates it). auto = container if docker present.
SANDBOX_GO_IMAGE = os.environ.get("SANDBOX_GO_IMAGE", "golang:1.26-alpine")
SANDBOX_NODE_IMAGE = os.environ.get("SANDBOX_NODE_IMAGE", "node:24-alpine")
SANDBOX_MODE = os.environ.get("SANDBOX_MODE", "auto")  # auto | host | container


def _sandbox_kind(argv0: str) -> str:
    return "node" if argv0 in _SANDBOX_NODE_BINARIES else "go"


def _node_needs_net(argv: list) -> bool:
    """Only dependency-fetching npm verbs reach the registry; build/test stay offline (deps are
    already in the workspace-mounted node_modules)."""
    return (len(argv) >= 2 and argv[0] == "npm"
            and argv[1] in {"ci", "install", "i", "update", "add"})
# Marker files that identify a project's language/build/test (scan, no LLM).
_MARKERS = ("go.mod", "package.json", "pyproject.toml", "requirements.txt", "Cargo.toml",
            "pom.xml", "build.gradle", "Makefile", "Dockerfile", "docker-compose.yml",
            "README.md", "README", ".git")


def _ws_dir(name: str) -> str:
    p = os.path.abspath(os.path.join(WORKSPACES, name or ""))
    if not (p == WORKSPACES or p.startswith(WORKSPACES + os.sep)):
        raise ValueError("workspace escapes root")
    os.makedirs(p, exist_ok=True)
    return p


def _proj_dir(name: str) -> str:
    """Resolve a project path confined to PROJECTS_ROOT (read-only use)."""
    p = os.path.abspath(os.path.join(PROJECTS_ROOT, name or ""))
    if not (p == PROJECTS_ROOT or p.startswith(PROJECTS_ROOT + os.sep)):
        raise ValueError("project escapes root")
    if not os.path.isdir(p):
        raise ValueError("project not found")
    return p


_SAFE_NAME_CHARS = set(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-")


def _scaffold_project(name: str, stack: str = "empty") -> dict:
    """Create a NEW project directory under PROJECTS_ROOT with a minimal skeleton.

    Confined to PROJECTS_ROOT, refuses unsafe names and existing directories, and only ever
    writes inside the newly created directory. git init is local (no network).
    """
    name = (name or "").strip()
    if not name or name in (".", "..") or not set(name) <= _SAFE_NAME_CHARS:
        raise ValueError("invalid name: use letters, digits, dot, dash, underscore only")
    dest = os.path.abspath(os.path.join(PROJECTS_ROOT, name))
    if not dest.startswith(PROJECTS_ROOT + os.sep):
        raise ValueError("project escapes root")
    if os.path.exists(dest):
        raise ValueError("already exists")
    stack = (stack or "empty").lower()
    os.makedirs(dest)
    created: list = []

    def _w(rel: str, content: str) -> None:
        full = os.path.join(dest, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(content)
        created.append(rel)

    _w("README.md", f"# {name}\n\nScaffolded by ProvengoAutoAgents.\n")
    _w(".gitignore",
       "node_modules/\n__pycache__/\n.venv/\ndist/\nbuild/\n.coverage\ncoverage.xml\n")
    slug = name.lower()
    if stack == "go":
        _w("go.mod", f"module {slug}\n\ngo 1.22\n")
        _w("main.go", 'package main\n\nimport "fmt"\n\nfunc main() {\n'
                      f'\tfmt.Println("hello from {name}")\n}}\n')
    elif stack == "python":
        _w("pyproject.toml", f'[project]\nname = "{slug}"\nversion = "0.1.0"\n'
                             'requires-python = ">=3.11"\n')
        _w(f"src/{slug}/__init__.py", '__version__ = "0.1.0"\n')
        _w("tests/test_smoke.py", "def test_smoke():\n    assert True\n")
    elif stack == "node":
        _w("package.json", json.dumps(
            {"name": slug, "version": "0.1.0", "private": True, "type": "module",
             "scripts": {"start": "node index.js"}}, indent=2) + "\n")
        _w("index.js", f'console.log("hello from {name}");\n')
    git_ok = False
    try:
        subprocess.run(["git", "init", "-q"], cwd=dest, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
        git_ok = True
    except Exception:  # noqa: BLE001 - git optional; scaffold still succeeds
        pass
    return {"name": name, "path": dest, "stack": stack, "created": created, "git_init": git_ok}


def _list_projects() -> list:
    if not os.path.isdir(PROJECTS_ROOT):
        return []
    out = []
    for name in sorted(os.listdir(PROJECTS_ROOT)):
        full = os.path.join(PROJECTS_ROOT, name)
        if os.path.isdir(full) and not name.startswith("."):
            markers = [m for m in _MARKERS if os.path.exists(os.path.join(full, m))]
            out.append({"name": name, "markers": markers})
    return out


def _scan_project(name: str) -> dict:
    """Shallow, deterministic signals (no LLM): markers + extension histogram."""
    root = _proj_dir(name)
    markers = {m: os.path.exists(os.path.join(root, m)) for m in _MARKERS}
    ext_counts: dict = {}
    top: list = []
    skip = {".git", "node_modules", ".venv", "venv", "dist", "build", "target", ".gocache"}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip]
        depth = dirpath[len(root):].count(os.sep)
        if depth == 0:
            top = sorted(dirnames)[:40]
        if depth > 3:
            dirnames[:] = []
            continue
        for f in filenames:
            ext = os.path.splitext(f)[1].lower()
            if ext:
                ext_counts[ext] = ext_counts.get(ext, 0) + 1
    top_exts = dict(sorted(ext_counts.items(), key=lambda kv: -kv[1])[:12])
    return {"name": name, "markers": markers, "top_dirs": top, "ext_counts": top_exts}


# Technology detection (deterministic; no LLM). Substring match over the compose file.
_TECH_KEYWORDS = {
    "postgres": "postgres", "postgresql": "postgres", "timescale": "postgres",
    "pgbouncer": "pgbouncer", "mysql": "mysql", "mariadb": "mariadb", "mongo": "mongodb",
    "redis": "redis", "valkey": "redis", "memcached": "memcached",
    "nginx": "nginx", "caddy": "caddy", "traefik": "traefik", "haproxy": "haproxy",
    "envoy": "envoy", "rabbitmq": "rabbitmq", "kafka": "kafka", "nats": "nats",
    "elasticsearch": "elasticsearch", "opensearch": "opensearch", "clickhouse": "clickhouse",
    "scylla": "scylladb", "cassandra": "cassandra", "minio": "minio", "ollama": "ollama",
    "prometheus": "prometheus", "grafana": "grafana", "keycloak": "keycloak",
}
_COMPOSE_FILES = ("docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml")


def _marker_techs(root: str) -> set:
    def m(f: str) -> bool:
        return os.path.exists(os.path.join(root, f))
    t = set()
    if m("go.mod"):
        t.add("go")
    if m("package.json"):
        t.add("node")
    if m("pyproject.toml") or m("requirements.txt"):
        t.add("python")
    if m("Cargo.toml"):
        t.add("rust")
    if m("pom.xml") or m("build.gradle"):
        t.add("java")
    if m("Dockerfile") or any(m(c) for c in _COMPOSE_FILES):
        t.add("docker")
    return t


def _compose_techs(root: str) -> set:
    techs: set = set()
    for fn in _COMPOSE_FILES:
        fp = os.path.join(root, fn)
        if not os.path.isfile(fp):
            continue
        try:
            with open(fp, errors="replace") as fh:
                text = fh.read().lower()
        except OSError:
            continue
        for kw, tech in _TECH_KEYWORDS.items():
            if kw in text:
                techs.add(tech)
    return techs


def _compose_status(root: str) -> dict:
    """Read-only `docker compose ps` for the project's own compose. Never starts/stops."""
    if not DOCKER or not any(os.path.isfile(os.path.join(root, c)) for c in _COMPOSE_FILES):
        return {"available": bool(DOCKER), "services": []}
    try:
        proc = subprocess.run([DOCKER, "compose", "ps", "--all", "--format", "json"],
                              cwd=root, capture_output=True, text=True, timeout=12)
    except (subprocess.TimeoutExpired, OSError):
        return {"available": True, "services": [], "error": "status query failed"}
    if proc.returncode != 0:
        return {"available": True, "services": []}
    out = proc.stdout.strip()
    rows: list = []
    if out.startswith("["):
        try:
            rows = json.loads(out)
        except json.JSONDecodeError:
            rows = []
    else:
        for line in out.splitlines():
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
    services = [{"name": r.get("Service") or r.get("Name"),
                 "state": (r.get("State") or "").lower(),
                 "status": r.get("Status"),
                 "image": r.get("Image")} for r in rows]
    return {"available": True, "services": services}


def _readme_summary(root: str, limit: int = 400) -> str:
    """First real prose of the README (skip headings, badges, HTML, rules)."""
    for fn in ("README.md", "README.MD", "Readme.md", "readme.md", "README", "README.txt"):
        fp = os.path.join(root, fn)
        if not os.path.isfile(fp):
            continue
        try:
            with open(fp, errors="replace") as fh:
                lines = fh.read().splitlines()
        except OSError:
            return ""
        out: list = []
        for ln in lines:
            s = ln.strip()
            if (not s or s.startswith(("#", "![", "[!", "---", "===", "<", "|", "```", "> "))
                    or s.startswith("- [")):
                continue
            out.append(s)
            if sum(len(x) for x in out) > limit:
                break
        return " ".join(out)[:limit]
    return ""


def _project_runtime(name: str) -> dict:
    """Technologies (static) + live compose status + README description. Read-only."""
    root = _proj_dir(name)
    techs = sorted(_marker_techs(root) | _compose_techs(root))
    st = _compose_status(root)
    running = any(s["state"] == "running" for s in st["services"])
    return {"name": name, "technologies": techs, "running": running,
            "docker_available": st.get("available", False), "services": st["services"],
            "readme": _readme_summary(root)}


def _virtue_artifact(name: str) -> dict:
    """Read an external virtue-tree.json artifact if the project has one. Read-only."""
    root = _proj_dir(name)
    for rel in ("docs/virtue-tree.json", "docs/virtue_tree.json", "virtue-tree.json",
                ".virtue/tree.json"):
        fp = os.path.join(root, rel)
        if os.path.isfile(fp):
            try:
                with open(fp, encoding="utf-8") as fh:
                    return {"present": True, "source": rel, "tree": json.load(fh)}
            except (OSError, ValueError) as exc:
                return {"present": False, "error": f"{type(exc).__name__}: {exc}"}
    return {"present": False}


def _run_codex(prompt: str, model: str | None, timeout: int,
               workspace: str | None = None, write: bool = False,
               project: str | None = None) -> dict:
    args = [CODEX, "exec", "--json", "--skip-git-repo-check"]
    # A project is investigated read-only; only task workspaces allow writes (codegen).
    effective_write = write and not project
    args += ["--sandbox", "workspace-write" if effective_write else "read-only"]
    if model:
        args += ["--model", model]
    args.append(prompt)
    tmp = None
    if project:
        cwd = _proj_dir(project)
    elif workspace:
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


def _run_claude(prompt: str, model: str | None, timeout: int,
                project: str | None = None) -> dict:
    args = [CLAUDE, "-p", prompt, "--output-format", "json"]
    if model:
        args += ["--model", model]
    tmp = None
    if project:
        cwd = _proj_dir(project)
    else:
        tmp = tempfile.TemporaryDirectory()
        cwd = tmp.name
    try:
        proc = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    finally:
        if tmp:
            tmp.cleanup()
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


def _go_modcache() -> str:
    """Host GOMODCACHE, mounted read-only so offline container builds resolve deps."""
    if not GO:
        return ""
    try:
        out = subprocess.run([GO, "env", "GOMODCACHE"], capture_output=True, text=True,
                             timeout=10).stdout.strip()
        return out if out and os.path.isdir(out) else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _go_sandbox_env(cwd: str, base: str) -> dict:
    """Go toolchain env for a sandbox run. `base` is where the toolchain writes (the host cwd, or
    /ws inside the container). Telemetry is off so Go never pollutes the clone with ~/.config/go
    files. `-mod=mod` is only forced OUTSIDE workspace mode: a project with a go.work is in
    workspace mode, where -mod=mod is rejected by the toolchain."""
    env = {"GOTELEMETRY": "off", "HOME": base,
           "GOCACHE": f"{base}/.gocache", "GOPATH": f"{base}/.gopath"}
    if not os.path.exists(os.path.join(cwd, "go.work")):
        env["GOFLAGS"] = "-mod=mod"
    return env


def _node_sandbox_env(base: str) -> dict:
    """Node/npm env for a sandbox run. Toolchain writes only under the mounted workspace (HOME
    and npm cache), telemetry/notifiers off so builds are deterministic and chatter-free."""
    return {"HOME": base, "npm_config_cache": f"{base}/.npmcache",
            "npm_config_update_notifier": "false", "npm_config_fund": "false",
            "npm_config_audit": "false", "CI": "true", "NEXT_TELEMETRY_DISABLED": "1"}


def _run_sandbox_container(argv: list, cwd: str, timeout: int, network: bool,
                          kind: str = "go") -> dict | None:
    """Run a build/test command in an ephemeral, hardened container. None -> host fallback.

    Hardening: network off unless a dependency fetch needs it (npm ci/install), read-only rootfs
    (writes only to the mounted workspace and a tmpfs /tmp), non-root (host uid), capped
    memory/cpus/pids, no privilege escalation, --rm.
    """
    uid, gid = os.getuid(), os.getgid()
    image = SANDBOX_NODE_IMAGE if kind == "node" else SANDBOX_GO_IMAGE
    env = _node_sandbox_env("/ws") if kind == "node" else _go_sandbox_env(cwd, "/ws")
    cmd = [DOCKER, "run", "--rm",
           "--network", ("bridge" if network else "none"),
           "--memory", ("2g" if kind == "node" else "1g"), "--cpus", "2",
           "--pids-limit", ("512" if kind == "node" else "256"),
           "--security-opt", "no-new-privileges",
           "--read-only", "--tmpfs", "/tmp:exec",
           "--user", f"{uid}:{gid}",
           "-v", f"{cwd}:/ws", "-w", "/ws"]
    for _k, _v in env.items():
        cmd += ["-e", f"{_k}={_v}"]
    if kind == "go":
        modcache = _go_modcache()
        if modcache and not network:
            cmd += ["-v", f"{modcache}:/go/pkg/mod:ro", "-e", "GOMODCACHE=/go/pkg/mod"]
    cmd += [image, *argv]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        return None  # docker not actually runnable -> caller falls back to host
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "timeout", "exit_code": -1, "stdout": "",
                "stderr": "", "mode": "container", "image": image}
    return {"ok": proc.returncode == 0, "exit_code": proc.returncode,
            "stdout": proc.stdout[-16000:], "stderr": proc.stderr[-16000:],
            "mode": "container", "image": image, "network": network}


def _run_sandbox(argv: list, workspace: str, timeout: int, network: bool = False) -> dict:
    if not argv or argv[0] not in _SANDBOX_BINARIES:
        return {"ok": False, "error": "binary not allowed", "exit_code": -1,
                "stdout": "", "stderr": ""}
    kind = _sandbox_kind(argv[0])
    # Node only reaches the registry for dependency installs; Go honors the caller's request
    # (host modcache serves offline builds otherwise).
    net = _node_needs_net(argv) if kind == "node" else network
    cwd = _ws_dir(workspace)
    use_container = SANDBOX_MODE == "container" or (SANDBOX_MODE == "auto" and bool(DOCKER))
    if use_container and DOCKER:
        res = _run_sandbox_container(argv, cwd, timeout, net, kind)
        if res is not None:
            return res
        if SANDBOX_MODE == "container":
            return {"ok": False, "error": "docker unavailable", "exit_code": -1,
                    "stdout": "", "stderr": "", "mode": "container"}
    # Host fallback (no docker). Node runs with the host toolchain; npm's own network applies.
    if kind == "go":
        binary = GO if argv[0] in ("go", "gofmt") else argv[0]
        env = dict(os.environ, **_go_sandbox_env(cwd, cwd))
    else:
        binary = shutil.which(argv[0]) or argv[0]
        env = dict(os.environ, **_node_sandbox_env(cwd))
    try:
        proc = subprocess.run([binary, *argv[1:]], cwd=cwd, env=env,
                              capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        return {"ok": False, "error": f"{argv[0]} toolchain not found on host", "exit_code": -1,
                "stdout": "", "stderr": "", "mode": "host"}
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "timeout", "exit_code": -1, "stdout": "", "stderr": "",
                "mode": "host"}
    return {"ok": proc.returncode == 0, "exit_code": proc.returncode,
            "stdout": proc.stdout[-16000:], "stderr": proc.stderr[-16000:], "mode": "host"}


def _git(cwd: str, *args: str, timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True,
                          timeout=timeout)


def _clone_project(project: str, workspace: str, branch: str) -> dict:
    """Clone a project (read source, confined to PROJECTS_ROOT) into a fresh workspace (confined to
    WORKSPACES) and check out a new branch. Offline local clone with --no-hardlinks so the agent's
    writes can never reach the real project's object store. The project dir is only ever read."""
    src = _proj_dir(project)
    if not os.path.isdir(os.path.join(src, ".git")):
        raise ValueError("project is not a git repository")
    dst = _ws_dir(workspace)  # confines + creates the (empty) dir
    if os.listdir(dst):
        raise ValueError("workspace already exists and is not empty")
    r = subprocess.run(["git", "clone", "--no-hardlinks", src, dst],
                       capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        raise ValueError(f"clone failed: {r.stderr[-400:]}")
    base_branch = _git(dst, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    base_sha = _git(dst, "rev-parse", "HEAD").stdout.strip()
    cr = _git(dst, "checkout", "-b", branch)
    if cr.returncode != 0:
        raise ValueError(f"branch create failed: {cr.stderr[-200:]}")
    return {"ok": True, "workspace": workspace, "branch": branch,
            "base_branch": base_branch, "base_sha": base_sha,
            "has_go_work": os.path.exists(os.path.join(dst, "go.work"))}


def _commit_diff(workspace: str, message: str, base_sha: str) -> dict:
    """Stage everything the agent changed in the workspace clone, commit it on the current branch
    (local identity, not the host's), and return the unified diff against the clone's base commit."""
    dst = _ws_dir(workspace)
    if not os.path.isdir(os.path.join(dst, ".git")):
        raise ValueError("workspace is not a git clone")
    # Exclude toolchain scratch so the diff shows only the agent's change, not Go cache/telemetry.
    _git(dst, "add", "-A", "--", ".", ":!.gocache", ":!.gopath", ":!.config")
    staged = _git(dst, "diff", "--cached", "--name-only").stdout.strip()
    changed = False
    if staged:
        cr = subprocess.run(
            ["git", "-C", dst, "-c", "user.name=PAA", "-c", "user.email=paa@local",
             "commit", "-q", "-m", message or "PAA proposed change"],
            capture_output=True, text=True, timeout=60)
        changed = cr.returncode == 0
    diff = _git(dst, "diff", base_sha, "HEAD", timeout=60).stdout if changed else ""
    files = (_git(dst, "diff", "--name-status", base_sha, "HEAD").stdout.splitlines()
             if changed else [])
    return {"ok": True, "changed": changed, "files": files, "diff": diff[:200000]}


def _land_branch(project: str, workspace: str, branch: str) -> dict:
    """B2 landing (explicit, human-triggered): fetch the proposed branch FROM the workspace clone
    INTO the real project repo as a local branch ref only. No push, no checkout, no merge, the
    working tree and current branch are untouched. Refuses to clobber an existing branch."""
    proj = _proj_dir(project)
    if not os.path.isdir(os.path.join(proj, ".git")):
        raise ValueError("project is not a git repository")
    ws = _ws_dir(workspace)
    if _git(proj, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}").returncode == 0:
        raise ValueError(f"branch {branch} already exists in the project repo")
    r = subprocess.run(["git", "-C", proj, "fetch", "--no-tags", ws, f"{branch}:{branch}"],
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise ValueError(f"land failed: {r.stderr[-400:]}")
    return {"ok": True, "branch": branch,
            "note": "local branch ref created; no push, working tree untouched"}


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
        elif self.path == "/projects":
            if not self._authed():
                return self._send(401, {"ok": False, "error": "bad or missing X-Bridge-Token"})
            self._send(200, {"ok": True, "root": PROJECTS_ROOT, "projects": _list_projects()})
        else:
            self._send(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        if self.path not in ("/run", "/sandbox", "/project/scan", "/project/runtime",
                             "/project/virtue-artifact", "/project/scaffold",
                             "/project/clone", "/workspace/commit-diff", "/project/land-branch"):
            return self._send(404, {"ok": False, "error": "not found"})
        if not self._authed():
            return self._send(401, {"ok": False, "error": "bad or missing X-Bridge-Token"})
        length = int(self.headers.get("Content-Length", "0"))
        try:
            req = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return self._send(400, {"ok": False, "error": "invalid json"})

        if self.path == "/sandbox":
            _a0 = (req.get("argv") or [""])[0]
            if _a0 in _SANDBOX_GO_BINARIES and not GO:
                return self._send(503, {"ok": False, "error": "go toolchain not found"})
            try:
                out = _run_sandbox(req.get("argv", []), req.get("workspace", ""),
                                   int(req.get("timeout", 300)),
                                   network=bool(req.get("network", False)))
            except ValueError as exc:
                return self._send(400, {"ok": False, "error": str(exc)})
            return self._send(200, out)

        if self.path == "/project/scan":
            try:
                out = _scan_project(req.get("project", ""))
            except ValueError as exc:
                return self._send(400, {"ok": False, "error": str(exc)})
            return self._send(200, {"ok": True, **out})

        if self.path == "/project/runtime":
            try:
                out = _project_runtime(req.get("project", ""))
            except ValueError as exc:
                return self._send(400, {"ok": False, "error": str(exc)})
            return self._send(200, {"ok": True, **out})

        if self.path == "/project/virtue-artifact":
            try:
                out = _virtue_artifact(req.get("project", ""))
            except ValueError as exc:
                return self._send(400, {"ok": False, "error": str(exc)})
            return self._send(200, {"ok": True, **out})

        if self.path == "/project/scaffold":
            try:
                out = _scaffold_project(req.get("name", ""), req.get("stack", "empty"))
            except ValueError as exc:
                return self._send(400, {"ok": False, "error": str(exc)})
            except OSError as exc:
                return self._send(500, {"ok": False, "error": str(exc)})
            return self._send(201, {"ok": True, **out})

        if self.path == "/project/clone":
            try:
                out = _clone_project(req.get("project", ""), req.get("workspace", ""),
                                     req.get("branch", ""))
            except ValueError as exc:
                return self._send(400, {"ok": False, "error": str(exc)})
            except subprocess.TimeoutExpired:
                return self._send(504, {"ok": False, "error": "clone timeout"})
            return self._send(200, out)

        if self.path == "/workspace/commit-diff":
            try:
                out = _commit_diff(req.get("workspace", ""), req.get("message", ""),
                                   req.get("base_sha", ""))
            except ValueError as exc:
                return self._send(400, {"ok": False, "error": str(exc)})
            return self._send(200, out)

        if self.path == "/project/land-branch":
            try:
                out = _land_branch(req.get("project", ""), req.get("workspace", ""),
                                   req.get("branch", ""))
            except ValueError as exc:
                return self._send(400, {"ok": False, "error": str(exc)})
            except subprocess.TimeoutExpired:
                return self._send(504, {"ok": False, "error": "land timeout"})
            return self._send(200, out)

        runtime = req.get("runtime")
        prompt = req.get("prompt", "")
        model = req.get("model")
        timeout = int(req.get("timeout", 300))
        workspace = req.get("workspace")
        write = bool(req.get("write", False))
        project = req.get("project")
        try:
            if runtime == "codex":
                if not CODEX:
                    return self._send(503, {"ok": False, "error": "codex CLI not found"})
                out = _run_codex(prompt, model, timeout, workspace=workspace, write=write,
                                 project=project)
            elif runtime == "claude":
                if not CLAUDE:
                    return self._send(503, {"ok": False, "error": "claude CLI not found"})
                out = _run_claude(prompt, model, timeout, project=project)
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
          f"claude={'yes' if CLAUDE else 'no'}  projects={PROJECTS_ROOT}", flush=True)
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    server.daemon_threads = True
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("agent-bridge: stopping", flush=True)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
