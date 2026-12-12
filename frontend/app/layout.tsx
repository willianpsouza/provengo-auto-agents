import "./globals.css";
import type { ReactNode } from "react";

export const metadata = {
  title: "ProvengoAutoAgents",
  description: "Local Multi-Provider AI Agent Orchestration",
};

const nav = [
  ["/", "Overview"],
  ["/projects", "Projects"],
  ["/live", "Live Activity"],
  ["/providers", "Providers"],
  ["/agents", "Agents"],
  ["/workflows", "Workflows"],
  ["/executions", "Executions"],
  ["/evaluations", "Evaluation Lab"],
];

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <div className="layout">
          <aside className="sidebar">
            <div className="brand">Provengo<span>AutoAgents</span></div>
            <div className="tag">local · multi-provider</div>
            <nav className="nav">
              {nav.map(([href, label]) => (
                <a key={href} href={href}>{label}</a>
              ))}
            </nav>
          </aside>
          <main className="main">{children}</main>
        </div>
      </body>
    </html>
  );
}
