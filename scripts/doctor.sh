#!/usr/bin/env bash
# make doctor — validate environment (§28). Read-only.
set -uo pipefail
ok(){ printf "  \033[32m[OK]\033[0m   %s\n" "$1"; }
warn(){ printf "  \033[33m[WARN]\033[0m %s\n" "$1"; }
bad(){ printf "  \033[31m[FAIL]\033[0m %s\n" "$1"; }

echo "ProvengoAutoAgents doctor"
command -v docker >/dev/null && ok "docker: $(docker --version)" || bad "docker missing"
docker compose version >/dev/null 2>&1 && ok "docker compose present" || bad "compose missing"
command -v ollama >/dev/null && ok "ollama: $(ollama --version)" || warn "ollama CLI not found"

echo "-- local inference (host Ollama) --"
if curl -s --max-time 5 http://localhost:11434/api/tags >/dev/null 2>&1; then
  n=$(curl -s http://localhost:11434/api/tags | grep -o '"name"' | wc -l | tr -d ' ')
  ok "ollama endpoint reachable ($n models)"
else
  bad "ollama endpoint http://localhost:11434 unreachable"
fi

echo "-- config --"
[ -f .env ] && ok ".env present" || warn ".env missing (run: cp .env.example .env)"

echo "-- ports (platform) --"
for p in 5442 8100; do
  if lsof -nP -iTCP:$p -sTCP:LISTEN >/dev/null 2>&1; then warn "port $p in use"; else ok "port $p free"; fi
done

echo "-- platform stack --"
if docker ps --format '{{.Names}}' | grep -q provengo-aa-postgres; then
  ok "postgres container running"
else
  warn "postgres container not running (run: make up)"
fi
echo "doctor complete"
