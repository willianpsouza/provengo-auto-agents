"use client";
import { useEffect, useState } from "react";
import { API_BROWSER, type Monitor } from "@/lib/api";

function ago(iso: string | null): string {
  if (!iso) return "never";
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return `${Math.round(s)}s ago`;
  if (s < 3600) return `${Math.round(s / 60)}m ago`;
  return `${Math.round(s / 3600)}h ago`;
}

export default function SystemPage() {
  const [m, setM] = useState<Monitor | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [latency, setLatency] = useState<number | null>(null);

  useEffect(() => {
    let alive = true;
    const poll = async () => {
      const t0 = performance.now();
      try {
        const r = await fetch(`${API_BROWSER}/api/v1/internal/monitor`, { cache: "no-store" });
        const dt = performance.now() - t0;
        if (!alive) return;
        if (!r.ok) { setErr(`HTTP ${r.status}`); return; }
        setM(await r.json());
        setLatency(dt);
        setErr(null);
      } catch {
        if (alive) setErr("unreachable");
      }
    };
    poll();
    const t = setInterval(poll, 5000);
    return () => { alive = false; clearInterval(t); };
  }, []);

  const inst = m?.investigator;
  const instOk = inst?.ok ?? true;
  const instColor = inst == null ? "var(--dim)"
    : inst.instances == null ? "#f59e0b"          // monitor unreachable
    : instOk ? "var(--accent)" : "var(--bad)";     // 1 ok; >1 leak

  const db = m?.db_connections;
  const dbFrac = db ? db.used / db.max : 0;
  const dbColor = dbFrac > 0.85 ? "var(--bad)" : dbFrac > 0.6 ? "#f59e0b" : "var(--accent)";

  return (
    <div>
      <h2>System <span className="muted" style={{ fontSize: 13, fontWeight: 400 }}>
        — investigator load &amp; API health</span></h2>
      {err && <p className="muted" style={{ color: "var(--bad)" }}>monitor: {err}</p>}

      <div className="grid" style={{ marginTop: 14 }}>
        <div className="card">
          <div className="k">Investigator instances</div>
          <div style={{ marginTop: 6, fontSize: 30, fontWeight: 700, color: instColor }}>
            {inst?.instances ?? (inst ? "—" : "…")}
          </div>
          <div className="muted" style={{ fontSize: 12, marginTop: 4 }}>
            {inst == null ? "loading" :
             inst.instances == null ? "NATS monitor unreachable" :
             instOk ? "healthy (expected 1)" : `⚠ ${inst.instances} alive — orphan leak`}
          </div>
        </div>

        <div className="card">
          <div className="k">Projects tracked</div>
          <div style={{ marginTop: 6, fontSize: 30, fontWeight: 700 }}>
            {m?.facts.projects_tracked ?? "…"}
          </div>
          <div className="muted" style={{ fontSize: 12, marginTop: 4 }}>under ~/Programas</div>
        </div>

        <div className="card">
          <div className="k">Facts ingested</div>
          <div style={{ marginTop: 6, fontSize: 30, fontWeight: 700 }}>
            {m?.facts.facts_total ?? "…"}
          </div>
          <div className="muted" style={{ fontSize: 12, marginTop: 4 }}>
            last {ago(m?.facts.last_ingest_at ?? null)}
          </div>
        </div>

        <div className="card">
          <div className="k">Postgres connections</div>
          <div style={{ marginTop: 6, fontSize: 30, fontWeight: 700, color: dbColor }}>
            {db ? `${db.used}` : "…"}<span className="muted"
              style={{ fontSize: 15, fontWeight: 500 }}> / {db?.max ?? "—"}</span>
          </div>
          <div className="hbar" style={{ marginTop: 8 }}>
            <div className="hbar-fill"
              style={{ width: `${Math.round(dbFrac * 100)}%`, background: dbColor }} />
          </div>
        </div>

        <div className="card">
          <div className="k">API health latency</div>
          <div style={{ marginTop: 6, fontSize: 30, fontWeight: 700 }}>
            {latency == null ? "…" : `${latency.toFixed(0)}`}
            <span className="muted" style={{ fontSize: 15, fontWeight: 500 }}> ms</span>
          </div>
          <div className="muted" style={{ fontSize: 12, marginTop: 4 }}>monitor round-trip</div>
        </div>
      </div>

      <h3 style={{ marginTop: 22 }}>Facts by probe</h3>
      <div className="pc-badges" style={{ flexWrap: "wrap", gap: 8, marginTop: 8 }}>
        {m && Object.entries(m.facts.facts_by_kind).map(([k, n]) => (
          <span key={k} className="badge plain">{k} · {n}</span>
        ))}
      </div>
    </div>
  );
}
