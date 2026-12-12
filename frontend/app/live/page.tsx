"use client";
import { useEffect, useRef, useState } from "react";

// Browser-reachable API base (host-mapped). Server-side base (api:8100) is not reachable
// from the browser, so the live stream uses the public host port.
const API = process.env.NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8100";

type Activity = {
  id: number; execution_id: string; ts: string; event_type: string;
  agent_id: string | null; provider_id: string | null; model_id: string | null;
  status: string | null;
};

export default function Live() {
  const [events, setEvents] = useState<Activity[]>([]);
  const [connected, setConnected] = useState(false);
  const seen = useRef<Set<number>>(new Set());

  useEffect(() => {
    const es = new EventSource(`${API}/api/v1/stream/events`);
    es.onopen = () => setConnected(true);
    es.onerror = () => setConnected(false);
    es.addEventListener("activity", (e: MessageEvent) => {
      const a: Activity = JSON.parse(e.data);
      if (seen.current.has(a.id)) return;
      seen.current.add(a.id);
      setEvents((prev) => [a, ...prev].slice(0, 200));
    });
    return () => es.close();
  }, []);

  function badge(s: string) {
    if (s.includes("start")) return "b-run";
    if (s.includes("done") || s.includes("complete")) return "b-ok";
    if (s.includes("correction") || s.includes("fix")) return "b-warn";
    return "b-run";
  }

  return (
    <>
      <div style={{ marginBottom: 14 }}>
        <span className={`badge ${connected ? "b-ok" : "b-bad"}`} style={{ fontSize: 12 }}>
          {connected ? "streaming" : "disconnected"}
        </span>
      </div>
      <p className="muted">Real-time feed of what agents are doing across all executions.
        Run <span className="mono">make council</span> or <span className="mono">make demo</span> and watch it fill.</p>
      <table>
        <thead><tr><th>Time</th><th>Event</th><th>Provider</th><th>Model</th><th>Status</th><th>Execution</th></tr></thead>
        <tbody>
          {events.map((a) => (
            <tr key={a.id}>
              <td className="muted mono">{new Date(a.ts).toLocaleTimeString()}</td>
              <td className="mono">{a.event_type}</td>
              <td>{a.provider_id ?? "—"}</td>
              <td className="muted mono">{a.model_id ?? "—"}</td>
              <td>{a.status && <span className={`badge ${badge(a.event_type)}`}>{a.status}</span>}</td>
              <td className="mono"><a href={`/executions/${a.execution_id}`}>{a.execution_id.slice(0, 8)}</a></td>
            </tr>
          ))}
          {events.length === 0 && <tr><td colSpan={6} className="muted">Waiting for activity…</td></tr>}
        </tbody>
      </table>
    </>
  );
}
