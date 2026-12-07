"use client";

import { ArrowRightIcon, CloseIcon, FileIcon } from "@/components/icons";
import type { QueuedFile } from "@/lib/types";

interface FileQueueProps {
  queue: QueuedFile[];
  maxBatchFiles: number;
  commonTargets: string[];
  targetExt: string;
  busy: boolean;
  onSelectTarget: (ext: string) => void;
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
  busy,
  onSelectTarget,
  onRemove,
  onClear,
  onConvert,
}: FileQueueProps) {
  return (
    <section className="mt-6 space-y-5">
      <div className="flex items-center justify-between">
        <span className="font-mono-tech text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
          Queue ({queue.length}/{maxBatchFiles})
        </span>
        {!busy && (
          <button
            type="button"
            onClick={onClear}
            className="font-mono-tech text-[11px] text-[var(--text-muted)] underline-offset-4 hover:text-[var(--text-primary)] hover:underline"
          >
            Clear all
          </button>
        )}
      </div>

      <ul className="divide-y divide-[var(--border-grid)] border border-[var(--border-grid)]">
        {queue.map((item) => (
          <li
            key={item.id}
            className="flex items-center justify-between gap-3 bg-[var(--surface-box)] px-3.5 py-2.5"
          >
            <div className="flex min-w-0 items-center gap-2.5">
              <FileIcon className="h-4 w-4 shrink-0 text-[var(--text-muted)]" />
              <span className="truncate text-sm text-[var(--text-primary)]">
                {item.file.name}
              </span>
              <span className="font-mono-tech shrink-0 text-[11px] text-[var(--text-muted)]">
                {formatBytes(item.file.size)}
              </span>
            </div>

            <div className="flex shrink-0 items-center gap-2">
              <span
                className={`font-mono-tech border px-1.5 py-0.5 text-[10px] uppercase ${
                  item.status === "ready"
                    ? "border-[var(--accent-border)] bg-[var(--accent-soft)] text-[var(--accent)]"
                    : item.status === "error"
                      ? "border-[var(--danger)] text-[var(--danger)]"
                      : "border-[var(--border-grid)] bg-[var(--surface-tile)] text-[var(--text-muted)]"
                }`}
              >
                {item.status === "queued" ? `.${item.ext}` : item.status}
              </span>
              {!busy && (
                <button
                  type="button"
                  onClick={() => onRemove(item.id)}
                  aria-label={`Remove ${item.file.name}`}
                  className="p-1 text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                >
                  <CloseIcon className="h-3.5 w-3.5" />
                </button>
              )}
            </div>
          </li>
        ))}
      </ul>

      <div className="flex flex-col justify-between gap-4 border border-[var(--border-grid)] bg-[var(--surface-box)] p-4 sm:flex-row sm:items-center">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-mono-tech text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
            Target
          </span>
          <ArrowRightIcon className="h-3.5 w-3.5 text-[var(--text-muted)]" />
          {commonTargets.length === 0 ? (
            <span className="font-mono-tech text-xs text-[var(--danger)]">
              No common target format for this mix
            </span>
          ) : (
            commonTargets.map((ext) => {
              const active = ext === targetExt;
              return (
                <button
                  key={ext}
                  type="button"
                  disabled={busy}
                  onClick={() => onSelectTarget(ext)}
                  className={`ease-blueprint font-mono-tech border px-2.5 py-1 text-xs uppercase transition-colors duration-150 ${
                    active
                      ? "border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--accent)]"
                      : "border-[var(--border-grid)] bg-[var(--surface-tile)] text-[var(--text-secondary)] hover:border-[var(--border-ink)]"
                  }`}
                >
                  .{ext}
                </button>
              );
            })
          )}
        </div>

        <button
          type="button"
          disabled={busy || commonTargets.length === 0}
          onClick={onConvert}
          className="ease-blueprint font-mono-tech inline-flex items-center justify-center gap-2 border border-[var(--border-strong)] bg-[var(--border-strong)] px-4 py-2 text-xs font-medium uppercase tracking-wider text-[var(--bg-primary)] transition-opacity duration-150 hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40"
        >
          {busy
            ? "Processing..."
            : queue.length > 1
              ? `Convert ${queue.length} → ZIP (.${targetExt})`
              : `Convert → .${targetExt}`}
        </button>
      </div>
    </section>
  );
}
