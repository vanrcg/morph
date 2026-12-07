"use client";

import { useEffect, useRef } from "react";

export function DotCanvas() {
  const layerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = layerRef.current;
    if (!el) return;

    const onMove = (e: PointerEvent) => {
      el.style.setProperty("--mx", `${e.clientX}px`);
      el.style.setProperty("--my", `${e.clientY}px`);
    };
    const onLeave = () => {
      el.style.setProperty("--mx", "-999px");
      el.style.setProperty("--my", "-999px");
    };

    window.addEventListener("pointermove", onMove, { passive: true });
    window.addEventListener("pointerleave", onLeave);
    return () => {
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerleave", onLeave);
    };
  }, []);

  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 -z-10 overflow-hidden"
    >
      <div className="dot-grid-base absolute inset-0" />
      <div ref={layerRef} className="dot-grid-active absolute inset-0" />
    </div>
  );
}

export function CornerCrosshairs() {
  const mark =
    "pointer-events-none absolute select-none font-mono-tech text-[11px] leading-none text-[var(--border-ink)]";
  return (
    <>
      <span aria-hidden="true" className={`${mark} -top-[6px] -left-[4px]`}>
        +
      </span>
      <span aria-hidden="true" className={`${mark} -top-[6px] -right-[4px]`}>
        +
      </span>
      <span aria-hidden="true" className={`${mark} -bottom-[6px] -left-[4px]`}>
        +
      </span>
      <span aria-hidden="true" className={`${mark} -bottom-[6px] -right-[4px]`}>
        +
      </span>
    </>
  );
}
