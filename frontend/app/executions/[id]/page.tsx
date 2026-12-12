import { api } from "@/lib/api";
import { ErrorBox, StatusBadge } from "../../page";

export const dynamic = "force-dynamic";

export default async function ExecutionDetail({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  try {
    const exe = await api.execution(id);
    const arts = await Promise.all(exe.artifacts.map((a) => api.artifact(a.id)));
    const participants = arts.filter((a) => a.kind.startsWith("participant:"));
    const consolidation = arts.find((a) => a.kind === "consolidation");
    const others = arts.filter((a) => !a.kind.startsWith("participant:") && a.kind !== "consolidation");

    return (
      <>
        <h1><a href="/executions">Executions</a> / <span className="mono">{id.slice(0, 8)}</span></h1>
        <div className="grid">
          <div className="card"><div className="k">Workflow</div><div className="v mono" style={{ fontSize: 16 }}>{exe.workflow_id}</div></div>
          <div className="card"><div className="k">Status</div><div style={{ marginTop: 8 }}><StatusBadge s={exe.status} /></div></div>
          <div className="card"><div className="k">Sensitivity</div><div className="v" style={{ fontSize: 16 }}>{exe.sensitivity}</div></div>
        </div>
        <h2>Requirement</h2>
        <div className="card">{exe.requirement}</div>

        {participants.length > 0 && (
          <>
            <h2>Council — independent proposals (isolated)</h2>
            <div style={{ display: "grid", gridTemplateColumns: `repeat(${Math.min(participants.length, 3)}, 1fr)`, gap: 12 }}>
              {participants.map((p) => (
                <div className="card" key={p.id}>
                  <div className="k">{p.kind.replace("participant:", "")}</div>
                  <pre style={{ whiteSpace: "pre-wrap", fontSize: 12, maxHeight: 320, overflow: "auto" }}>{p.content}</pre>
                </div>
              ))}
            </div>
          </>
        )}
        {consolidation && (
          <>
            <h2>Consolidation (neutral arbiter)</h2>
            <div className="card"><pre style={{ whiteSpace: "pre-wrap", fontSize: 12 }}>{consolidation.content}</pre></div>
          </>
        )}

        <h2>Events</h2>
        <table>
          <thead><tr><th>Time</th><th>Event</th><th>Agent</th><th>Provider</th><th>Status</th></tr></thead>
          <tbody>
            {exe.events.map((ev, i) => (
              <tr key={i}>
                <td className="muted mono">{new Date(ev.ts).toLocaleTimeString()}</td>
                <td className="mono">{ev.event_type}</td>
                <td className="muted">{ev.agent_id ?? "—"}</td>
                <td className="muted">{ev.provider_id ?? "—"}</td>
                <td className="muted">{ev.status ?? "—"}</td>
              </tr>
            ))}
            {exe.events.length === 0 && <tr><td colSpan={5} className="muted">No events.</td></tr>}
          </tbody>
        </table>

        {others.length > 0 && (
          <>
            <h2>Artifacts</h2>
            {others.map((a) => (
              <div className="card" key={a.id} style={{ marginBottom: 10 }}>
                <div className="k">{a.kind} · <span className="mono">{a.sha256.slice(0, 12)}</span></div>
                <pre style={{ whiteSpace: "pre-wrap", fontSize: 12, maxHeight: 260, overflow: "auto" }}>{a.content}</pre>
              </div>
            ))}
          </>
        )}
      </>
    );
  } catch (e) { return <ErrorBox e={e} />; }
}
