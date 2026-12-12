# ProvengoAutoAgents operational commands (§28). No root required.
COMPOSE := docker compose
APP := provengo-aa-api

.DEFAULT_GOAL := help
.PHONY: help doctor setup up down restart status dev logs test test-unit \
	investigator-build investigator-dev run-dev \
        test-integration test-e2e lint format benchmark demo council \
        providers agents backup restore migrate shell

help: ## List targets
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
	  awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

doctor: ## Validate environment, deps, docker, db, model, ports, config
	@bash scripts/doctor.sh

setup: ## First-time setup (.env, build images)
	@test -f .env || cp .env.example .env
	@$(COMPOSE) build

up: ## Start infra + api
	@$(COMPOSE) up -d
	@$(MAKE) --no-print-directory status

down: ## Stop stack (keep volumes)
	@$(COMPOSE) down

restart: ## Restart stack
	@$(COMPOSE) restart

status: ## Show service status
	@$(COMPOSE) ps

dev: ## Run API with live reload (source mounted)
	@$(COMPOSE) up

logs: ## Tail api logs
	@$(COMPOSE) logs -f api

migrate: ## Apply database migrations
	@$(COMPOSE) exec api python -m provengo.persistence.migrate

shell: ## Shell into api container
	@$(COMPOSE) exec api bash

test: ## Run all tests
	@$(COMPOSE) run --rm api pytest

test-unit: ## Unit tests
	@$(COMPOSE) run --rm api pytest tests/unit

test-integration: ## Integration tests
	@$(COMPOSE) run --rm api pytest tests/integration

test-e2e: ## End-to-end tests
	@$(COMPOSE) run --rm api pytest tests/e2e

lint: ## Ruff + mypy
	@$(COMPOSE) run --rm api sh -c "ruff check . && mypy"

format: ## Ruff format
	@$(COMPOSE) run --rm api ruff format .

benchmark: ## Benchmark local inference
	@$(COMPOSE) run --rm api python -m provengo.tools.benchmark.local_inference

evaluate: ## Run the provider evaluation lab across registered providers
	@$(COMPOSE) exec -T api python -c "import asyncio,json;from provengo.settings import get_settings;from provengo.evaluations import run_evaluation;print(json.dumps(asyncio.run(run_evaluation(get_settings())),indent=2,default=str))"

observability: ## Start optional local Prometheus (127.0.0.1:9190)
	@$(COMPOSE) --profile observability up -d prometheus
	@echo "Prometheus: http://127.0.0.1:9190  (scrapes api /api/v1/metrics)"

demo: ## Run software-engineering-pipeline demo
	@$(COMPOSE) run --rm api python -m provengo.workflows.software_engineering.run

council: ## Run engineering-council workflow
	@$(COMPOSE) run --rm api python -m provengo.workflows.engineering_council.run

agent-bridge: ## Start host agent-bridge (codex/claude subscription CLIs). Runs on HOST.
	@test -f .env || (echo "run: cp .env.example .env"; exit 1)
	@export $$(grep -E '^(AGENT_BRIDGE_TOKEN|AGENT_BRIDGE_PORT|AGENT_BRIDGE_PROJECTS|CODEX_CLI_PATH|CLAUDE_CLI_PATH)=' .env | xargs) && \
	  export AGENT_BRIDGE_WORKSPACES=$$(pwd)/workspaces && \
	  export AGENT_BRIDGE_PROJECTS=$${AGENT_BRIDGE_PROJECTS:-$$HOME/Programas} && \
	  test -n "$$AGENT_BRIDGE_TOKEN" || (echo "set AGENT_BRIDGE_TOKEN in .env first"; exit 1) && \
	  echo "projects root: $$AGENT_BRIDGE_PROJECTS" && \
	  python3 scripts/agent_bridge.py

bridge-build: ## Build the Go bridge supervisor (bin/bridge-supervisor)
	@mkdir -p bin && go build -o bin/bridge-supervisor scripts/bridge_supervisor.go && \
	  echo "built bin/bridge-supervisor"

bridge-dev: bridge-build ## Run the agent-bridge under a supervisor (auto-reload on change, respawn on crash). HOST.
	@test -f .env || (echo "run: cp .env.example .env"; exit 1)
	@export $$(grep -E '^(AGENT_BRIDGE_TOKEN|AGENT_BRIDGE_PORT|AGENT_BRIDGE_PROJECTS|CODEX_CLI_PATH|CLAUDE_CLI_PATH)=' .env | xargs) && \
	  export AGENT_BRIDGE_WORKSPACES=$$(pwd)/workspaces && \
	  export AGENT_BRIDGE_PROJECTS=$${AGENT_BRIDGE_PROJECTS:-$$HOME/Programas} && \
	  test -n "$$AGENT_BRIDGE_TOKEN" || (echo "set AGENT_BRIDGE_TOKEN in .env first"; exit 1) && \
	  ./bin/bridge-supervisor --watch scripts/agent_bridge.py -- python3 scripts/agent_bridge.py

investigator-build: ## Build the project-investigation framework (bin/investigatord)
	@mkdir -p bin && cd investigator && go build -o ../bin/investigatord ./cmd/investigatord && \
	  echo "built bin/investigatord"

investigator-dev: bridge-build ## Run the investigation framework under a supervisor (auto-reload). HOST. Needs NATS up (make up).
	@test -f .env || (echo "run: cp .env.example .env"; exit 1)
	@export $$(grep -E '^(AGENT_BRIDGE_TOKEN|AGENT_BRIDGE_PROJECTS|NATS_URL|PAA_API)=' .env | xargs) && \
	  export AGENT_BRIDGE_PROJECTS=$${AGENT_BRIDGE_PROJECTS:-$$HOME/Programas} && \
	  test -n "$$AGENT_BRIDGE_TOKEN" || (echo "set AGENT_BRIDGE_TOKEN in .env first"; exit 1) && \
	  echo "investigator: projects=$$AGENT_BRIDGE_PROJECTS nats=$${NATS_URL:-nats://127.0.0.1:4232}" && \
	  ./bin/bridge-supervisor $$(find investigator -name '*.go' | sed 's/^/--watch /') \
	    -- sh -c 'cd investigator && exec go run ./cmd/investigatord -role all'

run-dev: bridge-build ## Run agent-bridge + investigation framework together under supervisors (HOST). Ctrl-C stops both.
	@test -f .env || (echo "run: cp .env.example .env"; exit 1)
	@$(COMPOSE) up -d nats >/dev/null 2>&1 || true
	@export $$(grep -E '^(AGENT_BRIDGE_TOKEN|AGENT_BRIDGE_PORT|AGENT_BRIDGE_PROJECTS|CODEX_CLI_PATH|CLAUDE_CLI_PATH|NATS_URL|PAA_API)=' .env | xargs) && \
	  export AGENT_BRIDGE_WORKSPACES=$$(pwd)/workspaces && \
	  export AGENT_BRIDGE_PROJECTS=$${AGENT_BRIDGE_PROJECTS:-$$HOME/Programas} && \
	  test -n "$$AGENT_BRIDGE_TOKEN" || (echo "set AGENT_BRIDGE_TOKEN in .env first"; exit 1) && \
	  echo "run-dev: bridge + investigator (projects=$$AGENT_BRIDGE_PROJECTS); Ctrl-C stops both" && \
	  trap 'kill 0' INT TERM EXIT; \
	  ./bin/bridge-supervisor --watch scripts/agent_bridge.py -- python3 scripts/agent_bridge.py & \
	  ./bin/bridge-supervisor $$(find investigator -name '*.go' | sed 's/^/--watch /') \
	    -- sh -c 'cd investigator && exec go run ./cmd/investigatord -role all' & \
	  wait

providers: ## List provider health
	@$(COMPOSE) run --rm api provengo providers

agents: ## List registered agents
	@$(COMPOSE) run --rm api provengo agents

backup: ## Dump postgres
	@mkdir -p backups && $(COMPOSE) exec -T postgres pg_dump -U $${POSTGRES_USER:-provengo} $${POSTGRES_DB:-provengo} > backups/provengo_$$(date +%Y%m%d_%H%M%S).sql

restore: ## Restore from BACKUP=path
	@test -n "$(BACKUP)" || (echo "set BACKUP=path"; exit 1)
	@$(COMPOSE) exec -T postgres psql -U $${POSTGRES_USER:-provengo} $${POSTGRES_DB:-provengo} < $(BACKUP)
