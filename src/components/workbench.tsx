"use client";

import { useRef, useState, type DragEvent } from "react";

import { DownloadCard } from "@/components/download-card";
import { FileQueue } from "@/components/file-queue";
import { FormatsDrawer } from "@/components/formats-drawer";
import { GridIcon, UploadIcon } from "@/components/icons";
import { ThemeToggle } from "@/components/theme-toggle";
import { useWorkbench } from "@/lib/use-workbench";

export function Workbench() {
  const wb = useWorkbench();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const onDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragging(false);
    if (!wb.busy && e.dataTransfer.files?.length) {
      wb.addFiles(e.dataTransfer.files);
    }
  };

  const handleReset = () => {
    wb.resetAll();
    if (inputRef.current) inputRef.current.value = "";
  };

  return (
    <div className="mx-auto flex min-h-screen w-full max-w-3xl flex-col px-4 py-8 sm:px-6 sm:py-12">
      <header className="flex items-center justify-between border border-[var(--border-grid)] bg-[var(--surface-tile)] px-5 py-3.5">
        <div className="flex items-center gap-3">
          <span className="font-heading text-xl font-light tracking-tight text-[var(--text-primary)]">
            mOrph
          </span>
          <span className="font-mono-tech hidden items-center gap-1.5 border border-[var(--border-grid)] bg-[var(--surface-box)] px-2 py-0.5 text-[10px] uppercase tracking-wider text-[var(--text-muted)] sm:inline-flex">
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                wb.registryError
                  ? "bg-red-500"
                  : wb.formats
                    ? "bg-[var(--accent)]"
                    : "bg-[var(--text-muted)]"
              }`}
            />
            {wb.registryError
              ? "offline"
              : wb.formats
                ? `${wb.formats.converters.length} engines`
                : "booting"}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setDrawerOpen(true)}
            className="ease-blueprint font-mono-tech inline-flex h-8 items-center gap-1.5 border border-[var(--border-grid)] bg-[var(--surface-box)] px-2.5 text-xs text-[var(--text-secondary)] transition-colors duration-200 hover:border-[var(--border-ink)] hover:bg-[var(--surface-box-hover)] hover:text-[var(--text-primary)]"
          >
            <GridIcon className="h-3.5 w-3.5" />
            <span>Formats</span>
          </button>
          <ThemeToggle />
        </div>
      </header>

      <main className="mt-4 flex-1 border border-[var(--border-grid)] bg-[var(--surface-tile)] p-5 sm:p-8">
        <div className="flex flex-col justify-between gap-2 border-b border-[var(--border-grid)] pb-5 sm:flex-row sm:items-end">
          <div>
            <p className="font-mono-tech text-[11px] uppercase tracking-widest text-[var(--text-muted)]">
              Modular File Workbench
            </p>
            <h1 className="font-heading mt-1 text-xl font-normal tracking-tight text-[var(--text-primary)] sm:text-2xl">
              Drop files. Pick target. Gone in 5 minutes.
            </h1>
          </div>
          <p className="font-mono-tech text-[11px] text-[var(--text-muted)]">
            max {wb.formats?.limits.maxFileSizeMb ?? 25}MB · up to{" "}
            {wb.formats?.limits.maxBatchFiles ?? 10} files
          </p>
        </div>

        <div
          role="button"
          tabIndex={0}
          aria-label="Upload or drag and drop files to convert"
          onClick={() => !wb.busy && inputRef.current?.click()}
          onKeyDown={(e) => {
            if ((e.key === "Enter" || e.key === " ") && !wb.busy) {
              e.preventDefault();
              inputRef.current?.click();
            }
          }}
          onDragOver={(e) => {
            e.preventDefault();
            if (!wb.busy) setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          className={`ease-blueprint mt-6 flex cursor-pointer flex-col items-center justify-center border border-dashed px-6 py-10 text-center transition-colors duration-200 ${
            dragging
              ? "border-[var(--accent)] bg-[var(--accent-soft)]"
              : "border-[var(--border-ink)] bg-[var(--surface-box)] hover:border-[var(--accent)] hover:bg-[var(--surface-box-hover)]"
          } ${wb.busy ? "pointer-events-none opacity-60" : ""}`}
        >
          <input
            ref={inputRef}
            type="file"
            multiple
            accept={wb.acceptAttr}
            className="hidden"
            onChange={(e) => {
              if (e.target.files?.length) {
                wb.addFiles(e.target.files);
                e.target.value = "";
              }
            }}
          />
          <div className="flex h-10 w-10 items-center justify-center border border-[var(--border-grid)] bg-[var(--surface-tile)] text-[var(--accent)]">
            <UploadIcon className="h-4 w-4" />
          </div>
          <p className="mt-4 text-sm font-medium text-[var(--text-primary)]">
            {dragging
              ? "Release to queue files"
              : "Drop files here or click to browse"}
          </p>
          <p className="font-mono-tech mt-1.5 text-[11px] text-[var(--text-muted)]">
            PNG · JPG · WEBP · GIF · MD · TXT · HTML · CSV · JSON · DOCX
          </p>
        </div>

        {(wb.errorMsg || wb.registryError) && (
          <div
            role="alert"
            className="font-mono-tech mt-4 border border-[var(--danger)] bg-[var(--danger-soft)] px-4 py-2.5 text-xs text-[var(--danger)]"
          >
            {wb.errorMsg || `Registry error: ${wb.registryError}`}
          </div>
        )}

        {wb.queue.length > 0 && (
          <FileQueue
            queue={wb.queue}
            maxBatchFiles={wb.formats?.limits.maxBatchFiles ?? 10}
            commonTargets={wb.commonTargets}
            targetExt={wb.targetExt}
            busy={wb.busy}
            onSelectTarget={wb.setTargetExt}
            onRemove={wb.removeFile}
            onClear={handleReset}
            onConvert={wb.handleConvert}
          />
        )}

        {wb.result && (
          <DownloadCard result={wb.result} onReset={handleReset} />
        )}
      </main>

      <footer className="font-mono-tech mt-4 flex flex-wrap items-center justify-between gap-2 px-1 text-[11px] text-[var(--text-muted)]">
        <span>Zero-auth · Source purged immediately · Output TTL 05:00</span>
        <a
          href="https://vanrcg.tech"
          target="_blank"
          rel="noreferrer"
          className="underline-offset-4 hover:text-[var(--text-primary)] hover:underline"
        >
          vanrcg.tech
        </a>
      </footer>

      <FormatsDrawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        formats={wb.formats}
      />
    </div>
  );
}
