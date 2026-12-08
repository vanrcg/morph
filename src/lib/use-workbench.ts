"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import type {
  CompressionPreset,
  ConvertResponse,
  DpiOption,
  FormatsResponse,
  MarginOption,
  OrientationOption,
  PageSizeOption,
  QueuedFile,
} from "@/lib/types";

function getExtension(filename: string): string {
  const idx = filename.lastIndexOf(".");
  return idx > 0 ? filename.slice(idx + 1).toLowerCase() : "";
}

export function useWorkbench() {
  const [formats, setFormats] = useState<FormatsResponse | null>(null);
  const [registryError, setRegistryError] = useState<string | null>(null);
  const [queue, setQueue] = useState<QueuedFile[]>([]);
  const [targetExt, setTargetExt] = useState<string>("pdf");
  const [preset, setPreset] = useState<CompressionPreset>("balanced");
  const [pageSize, setPageSize] = useState<PageSizeOption>("fit");
  const [orientation, setOrientation] = useState<OrientationOption>("auto");
  const [margin, setMargin] = useState<MarginOption>("none");
  const [dpi, setDpi] = useState<DpiOption>(150);
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [result, setResult] = useState<ConvertResponse | null>(null);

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
            err instanceof Error
              ? err.message
              : "Couldn't reach the converter service",
          );
        }
      });
    return () => {
      active = false;
    };
  }, []);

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

  const activeConverters = useMemo(() => {
    if (!formats || queue.length === 0 || !targetExt) return [];
    return queue
      .map((item) =>
        formats.converters.find(
          (c) =>
            c.sourceExts.includes(item.ext) && c.targetExts.includes(targetExt),
        ),
      )
      .filter((c): c is NonNullable<typeof c> => Boolean(c));
  }, [formats, queue, targetExt]);

  const supportsCompression = useMemo(() => {
    if (activeConverters.length === 0 || activeConverters.length !== queue.length)
      return false;
    return activeConverters.every((c) =>
      Boolean(c.optionsSchema && "preset" in c.optionsSchema),
    );
  }, [activeConverters, queue.length]);

  const supportsPdfLayout = useMemo(() => {
    if (activeConverters.length === 0 || activeConverters.length !== queue.length)
      return false;
    return activeConverters.every((c) =>
      Boolean(c.optionsSchema && "pageSize" in c.optionsSchema),
    );
  }, [activeConverters, queue.length]);

  const supportsDpi = useMemo(() => {
    if (activeConverters.length === 0 || activeConverters.length !== queue.length)
      return false;
    return activeConverters.every((c) =>
      Boolean(c.optionsSchema && "dpi" in c.optionsSchema),
    );
  }, [activeConverters, queue.length]);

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

      const rejected: string[] = [];
      const accepted: QueuedFile[] = [];

      for (const file of Array.from(incoming)) {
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
          rejected.push(`up to ${maxFiles} files at once`);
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
  };

  const handleConvert = async () => {
    if (busy || queue.length === 0 || !targetExt) return;
    setBusy(true);
    setErrorMsg(null);
    setResult(null);

    try {
      const uploadedFiles: Array<{ key: string; filename: string }> = [];

      for (const item of queue) {
        setQueue((prev) =>
          prev.map((q) =>
            q.id === item.id
              ? { ...q, status: "uploading", error: undefined }
              : q,
          ),
        );
        const contentType = item.file.type || "application/octet-stream";
        const presignRes = await fetch("/api/storage/presign", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            filename: item.file.name,
            contentType,
            size: item.file.size,
          }),
        });
        const presignData = (await presignRes.json()) as {
          uploadUrl?: string;
          key?: string;
          error?: string;
        };
        if (!presignRes.ok || !presignData.uploadUrl || !presignData.key) {
          throw new Error(
            presignData.error ||
              `Couldn't upload ${item.file.name}. Please try again.`,
          );
        }

        const putRes = await fetch(presignData.uploadUrl, {
          method: "PUT",
          headers: { "Content-Type": contentType },
          body: item.file,
        });
        if (!putRes.ok) {
          throw new Error(
            `Couldn't upload ${item.file.name}. Please try again.`,
          );
        }
        uploadedFiles.push({ key: presignData.key, filename: item.file.name });
      }

      setQueue((prev) => prev.map((q) => ({ ...q, status: "converting" })));

      const options: Record<string, unknown> = {};
      if (supportsCompression) options.preset = preset;
      if (supportsDpi) options.dpi = dpi;
      if (supportsPdfLayout) {
        options.pageSize = pageSize;
        if (pageSize !== "fit") {
          options.orientation = orientation;
          options.margin = margin;
        }
      }

      const res = await fetch("/api/py/convert", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          files: uploadedFiles,
          targetExt,
          options: Object.keys(options).length > 0 ? options : undefined,
        }),
      });

      const data = (await res.json()) as ConvertResponse & { detail?: string };
      if (!res.ok) {
        throw new Error(data.detail || `Conversion failed (HTTP ${res.status})`);
      }

      setQueue((prev) => prev.map((q) => ({ ...q, status: "ready" })));
      setResult(data);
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

  return {
    formats,
    registryError,
    queue,
    targetExt,
    setTargetExt,
    preset,
    setPreset,
    pageSize,
    setPageSize,
    orientation,
    setOrientation,
    margin,
    setMargin,
    dpi,
    setDpi,
    supportsCompression,
    supportsPdfLayout,
    supportsDpi,
    commonTargets,
    acceptAttr,
    busy,
    errorMsg,
    result,
    addFiles,
    removeFile,
    resetAll,
    handleConvert,
  };
}
