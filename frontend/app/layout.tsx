import "./globals.css";
import type { ReactNode } from "react";
import Nav from "./nav";

export const metadata = {
  title: "ProvengoAutoAgents",
  description: "Local Multi-Provider AI Agent Orchestration",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <div className="layout">
          <aside className="sidebar">
            <div className="brand">Provengo<span>AutoAgents</span></div>
            <div className="tag">local · multi-provider</div>
            <Nav />
          </aside>
          <main className="main">{children}</main>
        </div>
      </body>
    </html>
  );
}
