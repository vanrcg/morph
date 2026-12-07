"use client";

import { m } from "motion/react";

import type { QueuedFile } from "@/lib/types";

interface PipelineVisualizerProps {
  queue: QueuedFile[];
  targetExt: string;
  busy: boolean;
  hasResult: boolean;
}

export function PipelineVisualizer({
  queue,
  targetExt,
  busy,
  hasResult,
}: PipelineVisualizerProps) {
  const uniqueSources = Array.from(new Set(queue.map((q) => q.ext)));
  const sourceLabel =
    uniqueSources.length === 0
      ? "INPUT"
      : uniqueSources.length === 1
        ? `.${uniqueSources[0].toUpperCase()}`
        : `${queue.length} FILES`;

  const targetLabel =
    queue.length > 1
      ? `ZIP (.${targetExt.toUpperCase()})`
      : `.${targetExt.toUpperCase()}`;

  const phaseText = busy
    ? queue.some((q) => q.status === "uploading")
      ? "UPLOADING"
      : "TRANSFORMING"
    : hasResult
      ? "PURGED · READY"
      : queue.length > 0
        ? "ARMED"
        : "STANDBY";

  return (
    <div
      aria-label="Conversion pipeline status"
      className="mt-5 grid grid-cols-[auto_1fr_auto_1fr_auto] items-center gap-3 border-y border-[var(--border-grid)] py-3"
    >
      <div className="min-w-[68px]">
        <p className="font-mono-tech text-[10px] uppercase tracking-widest text-[var(--text-muted)]">
          Source
        </p>
        <m.p
          key={sourceLabel}
          initial={{ opacity: 0, y: 4 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.25, ease: [0.16, 1, 0.3, 1] }}
          className="font-mono-tech mt-0.5 text-xs font-medium text-[var(--text-primary)]"
        >
          {sourceLabel}
        </m.p>
      </div>

      {/* Left Track */}
      <div className="relative h-px overflow-hidden bg-[var(--border-grid)]">
        {(busy || hasResult) && (
          <m.div
            className="absolute inset-y-0 w-1/2 bg-[var(--accent)]"
            initial={{ x: "-100%" }}
            animate={busy ? { x: ["-100%", "200%"] } : { x: "0%", width: "100%" }}
            transition={
              busy
                ? { duration: 1.1, repeat: Infinity, ease: "linear" }
                : { duration: 0.4, ease: [0.16, 1, 0.3, 1] }
            }
          />
        )}
      </div>

      {/* Center mOrph Core */}
      <div className="px-2 text-center">
        <p className="font-heading text-xs font-light tracking-wide text-[var(--text-primary)]">
          m
          <m.span
            animate={
              busy
                ? { opacity: [1, 0.45, 1] }
                : { opacity: 1 }
            }
            transition={
              busy
                ? { duration: 1.2, repeat: Infinity, ease: "easeInOut" }
                : { duration: 0.2 }
            }
            className={
              busy || hasResult
                ? "text-[var(--accent)] transition-colors duration-300"
                : "text-[var(--text-primary)] transition-colors duration-300"
            }
          >
            O
          </m.span>
          rph
        </p>
        <p
          className={`font-mono-tech mt-0.5 text-[9px] uppercase tracking-[0.16em] ${
            busy || hasResult
              ? "text-[var(--accent)]"
              : "text-[var(--text-muted)]"
          }`}
        >
          {phaseText}
        </p>
      </div>

      {/* Right Track */}
      <div className="relative h-px overflow-hidden bg-[var(--border-grid)]">
        {(busy || hasResult) && (
          <m.div
            className="absolute inset-y-0 w-1/2 bg-[var(--accent)]"
            initial={{ x: "-100%" }}
            animate={busy ? { x: ["-100%", "200%"] } : { x: "0%", width: "100%" }}
            transition={
              busy
                ? { duration: 1.1, delay: 0.35, repeat: Infinity, ease: "linear" }
                : { duration: 0.4, ease: [0.16, 1, 0.3, 1] }
            }
          />
        )}
      </div>

      <div className="min-w-[68px] text-right">
        <p className="font-mono-tech text-[10px] uppercase tracking-widest text-[var(--text-muted)]">
          Target
        </p>
        <m.p
          key={targetLabel}
          initial={{ opacity: 0, y: 4 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.25, ease: [0.16, 1, 0.3, 1] }}
          className={`font-mono-tech mt-0.5 text-xs font-medium ${
            queue.length > 0 || hasResult
              ? "text-[var(--accent)]"
              : "text-[var(--text-muted)]"
          }`}
        >
          {targetLabel}
        </m.p>
      </div>
    </div>
  );
}
