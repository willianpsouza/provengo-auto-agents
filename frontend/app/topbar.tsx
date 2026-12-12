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
    const ping = () =>
      fetch(`${API_BROWSER}/api/v1/health`)
        .then((r) => alive && setUp(r.ok))
        .catch(() => alive && setUp(false));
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
