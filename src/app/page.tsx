"use client";

import { useEffect, useState } from "react";

type HealthState =
  | { status: "checking" }
  | { status: "ok"; service: string }
  | { status: "error"; message: string };

export default function HomePage() {
  const [health, setHealth] = useState<HealthState>({ status: "checking" });

  useEffect(() => {
    let active = true;
    fetch("/api/py/health")
      .then(async (res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json() as Promise<{ status: string; service: string }>;
      })
      .then((data) => {
        if (active) setHealth({ status: "ok", service: data.service });
      })
      .catch((err: unknown) => {
        if (active) {
          setHealth({
            status: "error",
            message: err instanceof Error ? err.message : "unreachable",
          });
        }
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <main className="mx-auto flex min-h-screen max-w-3xl flex-col justify-center px-6 py-16">
      <section className="border border-[var(--border-grid)] bg-[var(--surface-tile)] p-8">
        <div className="flex items-center justify-between border-b border-[var(--border-grid)] pb-4">
          <span
            className="text-sm font-medium tracking-tight text-[var(--text-primary)]"
            style={{ fontFamily: "var(--font-mono)" }}
          >
            {"// morph"}
          </span>
          <span
            className="border border-[var(--border-ink)] bg-[var(--surface-box)] px-2.5 py-0.5 text-xs text-[var(--text-muted)]"
            style={{ fontFamily: "var(--font-mono)" }}
          >
            M0 · SKELETON
          </span>
        </div>

        <h1
          className="mt-6 text-2xl font-semibold tracking-tight text-[var(--text-primary)]"
          style={{ fontFamily: "var(--font-heading)" }}
        >
          Modular file-to-file conversion workbench
        </h1>
        <p className="mt-2 text-sm text-[var(--text-muted)]">
          Next.js App Router + Python FastAPI on Vercel with 5-minute ephemeral
          downloads.
        </p>

        <div
          className="mt-6 flex items-center justify-between border border-[var(--border-grid)] bg-[var(--surface-box)] px-4 py-3 text-xs"
          style={{ fontFamily: "var(--font-mono)" }}
        >
          <span className="text-[var(--text-muted)]">GET /api/py/health</span>
          {health.status === "checking" && (
            <span className="text-[var(--text-muted)]">checking...</span>
          )}
          {health.status === "ok" && (
            <span className="text-[var(--accent)]">
              200 OK · {health.service}
            </span>
          )}
          {health.status === "error" && (
            <span className="text-red-400">offline ({health.message})</span>
          )}
        </div>
      </section>
    </main>
  );
}
