"use client";

import { upload } from "@vercel/blob/client";
import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type DragEvent,
} from "react";

import { FormatsDrawer } from "@/components/formats-drawer";
import {
  ArrowRightIcon,
  CheckIcon,
  CloseIcon,
  CopyIcon,
  DownloadIcon,
  FileIcon,
  GridIcon,
  UploadIcon,
} from "@/components/icons";
import { ThemeToggle } from "@/components/theme-toggle";
import type {
  ConvertResponse,
  FormatsResponse,
  QueuedFile,
} from "@/lib/types";

function getExtension(filename: string): string {
  const idx = filename.lastIndexOf(".");
  return idx > 0 ? filename.slice(idx + 1).toLowerCase() : "";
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

export function Workbench() {
  const [formats, setFormats] = useState<FormatsResponse | null>(null);
  const [registryError, setRegistryError] = useState<string | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);

  const [queue, setQueue] = useState<QueuedFile[]>([]);
  const [targetExt, setTargetExt] = useState<string>("pdf");
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [result, setResult] = useState<ConvertResponse | null>(null);
  const [secondsLeft, setSecondsLeft] = useState<number>(0);
  const [copied, setCopied] = useState(false);

  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    let active = true;
    fetch("/api/py/formats")
      .then(async (res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json() as Promise<FormatsResponse>;
      })
      .then((data) => {
        if (active) setFormats(data);
      })
      .catch((err: unknown) => {
        if (active) {
          setRegistryError(
            err instanceof Error ? err.message : "Converter API unreachable",
          );
        }
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!result) return;
    const tick = () => {
      const remaining = Math.max(
        0,
        result.expiresAt - Math.floor(Date.now() / 1000),
      );
      setSecondsLeft(remaining);
    };
    tick();
    const timer = window.setInterval(tick, 1000);
    return () => window.clearInterval(timer);
  }, [result]);

  const commonTargets = useMemo(() => {
    if (!formats || queue.length === 0) return [];
    const targetSets = queue.map(
      (item) => new Set(formats.sources[item.ext] ?? []),
    );
    const first = Array.from(targetSets[0]);
    return first.filter((t) => targetSets.every((set) => set.has(t)));
  }, [formats, queue]);

  useEffect(() => {
    if (commonTargets.length === 0) return;
    if (!commonTargets.includes(targetExt)) {
      setTargetExt(commonTargets.includes("pdf") ? "pdf" : commonTargets[0]);
    }
  }, [commonTargets, targetExt]);

  const acceptAttr = useMemo(() => {
    if (!formats) return undefined;
    return Object.keys(formats.sources)
      .map((ext) => `.${ext}`)
      .join(",");
  }, [formats]);

  const addFiles = useCallback(
    (incoming: FileList | File[]) => {
      setErrorMsg(null);
      setResult(null);

      const maxFiles = formats?.limits.maxBatchFiles ?? 10;
      const maxSizeMb = formats?.limits.maxFileSizeMb ?? 25;
      const maxBytes = maxSizeMb * 1024 * 1024;
      const supportedSources = formats?.sources ?? {};

      const list = Array.from(incoming);
      const rejected: string[] = [];
      const accepted: QueuedFile[] = [];

      for (const file of list) {
        const ext = getExtension(file.name);
        if (formats && !supportedSources[ext]) {
          rejected.push(`${file.name} (unsupported .${ext || "unknown"})`);
          continue;
        }
        if (file.size > maxBytes) {
          rejected.push(`${file.name} (> ${maxSizeMb} MB)`);
          continue;
        }
        if (file.size === 0) {
          rejected.push(`${file.name} (empty file)`);
          continue;
        }
        accepted.push({
          id: `${file.name}-${file.size}-${crypto.randomUUID()}`,
          file,
          ext,
          status: "queued",
        });
      }

      setQueue((prev) => {
        const combined = [...prev, ...accepted];
        if (combined.length > maxFiles) {
          rejected.push(`batch capped at ${maxFiles} files`);
          return combined.slice(0, maxFiles);
        }
        return combined;
      });

      if (rejected.length > 0) {
        setErrorMsg(`Skipped: ${rejected.join(", ")}`);
      }
    },
    [formats],
  );

  const onDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragging(false);
    if (busy) return;
    if (e.dataTransfer.files?.length) {
      addFiles(e.dataTransfer.files);
    }
  };

  const removeFile = (id: string) => {
    if (busy) return;
    setQueue((prev) => prev.filter((item) => item.id !== id));
    setErrorMsg(null);
  };

  const resetAll = () => {
    if (busy) return;
    setQueue([]);
    setResult(null);
    setErrorMsg(null);
    setCopied(false);
    if (inputRef.current) inputRef.current.value = "";
  };

  const handleConvert = async () => {
    if (busy || queue.length === 0 || !targetExt) return;
    setBusy(true);
    setErrorMsg(null);
    setResult(null);

    try {
      const uploadedFiles: Array<{ url: string; filename: string }> = [];

      for (const item of queue) {
        setQueue((prev) =>
          prev.map((q) =>
            q.id === item.id ? { ...q, status: "uploading", error: undefined } : q,
          ),
        );
        const blob = await upload(item.file.name, item.file, {
          access: "public",
          handleUploadUrl: "/api/blob/upload",
        });
        uploadedFiles.push({ url: blob.url, filename: item.file.name });
      }

      setQueue((prev) =>
        prev.map((q) => ({ ...q, status: "converting" })),
      );

      const res = await fetch("/api/py/convert", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          files: uploadedFiles,
          targetExt,
        }),
      });

      const data = (await res.json()) as ConvertResponse & { detail?: string };
      if (!res.ok) {
        throw new Error(data.detail || `Conversion failed (HTTP ${res.status})`);
      }

      setQueue((prev) => prev.map((q) => ({ ...q, status: "ready" })));
      setResult(data);
      setSecondsLeft(
        Math.max(0, data.expiresAt - Math.floor(Date.now() / 1000)),
      );
    } catch (err: unknown) {
      const message =
        err instanceof Error ? err.message : "Conversion failed.";
      setErrorMsg(message);
      setQueue((prev) =>
        prev.map((q) => ({ ...q, status: "error", error: message })),
      );
    } finally {
      setBusy(false);
    }
  };

  const copyDownloadLink = async () => {
    if (!result || secondsLeft <= 0) return;
    const fullUrl = `${window.location.origin}${result.downloadUrl}`;
    await navigator.clipboard.writeText(fullUrl);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 2000);
  };

  const isExpired = result !== null && secondsLeft <= 0;
  const ttlPercent = result
    ? Math.max(0, Math.min(100, (secondsLeft / result.ttlSeconds) * 100))
    : 0;

  return (
    <div className="mx-auto flex min-h-screen w-full max-w-3xl flex-col px-4 py-8 sm:px-6 sm:py-12">
      {/* Top Blueprint Header */}
      <header className="flex items-center justify-between border border-[var(--border-grid)] bg-[var(--surface-tile)] px-5 py-3.5">
        <div className="flex items-center gap-3">
          <span className="font-heading text-xl font-light tracking-tight text-[var(--text-primary)]">
            mOrph
          </span>
          <span className="font-mono-tech hidden items-center gap-1.5 border border-[var(--border-grid)] bg-[var(--surface-box)] px-2 py-0.5 text-[10px] uppercase tracking-wider text-[var(--text-muted)] sm:inline-flex">
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                registryError
                  ? "bg-red-500"
                  : formats
                    ? "bg-[var(--accent)]"
                    : "bg-[var(--text-muted)]"
              }`}
            />
            {registryError
              ? "offline"
              : formats
                ? `${formats.converters.length} engines`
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

      {/* Main Workbench Canvas */}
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
            max {formats?.limits.maxFileSizeMb ?? 25}MB · up to{" "}
            {formats?.limits.maxBatchFiles ?? 10} files
          </p>
        </div>

        {/* Dropzone */}
        <div
          role="button"
          tabIndex={0}
          aria-label="Upload or drag and drop files to convert"
          onClick={() => !busy && inputRef.current?.click()}
          onKeyDown={(e) => {
            if ((e.key === "Enter" || e.key === " ") && !busy) {
              e.preventDefault();
              inputRef.current?.click();
            }
          }}
          onDragOver={(e) => {
            e.preventDefault();
            if (!busy) setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          className={`ease-blueprint mt-6 flex cursor-pointer flex-col items-center justify-center border border-dashed px-6 py-10 text-center transition-colors duration-200 ${
            dragging
              ? "border-[var(--accent)] bg-[var(--accent-soft)]"
              : "border-[var(--border-ink)] bg-[var(--surface-box)] hover:border-[var(--accent)] hover:bg-[var(--surface-box-hover)]"
          } ${busy ? "pointer-events-none opacity-60" : ""}`}
        >
          <input
            ref={inputRef}
            type="file"
            multiple
            accept={acceptAttr}
            className="hidden"
            onChange={(e) => {
              if (e.target.files?.length) {
                addFiles(e.target.files);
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

        {/* Error Banner */}
        {(errorMsg || registryError) && (
          <div
            role="alert"
            className="font-mono-tech mt-4 border border-[var(--danger)] bg-[var(--danger-soft)] px-4 py-2.5 text-xs text-[var(--danger)]"
          >
            {errorMsg || `Registry error: ${registryError}`}
          </div>
        )}

        {/* File Queue & Controls */}
        {queue.length > 0 && (
          <section className="mt-6 space-y-5">
            <div className="flex items-center justify-between">
              <span className="font-mono-tech text-[11px] uppercase tracking-wider text-[var(--text-muted)]">
                Queue ({queue.length}/{formats?.limits.maxBatchFiles ?? 10})
              </span>
              {!busy && (
                <button
                  type="button"
                  onClick={resetAll}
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
                        onClick={() => removeFile(item.id)}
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

            {/* Target Selector + Convert CTA */}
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
                        onClick={() => setTargetExt(ext)}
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
                onClick={handleConvert}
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
        )}

        {/* 5-Minute Ephemeral Download Card */}
        {result && (
          <section className="mt-6 border border-[var(--accent-border)] bg-[var(--surface-box)] p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="font-mono-tech text-[10px] uppercase tracking-widest text-[var(--accent)]">
                  {isExpired
                    ? "EXPIRED · PURGED"
                    : "READY · SOURCE DELETED"}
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
                    isExpired
                      ? "text-[var(--danger)]"
                      : "text-[var(--accent)]"
                  }`}
                >
                  {formatCountdown(secondsLeft)}
                </p>
              </div>
            </div>

            {/* TTL Progress Bar */}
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
                onClick={resetAll}
                className="font-mono-tech ml-auto text-xs text-[var(--text-muted)] hover:text-[var(--text-primary)]"
              >
                New job
              </button>
            </div>
          </section>
        )}
      </main>

      {/* Blueprint Footer */}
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
        formats={formats}
      />
    </div>
  );
}
