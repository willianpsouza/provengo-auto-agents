"use client";
import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { API_BROWSER } from "@/lib/api";
import { titleFor } from "./nav";

export default function Topbar() {
  const path = usePathname();
  const [up, setUp] = useState<boolean | null>(null);

  useEffect(() => {
    let alive = true;
    let misses = 0; // only flip to "offline" after two misses in a row,
    //               so a single ping lost to a load spike doesn't flap the badge.
    const ping = async () => {
      try {
        const ctrl = new AbortController();
        const to = setTimeout(() => ctrl.abort(), 4000);
        const r = await fetch(`${API_BROWSER}/api/v1/health`, { signal: ctrl.signal });
        clearTimeout(to);
        if (!alive) return;
        if (r.ok) { misses = 0; setUp(true); }
        else if (++misses >= 2) setUp(false);
      } catch {
        if (alive && ++misses >= 2) setUp(false);
      }
    };
    ping();
    const t = setInterval(ping, 10000);
    return () => { alive = false; clearInterval(t); };
  }, []);

  const dot = up === null ? "var(--dim)" : up ? "var(--accent)" : "var(--bad)";
  const label = up === null ? "checking…" : up ? "API online" : "API offline";

  return (
    <header className="topbar">
      <div className="topbar-title">{titleFor(path)}</div>
      <div className="topbar-status">
        <span className="status-dot" style={{ background: dot }} />
        <span className="muted">{label}</span>
        <span className="topbar-sep" />
        <span className="mono muted">localhost:8100</span>
      </div>
    </header>
  );
}
