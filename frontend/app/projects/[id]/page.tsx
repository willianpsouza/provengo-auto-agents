"use client";
import { use, useEffect, useState } from "react";
import { api, API_BROWSER, type ProjectDetail, type ProjectRuntime, type VirtueTree } from "@/lib/api";
import { TechChips } from "../../tech";

function healthColor(h: number): string {
  if (h >= 0.85) return "#34d399"; // emerald-400
  if (h >= 0.70) return "#fbbf24"; // amber-400
  if (h >= 0.50) return "#fb923c"; // orange-400
  return "#f87171";                // red-400
}
const SEASON_ICON: Record<string, string> = {
  spring: "🌱", summer: "☀️", autumn: "🍂", winter: "❄️",
};

const WORKFLOWS = [
  ["engineering-council", "Engineering Council (multi-provider review)"],
  ["software-engineering-pipeline", "Software Pipeline (generate → build → test)"],
  ["project-change", "Propose code change (diff in an isolated clone, no push)"],
];

export default function ProjectPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [proj, setProj] = useState<ProjectDetail | null>(null);
  const [wf, setWf] = useState(WORKFLOWS[0][0]);
  const [req, setReq] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [tree, setTree] = useState<VirtueTree | null>(null);
  const [rt, setRt] = useState<ProjectRuntime | null>(null);
  const [rtErr, setRtErr] = useState(false);
  const [change, setChange] = useState<
    { execution_id: string; branch: string; changed: boolean; status: string } | null>(null);
  const [applyMsg, setApplyMsg] = useState("");

  async function load() {
    const p = await fetch(`${API_BROWSER}/api/v1/projects/${id}`).then((r) => r.json());
    setProj(p);
  }
  async function loadTree() {
    const r = await fetch(`${API_BROWSER}/api/v1/projects/${id}/virtue-tree`);
    setTree(r.ok ? await r.json() : null);
  }
  async function loadRuntime() {
    try {
      const r = await fetch(`${API_BROWSER}/api/v1/projects/${id}/runtime`);
      if (r.ok) { setRt(await r.json()); setRtErr(false); } else setRtErr(true);
    } catch { setRtErr(true); }
  }
  useEffect(() => { load(); loadTree(); loadRuntime(); }, [id]);

  async function seedTree() {
    await fetch(`${API_BROWSER}/api/v1/projects/${id}/virtue-tree/seed`, { method: "POST" });
    loadTree();
  }

  async function launch() {
    if (!req.trim()) return;
    setBusy(true); setApplyMsg(""); setChange(null);
    try {
      if (wf === "project-change") {
        setMsg("proposing change in an isolated clone… (codegen + build/test may take minutes)");
        const r = await fetch(`${API_BROWSER}/api/v1/projects/${id}/propose-change`, {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ requirement: req }),
        }).then((x) => x.json());
        setMsg(`done → ${r.status || "ok"} (execution ${String(r.execution_id || "").slice(0, 8)}, `
          + `branch ${r.branch || "?"}, changed=${r.changed})`);
        if (r.execution_id) setChange({ execution_id: r.execution_id, branch: r.branch,
          changed: !!r.changed, status: r.status });
      } else {
        setMsg("running… (council/pipeline may take a minute)");
        const r = await fetch(`${API_BROWSER}/api/v1/workflows/${wf}/execute`, {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ requirement: req, project_id: id, auto_approve: true }),
        }).then((x) => x.json());
        setMsg(`done → ${r.status || "ok"} (execution ${String(r.execution_id || "").slice(0, 8)})`);
      }
      setReq(""); load(); loadTree();
    } catch (e) { setMsg(`error: ${e}`); }
    setBusy(false);
  }

  async function applyChange() {
    if (!change) return;
    setApplyMsg("applying (local branch ref, no push)…");
    try {
      const r = await fetch(`${API_BROWSER}/api/v1/projects/${id}/apply-change`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ execution_id: change.execution_id }),
      }).then((x) => x.json());
      setApplyMsg(r.ok ? `landed branch ${r.branch} into the repo (local ref only — review, then `
        + `merge/push yourself)` : `error: ${r.detail || JSON.stringify(r)}`);
    } catch (e) { setApplyMsg(`error: ${e}`); }
  }

  async function toggleArchive() {
    if (!proj) return;
    await api.archiveProject(id, !proj.archived);
    load();
  }

  if (!proj) return <p className="muted">loading…</p>;
  const help = (proj.profile?.how_paa_can_help as string[]) || [];

  // Investigator facts (background, Postgres) are primary; the live bridge call is a fallback.
  const f = proj.facts || {};
  const techs = f.tech?.technologies ?? rt?.technologies ?? [];
  const running = f.runtime?.running ?? rt?.running ?? null;
  const services = f.runtime?.services ?? rt?.services ?? [];
  const dockerAvail = f.runtime?.docker_available ?? rt?.docker_available ?? false;
  const readme = f.readme?.description || rt?.readme || "";
  const git = f.git?.git;
  const libs = f.libs?.libraries ?? [];
  const tests = f.tests?.tests;
  const haveStack = Boolean(techs.length || services.length || git || libs.length || readme);

  return (
    <>
      <h1 style={{ display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap" }}>
        <span><a href="/projects">Projects</a> / {proj.name}</span>
        {proj.archived && <span className="badge b-warn" style={{ fontSize: 12 }}>archived</span>}
        <button className="btn btn-ghost" style={{ fontSize: 13, marginLeft: "auto" }}
          onClick={toggleArchive} title="Archived projects are skipped by the investigator (no probing)">
          {proj.archived ? "Unarchive (resume probing)" : "Archive (stop probing)"}
        </button>
      </h1>
      <div className="grid">
        <div className="card"><div className="k">Status</div><div style={{ marginTop: 6 }}>
          <span className={`badge ${proj.status === "onboarded" ? "b-ok" : "b-run"}`}>{proj.status}</span></div></div>
        <div className="card"><div className="k">Path</div><div className="mono" style={{ marginTop: 8, fontSize: 13, wordBreak: "break-all" }}>{proj.path}</div></div>
        <div className="card"><div className="k">Runtime</div><div style={{ marginTop: 6 }}>
          {running !== null
            ? <span className={`badge ${running ? "b-ok" : "b-warn"}`}>{running ? "running" : "stopped"}</span>
            : <span className="muted" style={{ fontSize: 13 }}>{rtErr ? "unknown" : "checking…"}</span>}
        </div></div>
        <div className="card"><div className="k">Decision health</div><div style={{ marginTop: 6 }}>
          <span className={`badge ${proj.has_virtue_tree ? "b-ok" : "b-run"}`}>
            {proj.has_virtue_tree ? "🌳 tree present" : "no tree"}</span></div></div>
        <div className="card"><div className="k">Onboarded by</div><div className="v">{proj.onboarded_by || "—"}</div></div>
      </div>

      <h2>Runtime &amp; Stack <span className="muted" style={{ fontSize: 13, fontWeight: 400 }}>— investigated in background, read-only</span></h2>
      {haveStack ? (
        <div className="card">
          {techs.length > 0 && <div style={{ marginBottom: 12 }}><TechChips techs={techs} /></div>}
          {services.length > 0 ? (
            <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              {services.map((s) => {
                const on = s.state === "running";
                return (
                  <div key={s.name} style={{ display: "flex", alignItems: "center", gap: 10, fontSize: 13 }}>
                    <span className="svc-dot" style={{ color: on ? "var(--accent)" : "var(--dim)" }} />
                    <span className="mono" style={{ width: 150 }}>{s.name}</span>
                    <span className="muted" style={{ width: 90 }}>{s.state || "—"}</span>
                    <span className="muted mono" style={{ fontSize: 11 }}>{s.status || s.image || ""}</span>
                  </div>
                );
              })}
            </div>
          ) : (
            <p className="muted" style={{ margin: 0 }}>
              {dockerAvail ? "No compose services up for this project." : "No running services detected."}</p>
          )}
          {readme && !proj.summary && (
            <p className="muted" style={{ marginTop: 12, paddingTop: 12, borderTop: "1px solid var(--border)" }}>{readme}</p>
          )}
        </div>
      ) : (
        <div className="card muted">
          {rtErr ? "Not investigated yet — start the framework with make investigator-dev." : "Investigating…"}
        </div>
      )}

      {git && (
        <div className="grid" style={{ marginTop: 10, gridTemplateColumns: "2fr 1fr" }}>
          <div className="card">
            <div className="k" style={{ marginBottom: 8 }}>Repository</div>
            {git.is_repo ? (
              <>
                <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
                  {git.private === true && <span className="badge b-bad">🔒 private</span>}
                  {git.private === false && <span className="badge b-ok">public</span>}
                  {git.private === null && <span className="badge b-run">no remote</span>}
                  {git.branch && <span className="mono" style={{ fontSize: 12 }}>⎇ {git.branch}</span>}
                  {git.slug && git.host?.includes("github") && (
                    <a className="mono" style={{ fontSize: 12 }} target="_blank" rel="noopener noreferrer"
                      href={`https://github.com/${git.slug}`}>{git.slug}</a>
                  )}
                  {git.slug && !git.host?.includes("github") && <span className="mono" style={{ fontSize: 12 }}>{git.slug}</span>}
                </div>
                {git.last_commit && <p className="muted mono" style={{ fontSize: 12, marginTop: 10, marginBottom: 0 }}>{git.last_commit}</p>}
              </>
            ) : <p className="muted" style={{ margin: 0 }}>Not a git repository.</p>}
          </div>
          <div className="card">
            <div className="k" style={{ marginBottom: 8 }}>Libraries <span className="muted">({libs.length})</span></div>
            {libs.length > 0
              ? <div className="muted mono" style={{ fontSize: 11.5, lineHeight: 1.7, maxHeight: 120, overflowY: "auto" }}>
                  {libs.slice(0, 20).map((l) => <div key={l}>{l}</div>)}
                </div>
              : <p className="muted" style={{ margin: 0 }}>—</p>}
          </div>
        </div>
      )}

      {tests && (
        <div className="card" style={{ marginTop: 10 }}>
          <div className="k" style={{ marginBottom: 8 }}>Tests &amp; coverage <span className="muted">— guardian probe</span></div>
          <div style={{ display: "flex", alignItems: "center", gap: 14, flexWrap: "wrap" }}>
            {tests.has_tests
              ? <span className="badge b-ok">✓ {tests.test_files} test files</span>
              : <span className="badge b-bad">no tests detected</span>}
            {tests.frameworks.map((fw) => <span key={fw} className="tech-chip">{fw}</span>)}
            {tests.coverage_pct != null
              ? <span className="mono" style={{ fontSize: 13 }}>coverage {tests.coverage_pct}% <span className="muted">({tests.coverage_source})</span></span>
              : <span className="muted" style={{ fontSize: 12 }}>no committed coverage report</span>}
          </div>
        </div>
      )}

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

      <h2>Virtue Tree <span className="muted" style={{ fontSize: 13, fontWeight: 400 }}>— decision health (v2.1)</span></h2>
      {tree ? (
        <>
          <div className="grid">
            <div className="card"><div className="k">Phase</div><div className="v">{tree.growth.phase}</div></div>
            <div className="card"><div className="k">Season</div><div className="v">
              {SEASON_ICON[tree.growth.current_season] || ""} {tree.growth.current_season}</div></div>
            <div className="card"><div className="k">Maturity</div><div className="v">{Math.round(tree.growth.maturity * 100)}%</div></div>
            <div className="card"><div className="k">Steps</div><div className="v">{tree.growth.total_steps}
              <span className="muted" style={{ fontSize: 12 }}> · cycle {tree.growth.cycle_length} · winter @ {tree.growth.next_winter_at}</span></div></div>
          </div>
          <div className="card" style={{ marginTop: 10 }}>
            <div className="k" style={{ marginBottom: 8 }}>Branch health (faces)</div>
            {tree.branches.items.map((b) => {
              const neutral = b.fruit_count === 0 && b.rotten_count === 0;
              const color = neutral ? "#475569" : healthColor(b.health); // slate-600 when unmeasured
              return (
                <div key={b.id} style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 9 }}>
                  <span className="mono" style={{ width: 118, fontSize: 11.5, color: "var(--muted)" }}>{b.face}</span>
                  <div className="hbar-track">
                    <div className="hbar-fill" style={{ width: `${Math.round(b.health * 100)}%`, background: color }} />
                  </div>
                  <span className="mono" style={{ width: 40, textAlign: "right", fontSize: 12, fontWeight: 600, color: neutral ? "var(--dim)" : color }}>{b.health.toFixed(2)}</span>
                  <span className="muted" style={{ width: 150, fontSize: 11 }}>{b.assessment}</span>
                </div>
              );
            })}
          </div>
          {tree.roots.items.length > 0 && (
            <p className="muted" style={{ marginTop: 8, fontSize: 12 }}>
              Roots: {tree.roots.items.map((r) => r.decision).join(" · ")}</p>
          )}
        </>
      ) : (
        <div className="card muted">
          No Virtue Tree yet.{" "}
          {proj.status === "onboarded"
            ? <button className="btn btn-ghost" onClick={seedTree}>Seed from profile</button>
            : "Onboard the project first."}
        </div>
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
