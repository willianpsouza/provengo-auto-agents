import { api } from "@/lib/api";
import { ErrorBox, StatusBadge } from "../../page";
import { ExecGraph } from "./graph";

export const dynamic = "force-dynamic";

function sectionFor(kind: string): { section: string; label: string; order: number } {
  let m;
  if ((m = kind.match(/^debate:(.+):r(\d+)$/)))
    return { section: `Debate — round ${m[2]}`, label: m[1], order: 10 + Number(m[2]) };
  if ((m = kind.match(/^participant:(.+)$/)))
    return { section: "Council — proposals (isolated)", label: m[1], order: 10 };
  if ((m = kind.match(/^subtask:(.+)$/)))
    return { section: "Subtasks (parallel)", label: m[1], order: 20 };
  if (kind === "consolidation") return { section: "Consolidation (neutral arbiter)", label: "", order: 90 };
  if (kind === "deliverable") return { section: "Deliverable", label: "", order: 90 };
  return { section: "Artifacts", label: kind, order: 99 };
}

export default async function ExecutionDetail({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  try {
    const exe = await api.execution(id);
    const arts = await Promise.all(exe.artifacts.map((a) => api.artifact(a.id)));

    // Group artifact contents into ordered sections (strategy-agnostic).
    const groups = new Map<string, { order: number; items: { label: string; sha: string; content: string }[] }>();
    for (const a of arts) {
      const s = sectionFor(a.kind);
      if (!groups.has(s.section)) groups.set(s.section, { order: s.order, items: [] });
      groups.get(s.section)!.items.push({ label: s.label, sha: a.sha256, content: a.content });
    }
    const sections = [...groups.entries()].sort((x, y) => x[1].order - y[1].order);
    const maxDur = Math.max(1, ...exe.events.map((e) => e.duration_ms ?? 0));

    return (
      <>
        <h1><a href="/executions">Executions</a> / <span className="mono">{id.slice(0, 8)}</span></h1>
        <div className="grid">
          <div className="card"><div className="k">Workflow</div><div className="v mono" style={{ fontSize: 16 }}>{exe.workflow_id}</div></div>
          <div className="card"><div className="k">Status</div><div style={{ marginTop: 8 }}><StatusBadge s={exe.status} /></div></div>
          <div className="card"><div className="k">Sensitivity</div><div className="v" style={{ fontSize: 16 }}>{exe.sensitivity}</div></div>
          <div className="card"><div className="k">Steps</div><div className="v" style={{ fontSize: 16 }}>{exe.events.length} events · {arts.length} artifacts</div></div>
        </div>

        <h2>Requirement</h2>
        <div className="card">{exe.requirement}</div>

        <h2>Flow</h2>
        <ExecGraph exe={exe} />

        {sections.map(([title, g]) => (
          <section key={title}>
            <h2>{title}</h2>
            <div style={{ display: "grid", gridTemplateColumns: g.items.length > 1 ? `repeat(${Math.min(g.items.length, 3)}, 1fr)` : "1fr", gap: 12 }}>
              {g.items.map((it, i) => (
                <div className="card" key={i}>
                  {it.label && <div className="k">{it.label} · <span className="mono muted">{it.sha.slice(0, 10)}</span></div>}
                  <pre style={{ whiteSpace: "pre-wrap", fontSize: 12, maxHeight: 340, overflow: "auto", margin: it.label ? "8px 0 0" : 0 }}>{it.content}</pre>
                </div>
              ))}
            </div>
          </section>
        ))}

        <h2>Monitor — event timeline</h2>
        <table>
          <thead><tr><th>Time</th><th>Event</th><th>Agent</th><th>Provider</th><th style={{ width: 220 }}>Duration</th><th>Status</th></tr></thead>
          <tbody>
            {exe.events.map((ev, i) => {
              const d = ev.duration_ms ?? 0;
              return (
                <tr key={i}>
                  <td className="muted mono">{new Date(ev.ts).toLocaleTimeString()}</td>
                  <td className="mono">{ev.event_type}</td>
                  <td className="muted">{ev.agent_id ?? "—"}</td>
                  <td className="muted">{ev.provider_id ?? "—"}</td>
                  <td>
                    {d > 0 ? (
                      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                        <div className="hbar-track" style={{ flex: 1, maxWidth: 140 }}>
                          <div className="hbar-fill" style={{ width: `${Math.max(4, Math.round((d / maxDur) * 100))}%` }} />
                        </div>
                        <span className="muted mono" style={{ fontSize: 11 }}>{(d / 1000).toFixed(1)}s</span>
                      </div>
                    ) : <span className="muted">—</span>}
                  </td>
                  <td className="muted">{ev.status ?? "—"}</td>
                </tr>
              );
            })}
            {exe.events.length === 0 && <tr><td colSpan={6} className="muted">No events.</td></tr>}
          </tbody>
        </table>
      </>
    );
  } catch (e) { return <ErrorBox e={e} />; }
}
