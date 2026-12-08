"use client";

import { useEffect, useState } from "react";

import { MoonIcon, SunIcon } from "@/components/icons";

const STORAGE_KEY = "morph-theme";

function isAllowedThemeOrigin(origin: string): boolean {
  return (
    origin === "https://vanrcg.tech" ||
    origin === "https://www.vanrcg.tech" ||
    origin === "https://van-pf.vercel.app" ||
    /^https:\/\/[a-z0-9-]+\.vanrcg\.tech$/i.test(origin) ||
    /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/i.test(origin)
  );
}

export function ThemeToggle() {
  const [theme, setTheme] = useState<"dark" | "light">("dark");

  useEffect(() => {
    const paramTheme = new URLSearchParams(window.location.search).get("theme");
    const saved = window.localStorage.getItem(STORAGE_KEY);
    const initial =
      paramTheme === "light" || paramTheme === "dark"
        ? paramTheme
        : saved === "light"
          ? "light"
          : "dark";
    setTheme(initial);
    document.documentElement.setAttribute("data-theme", initial);

    const handleMessage = (event: MessageEvent) => {
      if (!isAllowedThemeOrigin(event.origin)) return;
      const data = event.data as { type?: string; theme?: string } | null;
      if (
        data?.type === "morph:theme" &&
        (data.theme === "dark" || data.theme === "light")
      ) {
        setTheme(data.theme);
        document.documentElement.setAttribute("data-theme", data.theme);
      }
    };

    window.addEventListener("message", handleMessage);
    return () => window.removeEventListener("message", handleMessage);
  }, []);

  const toggle = () => {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    document.documentElement.setAttribute("data-theme", next);
    window.localStorage.setItem(STORAGE_KEY, next);
  };

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
      className="ease-blueprint inline-flex h-8 w-8 items-center justify-center border border-[var(--border-grid)] bg-[var(--surface-box)] text-[var(--text-secondary)] transition-colors duration-200 hover:border-[var(--border-ink)] hover:bg-[var(--surface-box-hover)] hover:text-[var(--text-primary)]"
    >
      {theme === "dark" ? (
        <SunIcon className="h-3.5 w-3.5" />
      ) : (
        <MoonIcon className="h-3.5 w-3.5" />
      )}
    </button>
  );
}
