import { api } from "@/lib/api";
import { ErrorBox } from "../page";

export const dynamic = "force-dynamic";

export default async function Agents() {
  try {
    const agents = await api.agents();
    return (
      <>
        <h1>Agent Registry</h1>
        <table>
          <thead><tr><th>ID</th><th>Name</th><th>Version</th><th>Provider</th><th>Model</th><th>Temp</th><th>Status</th></tr></thead>
          <tbody>
            {agents.map((a) => (
              <tr key={a.id}>
                <td className="mono">{a.id}</td>
                <td>{a.name}</td>
                <td className="muted">{a.version}</td>
                <td>{a.model.provider}</td>
                <td className="mono">{a.model.model ?? "—"}</td>
                <td className="muted">{a.model.temperature}</td>
                <td><span className={`badge ${a.enabled ? "b-ok" : "b-bad"}`}>
                  {a.enabled ? "enabled" : "disabled"}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </>
    );
  } catch (e) { return <ErrorBox e={e} />; }
}
