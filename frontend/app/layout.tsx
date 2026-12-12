import "./globals.css";
import type { ReactNode } from "react";
import Nav from "./nav";
import Topbar from "./topbar";

export const metadata = {
  title: "ProvengoAutoAgents",
  description: "Local Multi-Provider AI Agent Orchestration",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <div className="shell">
          <div className="shell-body">
            <aside className="sidebar">
              <a className="brand-bar" href="/">
                <span className="brand-mark">P</span>
                <span className="brand-text">
                  <span className="brand">Provengo<span>AA</span></span>
                  <span className="tag">Agent Orchestration</span>
                </span>
              </a>
              <Nav />
              <div className="side-foot">
                <span className="mono muted">local · multi-provider</span>
              </div>
            </aside>
            <div className="content">
              <Topbar />
              <main className="main">{children}</main>
            </div>
          </div>
          <footer className="statusbar">
            <div className="sb-left">
              <a href="https://github.com/willianpsouza/provengo-auto-agents"
                 target="_blank" rel="noopener noreferrer">provengo-auto-agents</a>
              <span className="muted">Apache-2.0</span>
            </div>
            <div className="sb-right muted mono">PAA · local-first</div>
          </footer>
        </div>
      </body>
    </html>
  );
}
