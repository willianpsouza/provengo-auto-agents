import { api, type WorkflowGraph } from "@/lib/api";
import { ErrorBox } from "../page";

export const dynamic = "force-dynamic";

function layout(g: WorkflowGraph) {
  // Depth = longest path from "start"; nodes share a column by depth, stacked vertically.
  const depth: Record<string, number> = {};
  g.nodes.forEach((n) => (depth[n] = 0));
  for (let i = 0; i < g.nodes.length; i++)
    for (const [a, b] of g.edges) depth[b] = Math.max(depth[b], depth[a] + 1);
  const cols: Record<number, string[]> = {};
  for (const n of g.nodes) (cols[depth[n]] ??= []).push(n);
  const pos: Record<string, { x: number; y: number }> = {};
  const COLW = 150, ROWH = 64;
  for (const [d, ns] of Object.entries(cols))
    ns.forEach((n, i) => (pos[n] = { x: 30 + Number(d) * COLW, y: 30 + i * ROWH }));
  const maxDepth = Math.max(...Object.values(depth));
  const maxRows = Math.max(...Object.values(cols).map((c) => c.length));
  return { pos, w: 60 + maxDepth * COLW + 100, h: 60 + maxRows * ROWH };
}

function Graph({ g }: { g: WorkflowGraph }) {
  const { pos, w, h } = layout(g);
  return (
    <svg width="100%" viewBox={`0 0 ${w} ${h}`} style={{ background: "#0b1120", borderRadius: 12, border: "1px solid rgba(100,116,139,0.22)" }}>
      {g.edges.map(([a, b], i) => {
        const p = pos[a], q = pos[b];
        return <line key={i} x1={p.x + 56} y1={p.y + 14} x2={q.x} y2={q.y + 14}
          stroke="#475569" strokeWidth={1.5} markerEnd="url(#arrow)" />;
      })}
      <defs>
        <marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">
          <path d="M0,0 L7,3 L0,6 Z" fill="#475569" />
        </marker>
      </defs>
      {g.nodes.map((n) => {
        const p = pos[n];
        const accent = ["start", "end"].includes(n);
        return (
          <g key={n}>
            <rect x={p.x} y={p.y} width={112} height={28} rx={8}
              fill={accent ? "rgba(16,185,129,0.14)" : "#1e293b"}
              stroke={accent ? "#34d399" : "#475569"} strokeWidth={accent ? 1.5 : 1} />
            <text x={p.x + 56} y={p.y + 18} textAnchor="middle" fontSize={12} fill="#f1f5f9">{n}</text>
          </g>
        );
      })}
    </svg>
  );
}

export default async function Workflows() {
  try {
    const wfs = await api.workflows();
    return (
      <>
        {wfs.map((g) => (
          <div key={g.id} style={{ marginBottom: 28 }}>
            <h2 style={{ marginBottom: 8 }}>{g.id}</h2>
            <Graph g={g} />
          </div>
        ))}
      </>
    );
  } catch (e) { return <ErrorBox e={e} />; }
}
