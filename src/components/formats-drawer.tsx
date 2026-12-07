"use client";

import { useEffect } from "react";

import { ArrowRightIcon, CloseIcon } from "@/components/icons";
import type { FormatsResponse } from "@/lib/types";

interface FormatsDrawerProps {
  open: boolean;
  onClose: () => void;
  formats: FormatsResponse | null;
}

export function FormatsDrawer({ open, onClose, formats }: FormatsDrawerProps) {
  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-black/45"
      role="dialog"
      aria-modal="true"
      aria-label="Supported conversion matrix"
      onClick={onClose}
    >
      <aside
        className="flex h-full w-full max-w-md flex-col border-l border-[var(--border-grid)] bg-[var(--surface-tile)]"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-[var(--border-grid)] px-6 py-4">
          <div>
            <p className="font-mono-tech text-[11px] uppercase tracking-widest text-[var(--text-muted)]">
              Registry Matrix
            </p>
            <h2 className="font-heading mt-0.5 text-base font-medium text-[var(--text-primary)]">
              Supported Conversions
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close formats matrix"
            className="inline-flex h-8 w-8 items-center justify-center border border-[var(--border-grid)] bg-[var(--surface-box)] text-[var(--text-secondary)] hover:border-[var(--border-ink)] hover:text-[var(--text-primary)]"
          >
            <CloseIcon className="h-3.5 w-3.5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-6 py-5">
          {!formats ? (
            <p className="font-mono-tech text-xs text-[var(--text-muted)]">
              Loading converter registry...
            </p>
          ) : (
            <div className="space-y-4">
              {formats.converters.map((conv) => (
                <div
                  key={conv.id}
                  className="border border-[var(--border-grid)] bg-[var(--surface-box)] p-4"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-medium text-[var(--text-primary)]">
                      {conv.label}
                    </span>
                    <span className="font-mono-tech border border-[var(--border-ink)] px-1.5 py-0.5 text-[10px] uppercase text-[var(--text-muted)]">
                      {conv.category}
                    </span>
                  </div>
                  <div className="font-mono-tech mt-3 flex flex-wrap items-center gap-1.5 text-[11px]">
                    {conv.sourceExts.map((ext) => (
                      <span
                        key={`s-${ext}`}
                        className="border border-[var(--border-grid)] bg-[var(--surface-tile)] px-1.5 py-0.5 uppercase text-[var(--text-secondary)]"
                      >
                        .{ext}
                      </span>
                    ))}
                    <ArrowRightIcon className="mx-1 h-3 w-3 text-[var(--accent)]" />
                    {conv.targetExts.map((ext) => (
                      <span
                        key={`t-${ext}`}
                        className="border border-[var(--accent-border)] bg-[var(--accent-soft)] px-1.5 py-0.5 uppercase text-[var(--accent)]"
                      >
                        .{ext}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="font-mono-tech border-t border-[var(--border-grid)] bg-[var(--surface-box)] px-6 py-4 text-[11px] leading-relaxed text-[var(--text-muted)]">
          <p>
            Limits: {formats?.limits.maxFileSizeMb ?? 25} MB/file ·{" "}
            {formats?.limits.maxBatchFiles ?? 10} files/batch · 10 jobs/hr
          </p>
          <p className="mt-1">
            Retention: source purged immediately; download expires &amp; deletes
            in 05:00.
          </p>
        </div>
      </aside>
    </div>
  );
}
