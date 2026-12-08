"use client";

import { AnimatePresence, m } from "motion/react";

import { ArrowRightIcon, CloseIcon, FileIcon } from "@/components/icons";
import type { CompressionPreset, QueuedFile } from "@/lib/types";

const PRESETS: Array<{ id: CompressionPreset; label: string }> = [
  { id: "lossless", label: "Lossless" },
  { id: "balanced", label: "Balanced" },
  { id: "maximum", label: "Maximum" },
];

interface FileQueueProps {
  queue: QueuedFile[];
  maxBatchFiles: number;
  commonTargets: string[];
  targetExt: string;
  preset: CompressionPreset;
  maxSizeKb: string;
  supportsCompression: boolean;
  busy: boolean;
  onSelectTarget: (ext: string) => void;
  onSelectPreset: (preset: CompressionPreset) => void;
  onChangeMaxSizeKb: (value: string) => void;
  onRemove: (id: string) => void;
  onClear: () => void;
  onConvert: () => void;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function FileQueue({
  queue,
  maxBatchFiles,
  commonTargets,
  targetExt,
  preset,
  maxSizeKb,
  supportsCompression,
  busy,
  onSelectTarget,
  onSelectPreset,
  onChangeMaxSizeKb,
  onRemove,
  onClear,
  onConvert,
}: FileQueueProps) {
  const isSameFormat =
    queue.length > 0 &&
    queue.every(
      (item) =>
        item.ext === targetExt ||
        (item.ext === "jpeg" && targetExt === "jpg"),
    );
  return (
    <m.section
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, ease: [0.16, 1, 0.3, 1] }}
      className="mt-6 space-y-5"
    >
      <div className="flex items-center justify-between">
        <span className="font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[var(--text-muted)]">
          02 / Queue · {queue.length}/{maxBatchFiles}
        </span>
        {!busy && (
          <button
            type="button"
            onClick={onClear}
            className="font-mono-tech text-[11px] text-[var(--text-muted)] underline-offset-4 transition-colors hover:text-[var(--text-primary)] hover:underline"
          >
            Clear all
          </button>
        )}
      </div>

      <ul className="divide-y divide-[var(--border-grid)] border-y border-[var(--border-grid)]">
        <AnimatePresence initial={false}>
          {queue.map((item) => (
            <m.li
              key={item.id}
              layout
              initial={{ opacity: 0, x: -8 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 8, height: 0 }}
              transition={{ duration: 0.22, ease: [0.16, 1, 0.3, 1] }}
              className="flex items-center justify-between gap-3 py-2.5"
            >
              <div className="flex min-w-0 items-center gap-2.5">
                <FileIcon className="h-3.5 w-3.5 shrink-0 text-[var(--text-muted)]" />
                <span className="truncate text-sm text-[var(--text-primary)]">
                  {item.file.name}
                </span>
                <span className="font-mono-tech shrink-0 text-[11px] tabular-nums text-[var(--text-muted)]">
                  {formatBytes(item.file.size)}
                </span>
              </div>

              <div className="flex shrink-0 items-center gap-3">
                <span
                  className={`font-mono-tech text-[11px] uppercase tracking-wider ${
                    item.status === "ready" ||
                    item.status === "uploading" ||
                    item.status === "converting"
                      ? "text-[var(--accent)]"
                      : item.status === "error"
                        ? "text-[var(--danger)]"
                        : "text-[var(--text-muted)]"
                  }`}
                >
                  {item.status === "queued" ? `.${item.ext}` : item.status}
                </span>
                {!busy && (
                  <button
                    type="button"
                    onClick={() => onRemove(item.id)}
                    aria-label={`Remove ${item.file.name}`}
                    className="p-0.5 text-[var(--text-muted)] transition-colors hover:text-[var(--text-primary)]"
                  >
                    <CloseIcon className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
            </m.li>
          ))}
        </AnimatePresence>
      </ul>

      {supportsCompression && (
        <div className="flex flex-wrap items-center justify-between gap-3 border border-[var(--border-grid)] bg-[var(--surface-recessed)] px-3.5 py-2.5">
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[var(--text-muted)]">
              Compression
            </span>
            <div className="flex items-center border border-[var(--border-grid)] bg-[var(--surface-tile)]">
              {PRESETS.map((p) => {
                const active = preset === p.id;
                return (
                  <button
                    key={p.id}
                    type="button"
                    disabled={busy}
                    onClick={() => onSelectPreset(p.id)}
                    className={`font-mono-tech px-2.5 py-1 text-[11px] transition-colors ${
                      active
                        ? "bg-[var(--accent)] font-medium text-[#0c0a09]"
                        : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                    }`}
                  >
                    {p.label}
                  </button>
                );
              })}
            </div>
          </div>

          <label className="font-mono-tech flex items-center gap-2 text-[10px] uppercase tracking-[0.14em] text-[var(--text-muted)]">
            <span>Max KB</span>
            <input
              type="number"
              min={1}
              max={25600}
              inputMode="numeric"
              disabled={busy}
              value={maxSizeKb}
              onChange={(e) => onChangeMaxSizeKb(e.target.value)}
              placeholder="auto"
              className="w-20 border border-[var(--border-grid)] bg-[var(--surface-tile)] px-2 py-1 text-right text-[11px] tabular-nums text-[var(--text-primary)] outline-none transition-colors placeholder:text-[var(--text-muted)] focus:border-[var(--accent)]"
            />
          </label>
        </div>
      )}

      <div className="flex flex-col justify-between gap-4 pt-1 sm:flex-row sm:items-center">
        <div className="flex flex-wrap items-center gap-3">
          <span className="font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[var(--text-muted)]">
            Output
          </span>
          <ArrowRightIcon className="h-3 w-3 text-[var(--text-muted)]" />
          {commonTargets.length === 0 ? (
            <span className="font-mono-tech text-xs text-[var(--danger)]">
              No common target format for this mix
            </span>
          ) : (
            <div className="flex items-center gap-1">
              {commonTargets.map((ext) => {
                const active = ext === targetExt;
                return (
                  <button
                    key={ext}
                    type="button"
                    disabled={busy}
                    onClick={() => onSelectTarget(ext)}
                    className={`font-mono-tech relative px-2.5 py-1.5 text-xs uppercase tracking-wider transition-colors ${
                      active
                        ? "text-[var(--accent)]"
                        : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                    }`}
                  >
                    .{ext}
                    {active && (
                      <m.span
                        layoutId="morph-target-underline"
                        transition={{
                          type: "spring",
                          stiffness: 500,
                          damping: 35,
                        }}
                        className="absolute inset-x-1 bottom-0 h-[1.5px] bg-[var(--accent)]"
                      />
                    )}
                  </button>
                );
              })}
            </div>
          )}
        </div>

        <m.button
          type="button"
          whileTap={{ scale: 0.985 }}
          disabled={busy || commonTargets.length === 0}
          onClick={onConvert}
          className="ease-blueprint font-mono-tech inline-flex items-center justify-center gap-2 border border-[var(--border-strong)] bg-[var(--border-strong)] px-5 py-2.5 text-xs font-medium uppercase tracking-wider text-[var(--bg-primary)] transition-opacity duration-150 hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40"
        >
          {busy
            ? "Processing..."
            : queue.length > 1
              ? `${isSameFormat ? "Optimize" : "Convert"} ${queue.length} → ZIP (.${targetExt})`
              : `${isSameFormat ? "Optimize" : "Convert"} → .${targetExt}`}
        </m.button>
      </div>
    </m.section>
  );
}
