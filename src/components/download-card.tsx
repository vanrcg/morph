"use client";

import { useEffect, useState } from "react";

import { CheckIcon, CopyIcon, DownloadIcon } from "@/components/icons";
import type { ConvertResponse } from "@/lib/types";

interface DownloadCardProps {
  result: ConvertResponse;
  onReset: () => void;
}

function formatCountdown(seconds: number): string {
  const clamped = Math.max(0, seconds);
  const mins = Math.floor(clamped / 60);
  const secs = clamped % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function DownloadCard({ result, onReset }: DownloadCardProps) {
  const [secondsLeft, setSecondsLeft] = useState<number>(() =>
    Math.max(0, result.expiresAt - Math.floor(Date.now() / 1000)),
  );
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    const tick = () => {
      setSecondsLeft(
        Math.max(0, result.expiresAt - Math.floor(Date.now() / 1000)),
      );
    };
    tick();
    const timer = window.setInterval(tick, 1000);
    return () => window.clearInterval(timer);
  }, [result]);

  const isExpired = secondsLeft <= 0;
  const ttlPercent = Math.max(
    0,
    Math.min(100, (secondsLeft / result.ttlSeconds) * 100),
  );

  const copyDownloadLink = async () => {
    if (isExpired) return;
    await navigator.clipboard.writeText(
      `${window.location.origin}${result.downloadUrl}`,
    );
    setCopied(true);
    window.setTimeout(() => setCopied(false), 2000);
  };

  return (
    <section className="mt-6 border border-[var(--accent-border)] bg-[var(--surface-box)] p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="font-mono-tech text-[10px] uppercase tracking-widest text-[var(--accent)]">
            {isExpired ? "EXPIRED · PURGED" : "READY · SOURCE DELETED"}
          </p>
          <p className="mt-1 text-sm font-medium text-[var(--text-primary)]">
            {result.filename}
          </p>
        </div>
        <div className="text-right">
          <p className="font-mono-tech text-[10px] uppercase tracking-wider text-[var(--text-muted)]">
            Link TTL
          </p>
          <p
            className={`font-mono-tech text-lg font-medium tabular-nums ${
              isExpired ? "text-[var(--danger)]" : "text-[var(--accent)]"
            }`}
          >
            {formatCountdown(secondsLeft)}
          </p>
        </div>
      </div>

      <div className="mt-3 h-1 w-full bg-[var(--border-grid)]">
        <div
          className="h-full bg-[var(--accent)] transition-all duration-1000 ease-linear"
          style={{ width: `${ttlPercent}%` }}
        />
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-2.5">
        <a
          href={isExpired ? undefined : result.downloadUrl}
          download={result.filename}
          aria-disabled={isExpired}
          onClick={(e) => {
            if (isExpired) e.preventDefault();
          }}
          className={`font-mono-tech inline-flex items-center gap-2 border px-4 py-2 text-xs font-medium uppercase tracking-wider ${
            isExpired
              ? "pointer-events-none border-[var(--border-grid)] bg-[var(--surface-tile)] text-[var(--text-muted)]"
              : "border-[var(--accent)] bg-[var(--accent)] text-[#0c0a09] hover:opacity-90"
          }`}
        >
          <DownloadIcon className="h-3.5 w-3.5" />
          <span>{isExpired ? "Link Expired" : "Download"}</span>
        </a>

        <button
          type="button"
          disabled={isExpired}
          onClick={copyDownloadLink}
          className="font-mono-tech inline-flex items-center gap-1.5 border border-[var(--border-ink)] bg-[var(--surface-tile)] px-3 py-2 text-xs text-[var(--text-secondary)] hover:text-[var(--text-primary)] disabled:cursor-not-allowed disabled:opacity-40"
        >
          {copied ? (
            <>
              <CheckIcon className="h-3.5 w-3.5 text-[var(--accent)]" />
              <span>Copied</span>
            </>
          ) : (
            <>
              <CopyIcon className="h-3.5 w-3.5" />
              <span>Copy link</span>
            </>
          )}
        </button>

        <button
          type="button"
          onClick={onReset}
          className="font-mono-tech ml-auto text-xs text-[var(--text-muted)] hover:text-[var(--text-primary)]"
        >
          New job
        </button>
      </div>
    </section>
  );
}
