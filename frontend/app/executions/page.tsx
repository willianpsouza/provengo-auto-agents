import { api } from "@/lib/api";
import { ErrorBox, StatusBadge } from "../page";

export const dynamic = "force-dynamic";

export default async function Executions() {
  try {
    const execs = await api.executions();
    return (
      <>
        <h1>Executions</h1>
        <table>
          <thead><tr><th>Execution</th><th>Workflow</th><th>Status</th><th>Sensitivity</th><th>Requirement</th><th>Updated</th></tr></thead>
          <tbody>
            {execs.map((e) => (
              <tr key={e.execution_id}>
                <td className="mono"><a href={`/executions/${e.execution_id}`}>{e.execution_id.slice(0, 8)}</a></td>
                <td className="mono">{e.workflow_id}</td>
                <td><StatusBadge s={e.status} /></td>
                <td className="muted">{e.sensitivity}</td>
                <td className="muted">{e.requirement.slice(0, 60)}…</td>
                <td className="muted">{new Date(e.updated_at).toLocaleString()}</td>
              </tr>
            ))}
            {execs.length === 0 && <tr><td colSpan={6} className="muted">No executions yet.</td></tr>}
          </tbody>
        </table>
      </>
    );
  } catch (e) { return <ErrorBox e={e} />; }
}
