"use client";

import { AnimatePresence, m } from "motion/react";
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

  return (
    <AnimatePresence>
      {open && (
        <m.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.2 }}
          className="fixed inset-0 z-50 flex justify-end bg-black/50"
          role="dialog"
          aria-modal="true"
          aria-label="Supported conversion matrix"
          onClick={onClose}
        >
          <m.aside
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", stiffness: 380, damping: 36 }}
            className="flex h-full w-full max-w-md flex-col border-l border-[var(--border-grid)] bg-[var(--surface-tile)]"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-[var(--border-grid)] px-6 py-4">
              <div>
                <p className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[var(--text-muted)]">
                  All Formats
                </p>
                <h2 className="font-heading mt-0.5 text-base font-light text-[var(--text-primary)]">
                  Supported Conversions
                </h2>
              </div>
              <button
                type="button"
                onClick={onClose}
                aria-label="Close formats matrix"
                className="inline-flex h-8 w-8 items-center justify-center text-[var(--text-muted)] transition-colors hover:text-[var(--text-primary)]"
              >
                <CloseIcon className="h-4 w-4" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto px-6 py-4">
              {!formats ? (
                <p className="font-mono-tech text-xs text-[var(--text-muted)]">
                  Loading supported formats...
                </p>
              ) : (
                <div className="divide-y divide-[var(--border-grid)]">
                  {formats.converters.map((conv) => (
                    <div key={conv.id} className="py-4">
                      <div className="flex items-baseline justify-between gap-2">
                        <span className="text-sm font-normal text-[var(--text-primary)]">
                          {conv.label}
                        </span>
                        <span className="font-mono-tech text-[10px] uppercase tracking-widest text-[var(--text-muted)]">
                          {conv.category}
                        </span>
                      </div>
                      <div className="font-mono-tech mt-2 flex flex-wrap items-center gap-2 text-[11px] uppercase">
                        <span className="text-[var(--text-secondary)]">
                          {conv.sourceExts.map((e) => `.${e}`).join(" · ")}
                        </span>
                        <ArrowRightIcon className="h-3 w-3 text-[var(--accent)]" />
                        <span className="text-[var(--accent)]">
                          {conv.targetExts.map((e) => `.${e}`).join(" · ")}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="font-mono-tech border-t border-[var(--border-grid)] px-6 py-4 text-[11px] leading-relaxed text-[var(--text-muted)]">
              <p>
                Up to {formats?.limits.maxFileSizeMb ?? 25} MB per file ·{" "}
                {formats?.limits.maxBatchFiles ?? 10} files at once · 10
                conversions/hr
              </p>
              <p className="mt-1">
                Originals are deleted right away. Downloads expire after 5
                minutes.
              </p>
            </div>
          </m.aside>
        </m.div>
      )}
    </AnimatePresence>
  );
}
