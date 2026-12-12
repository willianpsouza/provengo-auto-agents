import { api, type EvalRow } from "@/lib/api";
import { ErrorBox } from "../page";

export const dynamic = "force-dynamic";

export default async function Evaluations() {
  try {
    const { aggregate } = await api.evaluations();
    const byCat: Record<string, EvalRow[]> = {};
    for (const r of aggregate) (byCat[r.task_category] ??= []).push(r);

    return (
      <>
        <h1>Evaluation Lab</h1>
        <p className="muted">Equal task, multiple providers, deterministic grading (compile +
          test for code; schema validation for structured). Preferred provider per category is
          ranked by measured correctness then latency — no hardcoded rankings.</p>
        <p className="muted">Run: <span className="mono">make evaluate</span> or POST
          <span className="mono"> /api/v1/evaluations</span>.</p>
        {Object.keys(byCat).length === 0 && (
          <div className="card muted">No evaluation runs yet. Run <span className="mono">make evaluate</span>.</div>
        )}
        {Object.entries(byCat).map(([cat, rows]) => (
          <div key={cat} style={{ marginBottom: 24 }}>
            <h2>{cat} <span className="badge b-ok">preferred: {rows[0].provider_id}</span></h2>
            <table>
              <thead><tr><th>Provider</th><th>Runs</th><th>Correctness</th><th>Avg latency</th></tr></thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.provider_id}>
                    <td className="mono">{r.provider_id}</td>
                    <td className="muted">{r.runs}</td>
                    <td>{r.correctness_rate == null ? "—" :
                      <span className={`badge ${r.correctness_rate >= 1 ? "b-ok" : r.correctness_rate > 0 ? "b-warn" : "b-bad"}`}>
                        {(r.correctness_rate * 100).toFixed(0)}%</span>}</td>
                    <td className="muted">{r.avg_latency_ms ? `${r.avg_latency_ms.toFixed(0)} ms` : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
      </>
    );
  } catch (e) { return <ErrorBox e={e} />; }
}
