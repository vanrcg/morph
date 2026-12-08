import type { Metadata } from "next";

import { LegalShell } from "@/components/legal-shell";

export const metadata: Metadata = {
  title: "Privacy Policy — mOrph",
  description:
    "How mOrph handles your uploaded files, 5-minute automatic deletion, and basic abuse protection.",
};

export default function PrivacyPage() {
  return (
    <LegalShell
      indexLabel="03 / Privacy"
      title="Privacy Policy"
      updatedAt="2026-12-08"
      active="privacy"
    >
      <section className="space-y-2">
        <h2 className="font-mono-tech text-xs uppercase tracking-[0.16em] text-[var(--text-primary)]">
          1. No Accounts, No Tracking
        </h2>
        <p>
          <strong className="font-medium text-[var(--text-primary)]">mOrph</strong>{" "}
          (operated by{" "}
          <a
            href="https://vanrcg.tech"
            target="_blank"
            rel="noreferrer"
            className="text-[var(--accent)] underline-offset-4 hover:underline"
          >
            vanrcg
          </a>
          ) works without sign-up, logins, or email addresses. We do not use ad
          trackers, analytics scripts, or tracking cookies.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="font-mono-tech text-xs uppercase tracking-[0.16em] text-[var(--text-primary)]">
          2. What Happens to Your Files
        </h2>
        <ul className="list-disc space-y-1.5 pl-5">
          <li>
            <strong className="font-medium text-[var(--text-primary)]">
              Private transfer:
            </strong>{" "}
            Your files upload directly to private temporary storage solely for
            conversion.
          </li>
          <li>
            <strong className="font-medium text-[var(--text-primary)]">
              Originals deleted right away:
            </strong>{" "}
            As soon as conversion completes (or if an error occurs), your
            original file is deleted immediately.
          </li>
          <li>
            <strong className="font-medium text-[var(--text-primary)]">
              5-minute download window:
            </strong>{" "}
            Your converted file is accessible only through your private download
            link for 5 minutes. After 5 minutes, the link stops working and the
            file is automatically deleted.
          </li>
          <li>
            <strong className="font-medium text-[var(--text-primary)]">
              Never read or used for AI:
            </strong>{" "}
            Your files are never viewed by humans, shared, sold, or used to
            train AI models.
          </li>
        </ul>
      </section>

      <section className="space-y-2">
        <h2 className="font-mono-tech text-xs uppercase tracking-[0.16em] text-[var(--text-primary)]">
          3. Minimal Technical Information
        </h2>
        <ul className="list-disc space-y-1.5 pl-5">
          <li>
            <strong className="font-medium text-[var(--text-primary)]">
              Abuse protection:
            </strong>{" "}
            Your IP address is temporarily counted for 1 hour to enforce the
            hourly conversion limit (10 conversions/hour), then automatically
            expires.
          </li>
          <li>
            <strong className="font-medium text-[var(--text-primary)]">
              Theme preference:
            </strong>{" "}
            Your browser saves your light/dark theme choice locally on your
            device. No cookies are set.
          </li>
        </ul>
      </section>

      <section className="space-y-2">
        <h2 className="font-mono-tech text-xs uppercase tracking-[0.16em] text-[var(--text-primary)]">
          4. Service Providers
        </h2>
        <p>mOrph uses the following infrastructure providers to run:</p>
        <ul className="list-disc space-y-1 pl-5">
          <li>
            <strong className="font-medium text-[var(--text-primary)]">
              Vercel
            </strong>{" "}
            — website hosting and file conversion servers.
          </li>
          <li>
            <strong className="font-medium text-[var(--text-primary)]">
              Cloudflare
            </strong>{" "}
            — private temporary file storage during conversion and the 5-minute
            download window.
          </li>
          <li>
            <strong className="font-medium text-[var(--text-primary)]">
              Upstash
            </strong>{" "}
            — temporary hourly rate limiting and scheduled 5-minute file
            deletion.
          </li>
        </ul>
      </section>

      <section className="space-y-2">
        <h2 className="font-mono-tech text-xs uppercase tracking-[0.16em] text-[var(--text-primary)]">
          5. Contact
        </h2>
        <p>
          Questions about privacy? Reach out via{" "}
          <a
            href="https://vanrcg.tech"
            target="_blank"
            rel="noreferrer"
            className="text-[var(--accent)] underline-offset-4 hover:underline"
          >
            vanrcg.tech
          </a>
          .
        </p>
      </section>
    </LegalShell>
  );
}
