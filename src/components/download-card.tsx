"use client";

import { m } from "motion/react";
import { useEffect, useState } from "react";

import { CheckIcon, CopyIcon, DownloadIcon } from "@/components/icons";
import type { ConvertResponse } from "@/lib/types";

interface DownloadCardProps {
  result: ConvertResponse;
  onReset: () => void;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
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
    <m.section
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: 6 }}
      transition={{ type: "spring", stiffness: 360, damping: 30 }}
      className="mt-6 border border-[var(--accent-border)] bg-[var(--surface-recessed)] p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[var(--accent)]">
            {isExpired
              ? "03 / Link expired · File deleted"
              : "03 / Ready to download"}
          </p>
          <p className="mt-1 text-sm font-medium text-[var(--text-primary)]">
            {result.filename}
          </p>
          {typeof result.inputBytes === "number" &&
            typeof result.outputBytes === "number" &&
            result.inputBytes > 0 && (
              <p className="font-mono-tech mt-1 text-[11px] tabular-nums text-[var(--text-muted)]">
                {formatBytes(result.inputBytes)} →{" "}
                {formatBytes(result.outputBytes)} ·{" "}
                {result.outputBytes === result.inputBytes ? (
                  <span>Already smallest size</span>
                ) : result.outputBytes < result.inputBytes ? (
                  <span className="text-[var(--accent)]">
                    -
                    {Math.round(
                      ((result.inputBytes - result.outputBytes) /
                        result.inputBytes) *
                        100,
                    )}
                    %
                  </span>
                ) : (
                  <span>
                    +
                    {Math.round(
                      ((result.outputBytes - result.inputBytes) /
                        result.inputBytes) *
                        100,
                    )}
                    %
                  </span>
                )}
              </p>
            )}
        </div>
        <div className="text-right">
          <p className="font-mono-tech text-[10px] uppercase tracking-wider text-[var(--text-muted)]">
            Expires in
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

      <div className="mt-3 h-[2px] w-full overflow-hidden bg-[var(--border-grid)]">
        <m.div
          className="h-full bg-[var(--accent)]"
          initial={{ width: "100%" }}
          animate={{ width: `${ttlPercent}%` }}
          transition={{ duration: 0.9, ease: "linear" }}
        />
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-3">
        <m.a
          whileTap={isExpired ? undefined : { scale: 0.985 }}
          href={isExpired ? undefined : result.downloadUrl}
          download={result.filename}
          aria-disabled={isExpired}
          onClick={(e) => {
            if (isExpired) e.preventDefault();
          }}
          className={`font-mono-tech inline-flex items-center gap-2 border px-4 py-2 text-xs font-medium uppercase tracking-wider transition-opacity ${
            isExpired
              ? "pointer-events-none border-[var(--border-grid)] bg-[var(--surface-tile)] text-[var(--text-muted)]"
              : "border-[var(--accent)] bg-[var(--accent)] text-[#0c0a09] hover:opacity-90"
          }`}
        >
          <DownloadIcon className="h-3.5 w-3.5" />
          <span>{isExpired ? "Link Expired" : "Download"}</span>
        </m.a>

        <button
          type="button"
          disabled={isExpired}
          onClick={copyDownloadLink}
          className="font-mono-tech inline-flex items-center gap-1.5 border border-[var(--border-ink)] bg-[var(--surface-tile)] px-3 py-2 text-xs text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)] disabled:cursor-not-allowed disabled:opacity-40"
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
          className="font-mono-tech ml-auto text-xs text-[var(--text-muted)] underline-offset-4 hover:text-[var(--text-primary)] hover:underline"
        >
          Convert more
        </button>
      </div>
    </m.section>
  );
}
