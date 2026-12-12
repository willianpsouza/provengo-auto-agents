"use client";
import type { ReactNode } from "react";

// Category icons (generic, correct — no risk of a wrong brand logo).
const CAT: Record<string, string> = {
  db: "M4 6c0 1.66 3.58 3 8 3s8-1.34 8-3-3.58-3-8-3-8 1.34-8 3zM4 6v12c0 1.66 3.58 3 8 3s8-1.34 8-3V6M4 12c0 1.66 3.58 3 8 3s8-1.34 8-3",
  cache: "M13 2 3 14h7l-1 8 10-12h-7z",
  proxy: "M4 5h16v6H4zM4 13h16v6H4zM8 8h.01M8 16h.01",
  queue: "M12 2l9 5-9 5-9-5zM3 12l9 5 9-5M3 17l9 5 9-5",
  lang: "M8 6l-6 6 6 6M16 6l6 6-6 6",
  container: "M21 8l-9-5-9 5 9 5 9-5zM3 8v8l9 5 9-5V8",
  obs: "M3 3v18h18M7 14l3-3 3 3 5-6",
  ai: "M12 2a5 5 0 0 1 5 5 4 4 0 0 1 0 8 5 5 0 0 1-10 0 4 4 0 0 1 0-8 5 5 0 0 1 5-5z",
  auth: "M15 7a4 4 0 1 0-3.9 5L9 14v2H7v2H4v-3l5.1-5.1A4 4 0 0 0 15 7z",
  search: "M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16zM21 21l-4.3-4.3",
  storage: "M4 7h16v4H4zM4 13h16v4H4zM8 9h.01M8 15h.01",
};

type Meta = { label: string; color: string; cat: string };
const TECH: Record<string, Meta> = {
  postgres: { label: "PostgreSQL", color: "#4169E1", cat: "db" },
  pgbouncer: { label: "PgBouncer", color: "#4169E1", cat: "db" },
  mysql: { label: "MySQL", color: "#4479A1", cat: "db" },
  mariadb: { label: "MariaDB", color: "#C0765A", cat: "db" },
  mongodb: { label: "MongoDB", color: "#47A248", cat: "db" },
  cassandra: { label: "Cassandra", color: "#1287B1", cat: "db" },
  scylladb: { label: "ScyllaDB", color: "#2CB3E6", cat: "db" },
  clickhouse: { label: "ClickHouse", color: "#FFCC01", cat: "db" },
  redis: { label: "Redis", color: "#DC382D", cat: "cache" },
  memcached: { label: "Memcached", color: "#1DA0A0", cat: "cache" },
  nginx: { label: "nginx", color: "#009639", cat: "proxy" },
  caddy: { label: "Caddy", color: "#1F88C0", cat: "proxy" },
  traefik: { label: "Traefik", color: "#24A1C1", cat: "proxy" },
  haproxy: { label: "HAProxy", color: "#7AC3D3", cat: "proxy" },
  envoy: { label: "Envoy", color: "#AC6199", cat: "proxy" },
  rabbitmq: { label: "RabbitMQ", color: "#FF6600", cat: "queue" },
  kafka: { label: "Kafka", color: "#808285", cat: "queue" },
  nats: { label: "NATS", color: "#27AAE1", cat: "queue" },
  elasticsearch: { label: "Elasticsearch", color: "#00BFB3", cat: "search" },
  opensearch: { label: "OpenSearch", color: "#005EB8", cat: "search" },
  minio: { label: "MinIO", color: "#C72E49", cat: "storage" },
  ollama: { label: "Ollama", color: "#CBD5E1", cat: "ai" },
  prometheus: { label: "Prometheus", color: "#E6522C", cat: "obs" },
  grafana: { label: "Grafana", color: "#F46800", cat: "obs" },
  keycloak: { label: "Keycloak", color: "#4D4D4D", cat: "auth" },
  docker: { label: "Docker", color: "#2496ED", cat: "container" },
  go: { label: "Go", color: "#00ADD8", cat: "lang" },
  node: { label: "Node.js", color: "#5FA04E", cat: "lang" },
  python: { label: "Python", color: "#4B8BBE", cat: "lang" },
  rust: { label: "Rust", color: "#CE8F6B", cat: "lang" },
  java: { label: "Java", color: "#E76F00", cat: "lang" },
};

function Icon({ cat, color }: { cat: string; color: string }): ReactNode {
  return (
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke={color}
      strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d={CAT[cat] || "M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20z"} />
    </svg>
  );
}

export function TechChip({ tech }: { tech: string }) {
  const m = TECH[tech] || { label: tech, color: "#94a3b8", cat: "" };
  return (
    <span className="tech-chip" style={{ color: m.color }}>
      <Icon cat={m.cat} color={m.color} />
      <span>{m.label}</span>
    </span>
  );
}

export function TechChips({ techs }: { techs: string[] }) {
  if (!techs?.length) return <span className="muted">—</span>;
  return (
    <span style={{ display: "inline-flex", flexWrap: "wrap", gap: 6 }}>
      {techs.map((t) => <TechChip key={t} tech={t} />)}
    </span>
  );
}
