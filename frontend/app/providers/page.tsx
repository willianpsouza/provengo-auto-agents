import { api } from "@/lib/api";
import { ErrorBox } from "../page";

export const dynamic = "force-dynamic";

export default async function Providers() {
  try {
    const providers = await api.providers();
    return (
      <>
        <h1>Providers</h1>
        <table>
          <thead><tr><th>ID</th><th>Kind</th><th>Billing</th><th>Health</th><th>Latency</th><th>Detail</th></tr></thead>
          <tbody>
            {providers.map((p) => (
              <tr key={p.id}>
                <td className="mono">{p.id}</td>
                <td>{p.kind}</td>
                <td>{p.billing_mode}</td>
                <td><span className={`badge ${p.health.healthy ? "b-ok" : "b-bad"}`}>
                  {p.health.healthy ? "healthy" : "down"}</span></td>
                <td className="muted">{p.health.latency_ms ? `${p.health.latency_ms.toFixed(0)} ms` : "—"}</td>
                <td className="muted">{p.health.detail}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </>
    );
  } catch (e) { return <ErrorBox e={e} />; }
}
