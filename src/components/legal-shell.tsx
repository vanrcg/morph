"use client";

import Link from "next/link";
import type { ReactNode } from "react";

import { CornerCrosshairs, DotCanvas } from "@/components/dot-canvas";
import { ThemeToggle } from "@/components/theme-toggle";

interface LegalShellProps {
  indexLabel: string;
  title: string;
  updatedAt: string;
  active: "terms" | "privacy";
  children: ReactNode;
}

export function LegalShell({
  indexLabel,
  title,
  updatedAt,
  active,
  children,
}: LegalShellProps) {
  return (
    <>
      <DotCanvas />
      <div className="mx-auto flex min-h-screen w-full max-w-3xl flex-col px-4 py-8 sm:px-6 sm:py-14">
        <header className="flex items-center justify-between px-1 pb-5">
          <div className="flex items-baseline gap-4">
            <Link
              href="/"
              className="font-heading text-2xl font-light tracking-[-0.03em] text-[var(--text-primary)] select-none transition-opacity hover:opacity-80"
            >
              m<span className="text-[var(--accent)]">O</span>rph
            </Link>
            <Link
              href="/"
              className="font-mono-tech text-[11px] text-[var(--text-muted)] transition-colors hover:text-[var(--text-primary)]"
            >
              ← Back to converter
            </Link>
          </div>

          <div className="flex items-center gap-3">
            <nav
              aria-label="Legal navigation"
              className="font-mono-tech flex items-center gap-3 text-xs"
            >
              <Link
                href="/terms"
                className={
                  active === "terms"
                    ? "text-[var(--accent)]"
                    : "text-[var(--text-muted)] transition-colors hover:text-[var(--text-primary)]"
                }
              >
                Terms
              </Link>
              <Link
                href="/privacy"
                className={
                  active === "privacy"
                    ? "text-[var(--accent)]"
                    : "text-[var(--text-muted)] transition-colors hover:text-[var(--text-primary)]"
                }
              >
                Privacy
              </Link>
            </nav>
            <ThemeToggle />
          </div>
        </header>

        <main className="relative flex-1 border border-[var(--border-grid)] bg-[var(--surface-tile)] p-5 sm:p-8">
          <CornerCrosshairs />

          <div className="flex flex-col justify-between gap-2 border-b border-[var(--border-grid)] pb-5 sm:flex-row sm:items-end">
            <div>
              <p className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[var(--text-muted)]">
                {indexLabel}
              </p>
              <h1 className="font-heading mt-1.5 text-xl font-light tracking-tight text-[var(--text-primary)] sm:text-2xl">
                {title}
              </h1>
            </div>
            <p className="font-mono-tech text-[11px] tabular-nums text-[var(--text-muted)]">
              Effective {updatedAt}
            </p>
          </div>

          <article className="mt-6 space-y-6 text-sm leading-relaxed text-[var(--text-secondary)]">
            {children}
          </article>
        </main>

        <footer className="font-mono-tech mt-5 flex flex-wrap items-center justify-between gap-2 px-1 text-[11px] text-[var(--text-muted)]">
          <span>No sign-up · Originals deleted right away · Downloads expire in 5 min</span>
          <div className="flex items-center gap-3">
            <Link
              href="/terms"
              className="underline-offset-4 transition-colors hover:text-[var(--text-primary)] hover:underline"
            >
              Terms
            </Link>
            <span aria-hidden="true">·</span>
            <Link
              href="/privacy"
              className="underline-offset-4 transition-colors hover:text-[var(--text-primary)] hover:underline"
            >
              Privacy
            </Link>
            <span aria-hidden="true">·</span>
            <a
              href="https://vanrcg.tech"
              target="_blank"
              rel="noreferrer"
              className="underline-offset-4 transition-colors hover:text-[var(--text-primary)] hover:underline"
            >
              vanrcg.tech
            </a>
          </div>
        </footer>
      </div>
    </>
  );
}
