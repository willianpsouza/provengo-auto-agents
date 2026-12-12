"use client";
import { use, useEffect, useState } from "react";
import { API_BROWSER, type ProjectDetail } from "@/lib/api";

const WORKFLOWS = [
  ["engineering-council", "Engineering Council (multi-provider review)"],
  ["software-engineering-pipeline", "Software Pipeline (generate → build → test)"],
];

export default function ProjectPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [proj, setProj] = useState<ProjectDetail | null>(null);
  const [wf, setWf] = useState(WORKFLOWS[0][0]);
  const [req, setReq] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");

  async function load() {
    const p = await fetch(`${API_BROWSER}/api/v1/projects/${id}`).then((r) => r.json());
    setProj(p);
  }
  useEffect(() => { load(); }, [id]);

  async function launch() {
    if (!req.trim()) return;
    setBusy(true); setMsg("running… (council/pipeline may take a minute)");
    try {
      const r = await fetch(`${API_BROWSER}/api/v1/workflows/${wf}/execute`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ requirement: req, project_id: id, auto_approve: true }),
      }).then((x) => x.json());
      setMsg(`done → ${r.status || "ok"} (execution ${String(r.execution_id || "").slice(0, 8)})`);
      setReq(""); load();
    } catch (e) { setMsg(`error: ${e}`); }
    setBusy(false);
  }

  if (!proj) return <p className="muted">loading…</p>;
  const help = (proj.profile?.how_paa_can_help as string[]) || [];

  return (
    <>
      <h1><a href="/projects">Projects</a> / {proj.name}</h1>
      <div className="grid">
        <div className="card"><div className="k">Status</div><div style={{ marginTop: 6 }}>
          <span className={`badge ${proj.status === "onboarded" ? "b-ok" : "b-run"}`}>{proj.status}</span></div></div>
        <div className="card"><div className="k">Path</div><div className="v mono">{proj.path}</div></div>
        <div className="card"><div className="k">Onboarded by</div><div className="v">{proj.onboarded_by || "—"}</div></div>
      </div>

      {proj.status === "onboarded" ? (
        <>
          <h2>Capability profile</h2>
          <div className="card">
            {proj.summary && <p>{proj.summary}</p>}
            <p className="muted" style={{ marginTop: 8 }}>
              Languages: {proj.languages?.join(", ") || "—"} · Frameworks: {proj.frameworks?.join(", ") || "—"}</p>
            <p className="muted">Build: <span className="mono">{proj.build_cmd || "—"}</span> · Test: <span className="mono">{proj.test_cmd || "—"}</span></p>
            {proj.entrypoints?.length > 0 && <p className="muted">Entrypoints: {proj.entrypoints.map((e) => <span key={e} className="mono"> {e}</span>)}</p>}
          </div>
          {help.length > 0 && (
            <div className="card" style={{ marginTop: 10 }}>
              <div className="k">How the platform can help</div>
              <ul>{help.map((h, i) => <li key={i} className="muted">{h}</li>)}</ul>
            </div>
          )}
        </>
      ) : (
        <div className="card muted">Not onboarded yet — run onboarding from the Projects list.</div>
      )}

      <h2>Ask the platform about this project</h2>
      <div className="card">
        <label>Workflow</label>
        <select className="select" value={wf} onChange={(e) => setWf(e.target.value)}>
          {WORKFLOWS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
        <label>Requirement / question</label>
        <textarea className="textarea" value={req} onChange={(e) => setReq(e.target.value)}
          placeholder="e.g. Propose how to add rate-limiting; or: generate a health endpoint." />
        <div style={{ marginTop: 10, display: "flex", gap: 10, alignItems: "center" }}>
          <button className="btn" disabled={busy} onClick={launch}>{busy ? "running…" : "Run"}</button>
          <span className="muted">{msg}</span>
        </div>
      </div>

      <h2>Run history</h2>
      <table>
        <thead><tr><th>When</th><th>Workflow</th><th>Status</th><th>Requirement</th><th>Execution</th></tr></thead>
        <tbody>
          {proj.runs?.map((r) => (
            <tr key={r.execution_id}>
              <td className="muted mono">{new Date(r.created_at).toLocaleString()}</td>
              <td className="mono">{r.workflow_id}</td>
              <td><span className={`badge ${r.status === "COMPLETED" ? "b-ok" : "b-run"}`}>{r.status}</span></td>
              <td className="muted">{r.requirement.slice(0, 60)}</td>
              <td className="mono"><a href={`/executions/${r.execution_id}`}>{r.execution_id.slice(0, 8)}</a></td>
            </tr>
          ))}
          {(!proj.runs || proj.runs.length === 0) && <tr><td colSpan={5} className="muted">No runs yet.</td></tr>}
        </tbody>
      </table>
    </>
  );
}
