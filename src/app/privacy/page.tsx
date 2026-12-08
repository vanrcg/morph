import type { Metadata } from "next";

import { LegalShell } from "@/components/legal-shell";

export const metadata: Metadata = {
  title: "Privacy Policy — mOrph",
  description:
    "How mOrph handles ephemeral file uploads, 5-minute TTL deletion, and transient rate-limiting data.",
};

export default function PrivacyPage() {
  return (
    <LegalShell
      indexLabel="03 / Privacy Specification"
      title="Privacy Policy"
      updatedAt="2026-12-08"
      active="privacy"
    >
      <section className="space-y-2">
        <h2 className="font-mono-tech text-xs uppercase tracking-[0.16em] text-[var(--text-primary)]">
          1. Privacy-First, Zero-Account Design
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
          ) requires no registration, login, email address, or personal profile.
          We do not run third-party advertising trackers, behavioral analytics,
          or cross-site cookies.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="font-mono-tech text-xs uppercase tracking-[0.16em] text-[var(--text-primary)]">
          2. How Your Files Are Handled
        </h2>
        <ul className="list-disc space-y-1.5 pl-5">
          <li>
            <strong className="font-medium text-[var(--text-primary)]">
              Direct private upload:
            </strong>{" "}
            Files upload directly from your browser to a private Cloudflare R2
            bucket using a short-lived presigned URL.
          </li>
          <li>
            <strong className="font-medium text-[var(--text-primary)]">
              Immediate source purge:
            </strong>{" "}
            Once the conversion finishes (or errors), the uploaded source object
            is deleted immediately inside a{" "}
            <code className="font-mono-tech text-xs text-[var(--text-primary)]">
              finally
            </code>{" "}
            cleanup block.
          </li>
          <li>
            <strong className="font-medium text-[var(--text-primary)]">
              5-minute output TTL:
            </strong>{" "}
            Converted outputs are accessible only via an HMAC-signed download
            token valid for 5 minutes. Deletion is enforced by a scheduled
            Upstash QStash cleanup webhook at{" "}
            <span className="font-mono-tech text-[var(--text-primary)]">
              t+5m
            </span>
            , lazy deletion on expired download requests, and an automated
            bucket lifecycle rule as a final safety net.
          </li>
          <li>
            <strong className="font-medium text-[var(--text-primary)]">
              No inspection or training:
            </strong>{" "}
            Your file contents are never read by humans, indexed, sold, or used
            to train AI/ML models.
          </li>
        </ul>
      </section>

      <section className="space-y-2">
        <h2 className="font-mono-tech text-xs uppercase tracking-[0.16em] text-[var(--text-primary)]">
          3. Transient Technical Data
        </h2>
        <ul className="list-disc space-y-1.5 pl-5">
          <li>
            <strong className="font-medium text-[var(--text-primary)]">
              IP rate limiting:
            </strong>{" "}
            Your IP address is processed transiently in an hourly counter
            (stored in Upstash Redis with a 1-hour TTL or volatile serverless
            memory) solely to enforce abuse limits (10 conversions/hour/IP).
          </li>
          <li>
            <strong className="font-medium text-[var(--text-primary)]">
              Local browser storage:
            </strong>{" "}
            We store a single local preference key (
            <code className="font-mono-tech text-xs text-[var(--text-primary)]">
              morph-theme
            </code>
            ) in{" "}
            <code className="font-mono-tech text-xs text-[var(--text-primary)]">
              localStorage
            </code>{" "}
            to remember your light/dark theme choice. No cookies are set.
          </li>
        </ul>
      </section>

      <section className="space-y-2">
        <h2 className="font-mono-tech text-xs uppercase tracking-[0.16em] text-[var(--text-primary)]">
          4. Infrastructure Sub-Processors
        </h2>
        <p>mOrph relies on the following providers strictly to operate:</p>
        <ul className="list-disc space-y-1 pl-5">
          <li>
            <strong className="font-medium text-[var(--text-primary)]">
              Vercel
            </strong>{" "}
            — web hosting and serverless conversion compute.
          </li>
          <li>
            <strong className="font-medium text-[var(--text-primary)]">
              Cloudflare R2
            </strong>{" "}
            — private, ephemeral object transfer and 5-minute output storage.
          </li>
          <li>
            <strong className="font-medium text-[var(--text-primary)]">
              Upstash
            </strong>{" "}
            — transient hourly rate limiting (Redis) and t+5m deletion
            scheduling (QStash).
          </li>
        </ul>
      </section>

      <section className="space-y-2">
        <h2 className="font-mono-tech text-xs uppercase tracking-[0.16em] text-[var(--text-primary)]">
          5. Contact
        </h2>
        <p>
          For privacy questions or concerns, reach out via{" "}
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
