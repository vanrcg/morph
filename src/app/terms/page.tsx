import type { Metadata } from "next";
import Link from "next/link";

import { LegalShell } from "@/components/legal-shell";

export const metadata: Metadata = {
  title: "Terms & Conditions — mOrph",
  description:
    "Terms of use for the mOrph ephemeral file conversion utility operated by vanrcg.",
};

export default function TermsPage() {
  return (
    <LegalShell
      indexLabel="02 / Legal Specification"
      title="Terms & Conditions"
      updatedAt="2026-12-08"
      active="terms"
    >
      <section className="space-y-2">
        <h2 className="font-mono-tech text-xs uppercase tracking-[0.16em] text-[var(--text-primary)]">
          1. Service Overview
        </h2>
        <p>
          <strong className="font-medium text-[var(--text-primary)]">mOrph</strong>{" "}
          is an anonymous, zero-account file-to-file conversion utility operated by{" "}
          <a
            href="https://vanrcg.tech"
            target="_blank"
            rel="noreferrer"
            className="text-[var(--accent)] underline-offset-4 hover:underline"
          >
            vanrcg
          </a>
          . By uploading or converting files through mOrph, you agree to these
          Terms &amp; Conditions and our{" "}
          <Link
            href="/privacy"
            className="text-[var(--accent)] underline-offset-4 hover:underline"
          >
            Privacy Policy
          </Link>
          .
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="font-mono-tech text-xs uppercase tracking-[0.16em] text-[var(--text-primary)]">
          2. Ephemeral Retention &amp; Backups
        </h2>
        <p>
          mOrph is not a storage or backup service. Uploaded source files are
          deleted immediately after conversion finishes (whether it succeeds or
          fails). Converted output files are retained for a maximum of{" "}
          <span className="font-mono-tech text-[var(--text-primary)]">
            5 minutes (05:00)
          </span>{" "}
          and then permanently purged. You are solely responsible for keeping
          copies of your original files and downloading converted outputs before
          the link expires.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="font-mono-tech text-xs uppercase tracking-[0.16em] text-[var(--text-primary)]">
          3. Acceptable Use &amp; Limits
        </h2>
        <p>
          To keep the service fast and available for everyone, usage is subject
          to technical limits (currently 25 MB per file, up to 10 files per
          batch, and 10 conversions per hour per IP address). You agree not to:
        </p>
        <ul className="list-disc space-y-1 pl-5">
          <li>
            Upload malware, exploit payloads, or files intended to disrupt or
            probe the conversion infrastructure.
          </li>
          <li>
            Upload unlawful content or material you do not have the legal right
            to process.
          </li>
          <li>
            Circumvent rate limits or run automated scraping/bulk pipelines
            against the public endpoints.
          </li>
        </ul>
      </section>

      <section className="space-y-2">
        <h2 className="font-mono-tech text-xs uppercase tracking-[0.16em] text-[var(--text-primary)]">
          4. Ownership of Your Files
        </h2>
        <p>
          You retain full ownership and intellectual property rights to all
          files you upload and all converted outputs generated from them. You
          grant mOrph only the temporary technical right to process, convert,
          and transmit your files back to you.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="font-mono-tech text-xs uppercase tracking-[0.16em] text-[var(--text-primary)]">
          5. Disclaimer &amp; Limitation of Liability
        </h2>
        <p>
          mOrph is provided{" "}
          <span className="font-mono-tech text-[var(--text-primary)]">
            &quot;as is&quot;
          </span>{" "}
          and{" "}
          <span className="font-mono-tech text-[var(--text-primary)]">
            &quot;as available&quot;
          </span>{" "}
          without warranties of any kind, including conversion accuracy, layout
          fidelity, or uninterrupted uptime. To the fullest extent permitted by
          law, vanrcg shall not be liable for any direct, indirect, incidental,
          or consequential damages resulting from use of the service or loss of
          data.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="font-mono-tech text-xs uppercase tracking-[0.16em] text-[var(--text-primary)]">
          6. Changes &amp; Contact
        </h2>
        <p>
          These terms may be updated as mOrph evolves; continued use constitutes
          acceptance of the current version. Questions or takedown inquiries can
          be directed through{" "}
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
