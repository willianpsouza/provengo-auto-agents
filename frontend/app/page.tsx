import { api } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function Overview() {
  try {
    const [providers, agents, execs, models, projects] = await Promise.all([
      api.providers(), api.agents(), api.executions(), api.models(),
      api.projects().catch(() => []),
    ]);
    const healthy = providers.filter((p) => p.health.healthy).length;
    const done = execs.filter((e) => e.status === "COMPLETED").length;
    const failed = execs.filter((e) => e.status === "FAILED").length;
    const awaiting = execs.filter((e) => e.status === "AWAITING_APPROVAL").length;
    const cards: [string, number | string][] = [
      ["Providers healthy", `${healthy}/${providers.length}`],
      ["Local models", models.length],
      ["Agents enabled", `${agents.filter((a) => a.enabled).length}/${agents.length}`],
      ["Executions", execs.length],
      ["Completed", done],
      ["Failed", failed],
      ["Awaiting approval", awaiting],
    ];
    return (
      <>
        <div className="grid">
          {cards.map(([k, v]) => (
            <div className="card" key={k}><div className="k">{k}</div><div className="v">{v}</div></div>
          ))}
        </div>

        <h2>Projects <span className="muted" style={{ fontSize: 13, fontWeight: 400 }}>— local working directories</span></h2>
        <div className="grid" style={{ gridTemplateColumns: "repeat(auto-fill, minmax(250px, 1fr))" }}>
          {projects.map((p) => (
            <a className="card proj-card" key={p.id} href={`/projects/${p.id}`}
              style={p.archived ? { opacity: 0.5 } : undefined}>
              <div className="pc-head">
                <span className="pc-name">{p.name}</span>
                <span className="pc-badges">
                  {p.has_virtue_tree && <span className="badge b-ok plain" title="Virtue Tree present">🌳</span>}
                  {p.archived
                    ? <span className="badge b-warn" title="Investigator skips this directory">archived</span>
                    : <span className={`badge ${p.status === "onboarded" ? "b-ok" : "b-run"}`}>{p.status}</span>}
                </span>
              </div>
              <div className="muted" style={{ fontSize: 12, marginTop: 8 }}>
                {(p.languages?.length ? p.languages.join(" · ") : "not onboarded")}
                {p.frameworks?.length ? ` · ${p.frameworks.join(" · ")}` : ""}
              </div>
            </a>
          ))}
          {projects.length === 0 && (
            <div className="card muted">No projects yet. <a href="/projects">Register one →</a></div>
          )}
        </div>

        <h2>Recent executions</h2>
        <table>
          <thead><tr><th>Workflow</th><th>Status</th><th>Requirement</th><th>When</th></tr></thead>
          <tbody>
            {execs.slice(0, 8).map((e) => (
              <tr key={e.execution_id}>
                <td className="mono">{e.workflow_id}</td>
                <td><StatusBadge s={e.status} /></td>
                <td className="muted">{e.requirement.slice(0, 70)}…</td>
                <td className="muted">{new Date(e.created_at).toLocaleString()}</td>
              </tr>
            ))}
            {execs.length === 0 && <tr><td colSpan={4} className="muted">No executions yet.</td></tr>}
          </tbody>
        </table>
      </>
    );
  } catch (e) {
    return <ErrorBox e={e} />;
  }
}

export function StatusBadge({ s }: { s: string }) {
  const cls = s === "COMPLETED" ? "b-ok" : s === "FAILED" || s === "CANCELLED" ? "b-bad"
    : s === "AWAITING_APPROVAL" ? "b-warn" : "b-run";
  return <span className={`badge ${cls}`}>{s}</span>;
}

export function ErrorBox({ e }: { e: unknown }) {
  return <div className="err">Backend unreachable: {String(e)}. Is the API up on :8100?</div>;
}
