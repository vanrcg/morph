"use client";

import { AnimatePresence, m } from "motion/react";

import { ArrowRightIcon, CloseIcon, FileIcon } from "@/components/icons";
import type {
  CompressionPreset,
  DpiOption,
  MarginOption,
  OrientationOption,
  PageSizeOption,
  QueuedFile,
} from "@/lib/types";

const PRESETS: Array<{ id: CompressionPreset; label: string }> = [
  { id: "lossless", label: "Best quality" },
  { id: "balanced", label: "Balanced" },
  { id: "maximum", label: "Smallest file" },
];

const PAGE_SIZES: Array<{ id: PageSizeOption; label: string }> = [
  { id: "fit", label: "Fit image" },
  { id: "a4", label: "A4" },
  { id: "letter", label: "Letter" },
];

const ORIENTATIONS: Array<{ id: OrientationOption; label: string }> = [
  { id: "auto", label: "Auto" },
  { id: "portrait", label: "Portrait" },
  { id: "landscape", label: "Landscape" },
];

const MARGINS: Array<{ id: MarginOption; label: string }> = [
  { id: "none", label: "None" },
  { id: "small", label: "Small" },
  { id: "normal", label: "Normal" },
];

const DPIS: Array<{ id: DpiOption; label: string }> = [
  { id: 150, label: "Standard (150)" },
  { id: 200, label: "High (200)" },
  { id: 300, label: "Print (300)" },
];

interface FileQueueProps {
  queue: QueuedFile[];
  maxBatchFiles: number;
  commonTargets: string[];
  targetExt: string;
  preset: CompressionPreset;
  pageSize: PageSizeOption;
  orientation: OrientationOption;
  margin: MarginOption;
  dpi: DpiOption;
  supportsCompression: boolean;
  supportsPdfLayout: boolean;
  supportsDpi: boolean;
  busy: boolean;
  onSelectTarget: (ext: string) => void;
  onSelectPreset: (preset: CompressionPreset) => void;
  onSelectPageSize: (size: PageSizeOption) => void;
  onSelectOrientation: (orientation: OrientationOption) => void;
  onSelectMargin: (margin: MarginOption) => void;
  onSelectDpi: (dpi: DpiOption) => void;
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
  pageSize,
  orientation,
  margin,
  dpi,
  supportsCompression,
  supportsPdfLayout,
  supportsDpi,
  busy,
  onSelectTarget,
  onSelectPreset,
  onSelectPageSize,
  onSelectOrientation,
  onSelectMargin,
  onSelectDpi,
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
          02 / Files · {queue.length}/{maxBatchFiles}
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

      {(supportsCompression || supportsPdfLayout || supportsDpi) && (
        <div className="flex flex-wrap items-center gap-x-5 gap-y-2.5 border border-[var(--border-grid)] bg-[var(--surface-recessed)] px-3.5 py-2.5">
          {supportsPdfLayout && (
            <>
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono-tech text-[10px] uppercase tracking-[0.16em] text-[var(--text-muted)]">
                  Page size
                </span>
                <div className="flex items-center border border-[var(--border-grid)] bg-[var(--surface-tile)]">
                  {PAGE_SIZES.map((s) => (
                    <button
                      key={s.id}
                      type="button"
                      disabled={busy}
                      onClick={() => onSelectPageSize(s.id)}
                      className={`font-mono-tech px-2.5 py-1 text-[11px] transition-colors ${
                        pageSize === s.id
                          ? "bg-[var(--accent)] font-medium text-[#0c0a09]"
                          : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                      }`}
                    >
                      {s.label}
                    </button>
                  ))}
                </div>
              </div>

              {pageSize !== "fit" && (
                <>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono-tech text-[10px] uppercase tracking-[0.16em] text-[var(--text-muted)]">
                      Orientation
                    </span>
                    <div className="flex items-center border border-[var(--border-grid)] bg-[var(--surface-tile)]">
                      {ORIENTATIONS.map((o) => (
                        <button
                          key={o.id}
                          type="button"
                          disabled={busy}
                          onClick={() => onSelectOrientation(o.id)}
                          className={`font-mono-tech px-2.5 py-1 text-[11px] transition-colors ${
                            orientation === o.id
                              ? "bg-[var(--accent)] font-medium text-[#0c0a09]"
                              : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                          }`}
                        >
                          {o.label}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono-tech text-[10px] uppercase tracking-[0.16em] text-[var(--text-muted)]">
                      Margins
                    </span>
                    <div className="flex items-center border border-[var(--border-grid)] bg-[var(--surface-tile)]">
                      {MARGINS.map((mOpt) => (
                        <button
                          key={mOpt.id}
                          type="button"
                          disabled={busy}
                          onClick={() => onSelectMargin(mOpt.id)}
                          className={`font-mono-tech px-2.5 py-1 text-[11px] transition-colors ${
                            margin === mOpt.id
                              ? "bg-[var(--accent)] font-medium text-[#0c0a09]"
                              : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                          }`}
                        >
                          {mOpt.label}
                        </button>
                      ))}
                    </div>
                  </div>
                </>
              )}
            </>
          )}

          {supportsDpi && (
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono-tech text-[10px] uppercase tracking-[0.16em] text-[var(--text-muted)]">
                Resolution
              </span>
              <div className="flex items-center border border-[var(--border-grid)] bg-[var(--surface-tile)]">
                {DPIS.map((d) => (
                  <button
                    key={d.id}
                    type="button"
                    disabled={busy}
                    onClick={() => onSelectDpi(d.id)}
                    className={`font-mono-tech px-2.5 py-1 text-[11px] transition-colors ${
                      dpi === d.id
                        ? "bg-[var(--accent)] font-medium text-[#0c0a09]"
                        : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                    }`}
                  >
                    {d.label}
                  </button>
                ))}
              </div>
            </div>
          )}

          {supportsCompression && (
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono-tech text-[10px] uppercase tracking-[0.16em] text-[var(--text-muted)]">
                Quality
              </span>
              <div className="flex items-center border border-[var(--border-grid)] bg-[var(--surface-tile)]">
                {PRESETS.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    disabled={busy}
                    onClick={() => onSelectPreset(p.id)}
                    className={`font-mono-tech px-2.5 py-1 text-[11px] transition-colors ${
                      preset === p.id
                        ? "bg-[var(--accent)] font-medium text-[#0c0a09]"
                        : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                    }`}
                  >
                    {p.label}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      <div className="flex flex-col justify-between gap-4 pt-1 sm:flex-row sm:items-center">
        <div className="flex flex-wrap items-center gap-3">
          <span className="font-mono-tech text-[10px] uppercase tracking-[0.18em] text-[var(--text-muted)]">
            Convert to
          </span>
          <ArrowRightIcon className="h-3 w-3 text-[var(--text-muted)]" />
          {commonTargets.length === 0 ? (
            <span className="font-mono-tech text-xs text-[var(--danger)]">
              These files don&apos;t share a common output format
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
