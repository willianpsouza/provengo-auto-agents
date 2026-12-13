// Server-side API client. In-container base = compose service name.
const BASE = process.env.API_BASE_URL || "http://api:8100";

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`${path} -> ${res.status}`);
  return res.json() as Promise<T>;
}

export type Provider = {
  id: string; kind: string; billing_mode: string;
  health: { healthy: boolean; detail: string; latency_ms: number | null };
};
export type Agent = {
  id: string; name: string; version: string; enabled: boolean;
  model: { provider: string; model: string | null; temperature: number };
};
export type Execution = {
  execution_id: string; workflow_id: string; status: string;
  sensitivity: string; requirement: string; created_at: string; updated_at: string;
};

export type WorkflowGraph = { id: string; nodes: string[]; edges: [string, string][] };
export type Artifact = { id: string; kind: string; path: string; sha256: string; created_at: string };
export type Event = {
  ts: string; event_type: string; agent_id: string | null;
  provider_id: string | null; model_id: string | null;
  duration_ms: number | null; status: string | null;
};
export type ExecutionDetail = Execution & { events: Event[]; artifacts: Artifact[] };

export type Monitor = {
  investigator: { instances: number | null; expected: number; ok: boolean };
  facts: {
    facts_total: number; projects_tracked: number;
    last_ingest_at: string | null; facts_by_kind: Record<string, number>;
  };
  db_connections: { used: number; max: number };
};

export const api = {
  health: () => get<{ status: string }>("/api/v1/health"),
  monitor: () => get<Monitor>("/api/v1/internal/monitor"),
  ready: () => get<{ ready: boolean; providers: Record<string, unknown> }>("/api/v1/ready"),
  providers: () => get<Provider[]>("/api/v1/providers"),
  models: () => get<Array<{ provider: string; id: string }>>("/api/v1/models"),
  agents: () => get<Agent[]>("/api/v1/agents"),
  executions: () => get<Execution[]>("/api/v1/executions?limit=50"),
  execution: (id: string) => get<ExecutionDetail>(`/api/v1/executions/${id}`),
  workflows: () => get<WorkflowGraph[]>("/api/v1/workflows"),
  artifact: (id: string) => get<Artifact & { content: string }>(`/api/v1/artifacts/${id}`),
  evaluations: () => get<{ aggregate: EvalRow[] }>("/api/v1/evaluations"),
  projects: () => get<Project[]>("/api/v1/projects"),
  archiveProject: (id: string, archived: boolean) =>
    fetch(`${API_BROWSER}/api/v1/projects/${id}/archive`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ archived }),
    }).then((r) => r.json()),
};

export type EvalRow = {
  task_category: string; provider_id: string; runs: number;
  correctness_rate: number | null; avg_latency_ms: number | null;
};

export type Project = {
  id: string; name: string; path: string; status: string; archived?: boolean;
  languages: string[]; frameworks: string[]; build_cmd: string | null;
  test_cmd: string | null; entrypoints: string[]; summary: string | null;
  onboarded_by: string | null; onboarded_at: string | null;
  has_virtue_tree?: boolean;
  facts?: ProjectFacts;
};
export type ProjectRuntime = {
  name: string; technologies: string[]; running: boolean;
  docker_available: boolean; readme: string;
  services: { name: string; state: string; status: string | null; image: string | null }[];
};
export type GitFact = {
  is_repo: boolean; remote: string; host: string; slug: string;
  branch: string; last_commit: string; private: boolean | null; visibility: string;
};
export type TestsFact = {
  has_tests: boolean; test_files: number; frameworks: string[];
  coverage_pct: number | null; coverage_source: string;
};
export type ProjectFacts = {
  tech?: { technologies: string[] };
  runtime?: { running: boolean; docker_available: boolean;
    services: { name: string; state: string; status: string | null; image: string | null }[] };
  libs?: { libraries: string[] };
  docker?: { dockerfile: boolean; images: string[] };
  readme?: { description: string };
  git?: { git: GitFact };
  tests?: { tests: TestsFact };
};
export type ProjectDetail = Project & {
  profile: Record<string, unknown>;
  facts?: ProjectFacts;
  runs: { execution_id: string; workflow_id: string; status: string; requirement: string; created_at: string }[];
};
export type Candidate = { name: string; markers: string[] };

export type VirtueBranch = {
  id: string; face: string; health: number; fruit_count: number;
  rotten_count: number; assessment: string;
};
export type VirtueTree = {
  version: string; generated_at: string;
  growth: {
    phase: string; total_steps: number; total_modules: number;
    cycle_length: number; current_season: string; next_winter_at: number; maturity: number;
  };
  branches: { description: string; items: VirtueBranch[] };
  roots: { description: string; items: { id: string; decision: string }[] };
  healthy_fruits: { items: { id: string; decision: string; face: string }[] };
  rotten_fruits: { items: { id: string; description: string; face: string }[] };
};

// Browser-reachable base for client-side actions (host-mapped port).
export const API_BROWSER = process.env.NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8100";
