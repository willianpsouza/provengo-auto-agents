"use client";
import { usePathname } from "next/navigation";

const NAV: [string, string][] = [
  ["/", "Overview"],
  ["/projects", "Projects"],
  ["/live", "Live Activity"],
  ["/providers", "Providers"],
  ["/agents", "Agents"],
  ["/workflows", "Workflows"],
  ["/executions", "Executions"],
  ["/evaluations", "Evaluation Lab"],
];

export default function Nav() {
  const path = usePathname();
  const isActive = (href: string) =>
    href === "/" ? path === "/" : path.startsWith(href);
  return (
    <nav className="nav">
      {NAV.map(([href, label]) => (
        <a key={href} href={href} className={isActive(href) ? "active" : ""}>
          {label}
        </a>
      ))}
    </nav>
  );
}
