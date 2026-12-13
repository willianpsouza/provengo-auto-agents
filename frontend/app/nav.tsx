"use client";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

const I = (d: string): ReactNode => (
  <svg className="nav-ic" width="18" height="18" viewBox="0 0 24 24" fill="none"
    stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
    <path d={d} />
  </svg>
);

// [href, label, icon-path]
const NAV: [string, string, string][] = [
  ["/", "Overview", "M3 3h7v7H3zM14 3h7v7h-7zM14 14h7v7h-7zM3 14h7v7H3z"],
  ["/projects", "Projects", "M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"],
  ["/live", "Live Activity", "M3 12h4l2 6 4-14 2 8h6"],
  ["/providers", "Providers", "M4 4h16v6H4zM4 14h16v6H4zM8 7h.01M8 17h.01"],
  ["/agents", "Agents", "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21a8 8 0 0 1 16 0"],
  ["/workflows", "Workflows", "M6 3v12M6 15a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM18 9a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM18 6a9 9 0 0 1-9 9"],
  ["/executions", "Executions", "M5 3l14 9-14 9z"],
  ["/evaluations", "Evaluation Lab", "M9 3h6M10 3v6l-5 9a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-9V3"],
  ["/system", "System", "M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20M12 6v6l4 2"],
];

export function titleFor(path: string): string {
  const hit = [...NAV].reverse().find(([h]) =>
    h === "/" ? path === "/" : path.startsWith(h));
  return hit ? hit[1] : "ProvengoAutoAgents";
}

export default function Nav() {
  const path = usePathname();
  const isActive = (href: string) =>
    href === "/" ? path === "/" : path.startsWith(href);
  return (
    <nav className="nav">
      {NAV.map(([href, label, icon]) => (
        <a key={href} href={href} className={isActive(href) ? "active" : ""}>
          {I(icon)}
          <span>{label}</span>
        </a>
      ))}
    </nav>
  );
}
