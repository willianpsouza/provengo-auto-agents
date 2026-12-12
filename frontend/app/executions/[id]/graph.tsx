"use client";
import type { ExecutionDetail } from "@/lib/api";

type Node = { id: string; label: string; sub?: string; tone: "ok" | "warn" | "idle" };
type Layer = { title: string; nodes: Node[] };

// Derive the run topology from the artifacts + workflow, so the picture matches what actually ran.
function layersFor(exe: ExecutionDetail): Layer[] {
  const kinds = exe.artifacts.map((a) => a.kind);
  const has = (re: RegExp) => kinds.some((k) => re.test(k));
  const ok: Node["tone"] = "ok";

  if (has(/^debate:/)) {
    const byRound = new Map<number, Node[]>();
    for (const k of kinds) {
      const m = k.match(/^debate:(.+):r(\d+)$/);
      if (!m) continue;
      const r = Number(m[2]);
      if (!byRound.has(r)) byRound.set(r, []);
      byRound.get(r)!.push({ id: k, label: m[1], sub: `round ${r}`, tone: ok });
    }
    const layers: Layer[] = [...byRound.keys()].sort((a, b) => a - b)
      .map((r) => ({ title: `Round ${r}`, nodes: byRound.get(r)! }));
    layers.push({ title: "Arbiter", nodes: [{ id: "cons", label: "consolidation", tone: ok }] });
    return layers;
  }

  if (has(/^participant:/)) {
    const parts = kinds.filter((k) => k.startsWith("participant:"))
      .map((k) => ({ id: k, label: k.replace("participant:", ""), tone: ok }));
    return [
      { title: "Participants (isolated)", nodes: parts },
      { title: "Consolidation", nodes: [{ id: "cons", label: "arbiter", tone: ok }] },
    ];
  }

  if (has(/^subtask:/) || has(/^deliverable$/)) {
    const subs = kinds.filter((k) => k.startsWith("subtask:"))
      .map((k) => ({ id: k, label: k.replace("subtask:", ""), tone: ok }));
    return [
      { title: "Planner", nodes: [{ id: "plan", label: "decompose", tone: ok }] },
      { title: "Workers (parallel)", nodes: subs },
      { title: "Aggregator", nodes: [{ id: "agg", label: "deliverable", tone: ok }] },
    ];
  }

  // Fallback: a chain from the distinct agents seen in the event stream, in order.
  const seen: string[] = [];
  for (const ev of exe.events) {
    const a = ev.agent_id;
    if (a && !seen.includes(a)) seen.push(a);
  }
  return (seen.length ? seen : ["run"]).map((a) => ({
    title: "", nodes: [{ id: a, label: a, tone: ok }],
  }));
}

const TONE: Record<Node["tone"], { bg: string; bd: string; fg: string }> = {
  ok: { bg: "rgba(16,185,129,.12)", bd: "#10b981", fg: "#34d399" },
  warn: { bg: "rgba(245,158,11,.12)", bd: "#f59e0b", fg: "#fbbf24" },
  idle: { bg: "rgba(71,85,105,.15)", bd: "#475569", fg: "#94a3b8" },
};

export function ExecGraph({ exe }: { exe: ExecutionDetail }) {
  const endTone: Node["tone"] = exe.status === "COMPLETED" ? "ok"
    : exe.status === "CANCELLED" || exe.status === "FAILED" ? "warn" : "idle";
  const layers: Layer[] = [
    { title: "", nodes: [{ id: "__start", label: "START", tone: "idle" }] },
    ...layersFor(exe),
    { title: "", nodes: [{ id: "__end", label: exe.status, tone: endTone }] },
  ];

  const COL_W = 180, NODE_H = 46, NODE_W = 150, GAP_Y = 16, PAD = 24, HEAD = 22;
  const maxRows = Math.max(...layers.map((l) => l.nodes.length));
  const laneH = maxRows * (NODE_H + GAP_Y);
  const width = PAD * 2 + layers.length * COL_W - (COL_W - NODE_W);
  const height = PAD * 2 + HEAD + laneH;

  const colX = (i: number) => PAD + i * COL_W;
  const nodeY = (li: number, ni: number) => {
    const n = layers[li].nodes.length;
    const top = PAD + HEAD + (laneH - n * (NODE_H + GAP_Y)) / 2;
    return top + ni * (NODE_H + GAP_Y);
  };

  const edges: { x1: number; y1: number; x2: number; y2: number }[] = [];
  for (let i = 0; i < layers.length - 1; i++) {
    layers[i].nodes.forEach((_, a) => layers[i + 1].nodes.forEach((__, b) => {
      edges.push({
        x1: colX(i) + NODE_W, y1: nodeY(i, a) + NODE_H / 2,
        x2: colX(i + 1), y2: nodeY(i + 1, b) + NODE_H / 2,
      });
    }));
  }

  return (
    <div className="card" style={{ overflowX: "auto", padding: 16 }}>
      <svg width={width} height={height} role="img" aria-label="execution graph"
        style={{ maxWidth: "100%" }}>
        {edges.map((e, i) => (
          <path key={i} d={`M${e.x1},${e.y1} C${e.x1 + 40},${e.y1} ${e.x2 - 40},${e.y2} ${e.x2},${e.y2}`}
            fill="none" stroke="#243247" strokeWidth={1.5} />
        ))}
        {layers.map((l, li) => (
          <g key={li}>
            {l.title && (
              <text x={colX(li) + NODE_W / 2} y={PAD + 6} textAnchor="middle"
                fill="#64748b" fontSize={11} fontFamily="ui-monospace,monospace">
                {l.title}
              </text>
            )}
            {l.nodes.map((n, ni) => {
              const t = TONE[n.tone];
              return (
                <g key={n.id} transform={`translate(${colX(li)},${nodeY(li, ni)})`}>
                  <rect width={NODE_W} height={NODE_H} rx={9} fill={t.bg} stroke={t.bd} strokeWidth={1.4} />
                  <text x={NODE_W / 2} y={n.sub ? 20 : 28} textAnchor="middle" fill={t.fg}
                    fontSize={13} fontWeight={600} fontFamily="ui-sans-serif,system-ui">
                    {n.label.length > 18 ? n.label.slice(0, 17) + "…" : n.label}
                  </text>
                  {n.sub && (
                    <text x={NODE_W / 2} y={35} textAnchor="middle" fill="#64748b"
                      fontSize={10} fontFamily="ui-monospace,monospace">{n.sub}</text>
                  )}
                </g>
              );
            })}
          </g>
        ))}
      </svg>
    </div>
  );
}
