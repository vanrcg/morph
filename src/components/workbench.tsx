"use client";

import { AnimatePresence, m } from "motion/react";
import Link from "next/link";
import { useRef, useState } from "react";

import { CornerCrosshairs, DotCanvas } from "@/components/dot-canvas";
import { DownloadCard } from "@/components/download-card";
import { DropChamber } from "@/components/drop-chamber";
import { FileQueue } from "@/components/file-queue";
import { FormatsDrawer } from "@/components/formats-drawer";
import { GridIcon } from "@/components/icons";
import { PipelineVisualizer } from "@/components/pipeline-visualizer";
import { ThemeToggle } from "@/components/theme-toggle";
import { useWorkbench } from "@/lib/use-workbench";

export function Workbench() {
  const wb = useWorkbench();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const handleReset = () => {
    wb.resetAll();
    if (inputRef.current) inputRef.current.value = "";
  };

  return (
    <>
      <DotCanvas />
      <div className="mx-auto flex min-h-screen w-full max-w-3xl flex-col px-4 py-8 sm:px-6 sm:py-14">
        <m.header
          initial={{ opacity: 0, y: -8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.45, ease: [0.16, 1, 0.3, 1] }}
          className="flex items-center justify-between px-1 pb-5"
        >
          <div className="flex items-baseline gap-4">
            <span className="font-heading text-2xl font-light tracking-[-0.03em] text-[var(--text-primary)] select-none">
              m
              <m.span
                animate={wb.busy ? { opacity: [1, 0.4, 1] } : { opacity: 1 }}
                transition={
                  wb.busy
                    ? { duration: 1.3, repeat: Infinity, ease: "easeInOut" }
                    : { duration: 0.25 }
                }
                className={
                  wb.busy
                    ? "text-[var(--accent)] transition-colors duration-300"
                    : "text-[var(--text-primary)] transition-colors duration-300"
                }
              >
                O
              </m.span>
              rph
            </span>
            <span className="font-mono-tech hidden text-[11px] text-[var(--text-muted)] sm:inline">
              {wb.registryError
                ? "Offline"
                : wb.formats
                  ? `${wb.formats.converters.length} tools ready`
                  : "Connecting..."}
            </span>
          </div>

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setDrawerOpen(true)}
              className="ease-blueprint font-mono-tech inline-flex h-8 items-center gap-1.5 px-2 text-xs text-[var(--text-muted)] transition-colors duration-200 hover:text-[var(--text-primary)]"
            >
              <GridIcon className="h-3.5 w-3.5" />
              <span>Formats</span>
            </button>
            <ThemeToggle />
          </div>
        </m.header>

        <m.main
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.05, ease: [0.16, 1, 0.3, 1] }}
          className="relative flex-1 border border-[var(--border-grid)] bg-[var(--surface-tile)] p-5 sm:p-8"
        >
          <CornerCrosshairs />

          <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-end">
            <div>
              <p className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-[var(--text-muted)]">
                01 / File Converter
              </p>
              <h1 className="font-heading mt-1.5 text-xl font-light tracking-tight text-[var(--text-primary)] sm:text-2xl">
                Drop your files. Pick a format. Deleted in 5 minutes.
              </h1>
            </div>
            <p className="font-mono-tech text-[11px] tabular-nums text-[var(--text-muted)]">
              {wb.formats?.limits.maxFileSizeMb ?? 25}MB max ·{" "}
              {wb.formats?.limits.maxBatchFiles ?? 10} files
            </p>
          </div>

          <PipelineVisualizer
            queue={wb.queue}
            targetExt={wb.targetExt}
            busy={wb.busy}
            hasResult={wb.result !== null}
          />

          <DropChamber
            inputRef={inputRef}
            acceptAttr={wb.acceptAttr}
            busy={wb.busy}
            onFiles={wb.addFiles}
          />

          <p className="font-mono-tech mt-2.5 text-center text-[10px] text-[var(--text-muted)]">
            By converting files you agree to our{" "}
            <Link
              href="/terms"
              className="underline decoration-[var(--border-ink)] underline-offset-4 transition-colors hover:text-[var(--text-primary)]"
            >
              Terms
            </Link>{" "}
            &amp;{" "}
            <Link
              href="/privacy"
              className="underline decoration-[var(--border-ink)] underline-offset-4 transition-colors hover:text-[var(--text-primary)]"
            >
              Privacy Policy
            </Link>
            .
          </p>

          <AnimatePresence>
            {(wb.errorMsg || wb.registryError) && (
              <m.div
                role="alert"
                initial={{ opacity: 0, y: -4 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -4 }}
                transition={{ duration: 0.2 }}
                className="font-mono-tech mt-4 border-l-2 border-[var(--danger)] bg-[var(--danger-soft)] px-4 py-2.5 text-xs text-[var(--danger)]"
              >
                {wb.errorMsg || `Couldn't connect: ${wb.registryError}`}
              </m.div>
            )}
          </AnimatePresence>

          {wb.queue.length > 0 && (
            <FileQueue
              queue={wb.queue}
              maxBatchFiles={wb.formats?.limits.maxBatchFiles ?? 10}
              commonTargets={wb.commonTargets}
              targetExt={wb.targetExt}
              preset={wb.preset}
              pageSize={wb.pageSize}
              orientation={wb.orientation}
              margin={wb.margin}
              dpi={wb.dpi}
              supportsCompression={wb.supportsCompression}
              supportsPdfLayout={wb.supportsPdfLayout}
              supportsDpi={wb.supportsDpi}
              busy={wb.busy}
              onSelectTarget={wb.setTargetExt}
              onSelectPreset={wb.setPreset}
              onSelectPageSize={wb.setPageSize}
              onSelectOrientation={wb.setOrientation}
              onSelectMargin={wb.setMargin}
              onSelectDpi={wb.setDpi}
              onRemove={wb.removeFile}
              onClear={handleReset}
              onConvert={wb.handleConvert}
            />
          )}

          <AnimatePresence>
            {wb.result && (
              <DownloadCard result={wb.result} onReset={handleReset} />
            )}
          </AnimatePresence>
        </m.main>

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

        <FormatsDrawer
          open={drawerOpen}
          onClose={() => setDrawerOpen(false)}
          formats={wb.formats}
        />
      </div>
    </>
  );
}
