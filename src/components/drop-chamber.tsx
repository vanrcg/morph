"use client";

import { m } from "motion/react";
import { useState, type DragEvent, type RefObject } from "react";

import { UploadIcon } from "@/components/icons";

interface DropChamberProps {
  inputRef: RefObject<HTMLInputElement | null>;
  acceptAttr?: string;
  busy: boolean;
  onFiles: (files: FileList | File[]) => void;
}

export function DropChamber({
  inputRef,
  acceptAttr,
  busy,
  onFiles,
}: DropChamberProps) {
  const [dragging, setDragging] = useState(false);

  const onDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragging(false);
    if (!busy && e.dataTransfer.files?.length) {
      onFiles(e.dataTransfer.files);
    }
  };

  return (
    <m.div
      role="button"
      tabIndex={0}
      aria-label="Upload or drag and drop files to convert"
      animate={{ scale: dragging ? 1.008 : 1 }}
      transition={{ type: "spring", stiffness: 420, damping: 28 }}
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
      className={`ease-blueprint relative mt-6 flex cursor-pointer flex-col items-center justify-center border border-dashed px-6 py-11 text-center transition-colors duration-200 ${
        dragging
          ? "border-[var(--accent)] bg-[var(--accent-soft)]"
          : "border-[var(--border-ink)] bg-[var(--surface-recessed)] hover:border-[var(--accent)]"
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
            onFiles(e.target.files);
            e.target.value = "";
          }
        }}
      />
      <m.div
        animate={{ y: dragging ? -3 : 0 }}
        transition={{ type: "spring", stiffness: 400, damping: 22 }}
        className="text-[var(--accent)]"
      >
        <UploadIcon className="h-5 w-5" />
      </m.div>
      <p className="mt-3.5 text-sm font-normal text-[var(--text-primary)]">
        {dragging
          ? "Release to load into chamber"
          : "Drop files here or click to browse"}
      </p>
      <p className="font-mono-tech mt-1.5 text-[11px] tracking-wide text-[var(--text-muted)]">
        PNG · JPG · WEBP · GIF · PDF · MD · TXT · HTML · CSV · JSON · DOCX
      </p>
    </m.div>
  );
}
