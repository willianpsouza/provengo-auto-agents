"use client";
import { useEffect, useState } from "react";
import { API_BROWSER, type Project, type Candidate } from "@/lib/api";

export default function Projects() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [root, setRoot] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState<string>("");
  const [newName, setNewName] = useState("");
  const [newStack, setNewStack] = useState("empty");

  async function load() {
    try {
      const p = await fetch(`${API_BROWSER}/api/v1/projects`).then((r) => r.json());
      setProjects(p);
    } catch (e) { setErr(String(e)); }
    try {
      const c = await fetch(`${API_BROWSER}/api/v1/projects/candidates`).then((r) => r.json());
      setRoot(c.root || "");
      setCandidates(c.projects || []);
    } catch {
      setErr("agent-bridge indisponível — candidatos do host precisam do bridge (make agent-bridge).");
    }
  }
  useEffect(() => { load(); }, []);

  const registeredPaths = new Set(projects.map((p) => p.path));

  async function register(path: string) {
    setBusy(path);
    await fetch(`${API_BROWSER}/api/v1/projects`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path }),
    });
    setBusy(""); load();
  }
  async function scaffold() {
    const name = newName.trim();
    if (!name) return;
    setErr(""); setBusy("__new__");
    const r = await fetch(`${API_BROWSER}/api/v1/projects/scaffold`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, stack: newStack }),
    });
    if (!r.ok) {
      const e = await r.json().catch(() => ({}));
      setErr(`scaffold failed: ${e.detail ?? r.status}`);
    } else { setNewName(""); }
    setBusy(""); load();
  }
  async function onboard(id: string, runtime: string) {
    setBusy(id);
    await fetch(`${API_BROWSER}/api/v1/projects/${id}/onboard`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ runtime }),
    });
    setBusy(""); load();
  }
  async function importTrees() {
    setErr(""); setBusy("__trees__");
    const r = await fetch(`${API_BROWSER}/api/v1/projects/onboard-existing-trees`, {
      method: "POST", headers: { "Content-Type": "application/json" },
    });
    if (r.ok) {
      const d = await r.json().catch(() => ({}));
      setErr(`imported ${d.imported ?? 0} existing virtue tree(s)`);
    } else { setErr(`import failed: ${r.status}`); }
    setBusy(""); load();
  }

  function badge(s: string) {
    return s === "onboarded" ? "b-ok" : s === "error" ? "b-bad" :
      s === "onboarding" ? "b-warn" : "b-run";
  }

  function signals(p: Project) {
    const f = p.facts ?? {};
    const running = f.runtime?.running;
    const priv = f.git?.git?.private;
    const t = f.tests?.tests;
    return (
      <span style={{ display: "inline-flex", gap: 5, flexWrap: "wrap" }}>
        {running && <span className="badge b-ok" title="compose services up">running</span>}
        {priv === true && <span className="badge b-bad plain" title="private git remote">🔒 private</span>}
        {priv === false && <span className="badge b-run plain" title="public git remote">public</span>}
        {p.has_virtue_tree && <span className="badge b-run plain" title="virtue tree present">🌳 tree</span>}
        {t?.has_tests && <span className="badge b-ok plain" title={`${t.frameworks.join(", ")}${t.coverage_pct != null ? ` · ${t.coverage_pct}% cov` : ""}`}>✓ {t.test_files} tests</span>}
        {!running && priv == null && !p.has_virtue_tree && !t?.has_tests && <span className="muted">—</span>}
      </span>
    );
  }

  return (
    <>
      <p className="muted">Local directories the platform can work on. An onboarding agent
        (codex/claude, read-only) investigates each project and stores a capability profile.
        Host root: <span className="mono">{root || "?"}</span></p>
      {err && <div className="err">{err}</div>}

      <h2>New project <span className="muted" style={{ fontSize: 13, fontWeight: 400 }}>— from zero</span></h2>
      <div className="card" style={{ display: "flex", alignItems: "flex-end", gap: 12, flexWrap: "wrap" }}>
        <div style={{ flex: "1 1 220px" }}>
          <label>Name</label>
          <input className="input" placeholder="e.g. ProvengoCRM" value={newName}
            onChange={(e) => setNewName(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") scaffold(); }} />
        </div>
        <div style={{ flex: "0 1 170px" }}>
          <label>Stack</label>
          <select className="select" value={newStack} onChange={(e) => setNewStack(e.target.value)}>
            <option value="empty">empty</option>
            <option value="go">Go</option>
            <option value="python">Python</option>
            <option value="node">Node</option>
          </select>
        </div>
        <button className="btn" disabled={busy === "__new__" || !newName.trim()} onClick={scaffold}>
          {busy === "__new__" ? "creating…" : "Scaffold + register"}
        </button>
      </div>
      <p className="muted" style={{ fontSize: 12, marginTop: 8 }}>
        Creates a directory under <span className="mono">{root || "the host root"}</span> with a
        minimal skeleton (README, .gitignore, git init, chosen stack), registers it, and seeds a
        Virtue Tree. Agents build from there.
      </p>

      <div style={{ display: "flex", alignItems: "center", gap: 12, marginTop: 4 }}>
        <h2 style={{ margin: 0 }}>Registered</h2>
        <button className="btn" disabled={busy === "__trees__"} onClick={importTrees}
          title="Register every investigated project that already ships a docs/virtue-tree.json and import its real tree">
          {busy === "__trees__" ? "importing…" : "Onboard apps with existing trees"}
        </button>
      </div>
      <table>
        <thead><tr><th>Name</th><th>Status</th><th>Signals</th><th>Languages</th><th>Onboarded by</th><th></th></tr></thead>
        <tbody>
          {projects.map((p) => (
            <tr key={p.id}>
              <td className="mono"><a href={`/projects/${p.id}`}>{p.name}</a></td>
              <td><span className={`badge ${badge(p.status)}`}>{p.status}</span></td>
              <td>{signals(p)}</td>
              <td className="muted">{p.languages?.join(", ") || "—"}</td>
              <td className="muted">{p.onboarded_by || "—"}</td>
              <td>
                <button className="btn" disabled={busy === p.id}
                  onClick={() => onboard(p.id, "codex")}>
                  {busy === p.id ? "onboarding…" : p.status === "onboarded" ? "re-onboard (codex)" : "onboard (codex)"}
                </button>
              </td>
            </tr>
          ))}
          {projects.length === 0 && <tr><td colSpan={6} className="muted">Nenhum projeto registrado.</td></tr>}
        </tbody>
      </table>

      <h2>Candidates on host</h2>
      <table>
        <thead><tr><th>Directory</th><th>Markers</th><th></th></tr></thead>
        <tbody>
          {candidates.map((c) => (
            <tr key={c.name}>
              <td className="mono">{c.name}</td>
              <td className="muted">{c.markers.join(" · ") || "—"}</td>
              <td>
                {registeredPaths.has(c.name)
                  ? <span className="muted">registered</span>
                  : <button className="btn" disabled={busy === c.name}
                      onClick={() => register(c.name)}>
                      {busy === c.name ? "…" : "register"}
                    </button>}
              </td>
            </tr>
          ))}
          {candidates.length === 0 && <tr><td colSpan={3} className="muted">—</td></tr>}
        </tbody>
      </table>
    </>
  );
}
