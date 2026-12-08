import type { Metadata } from "next";
import Link from "next/link";

import { LegalShell } from "@/components/legal-shell";

export const metadata: Metadata = {
  title: "Terms & Conditions — mOrph",
  description:
    "Terms of use for the mOrph file converter operated by vanrcg.",
};

export default function TermsPage() {
  return (
    <LegalShell
      indexLabel="02 / Legal"
      title="Terms & Conditions"
      updatedAt="2026-12-08"
      active="terms"
    >
      <section className="space-y-2">
        <h2 className="font-mono-tech text-xs uppercase tracking-[0.16em] text-[var(--text-primary)]">
          1. About mOrph
        </h2>
        <p>
          <strong className="font-medium text-[var(--text-primary)]">mOrph</strong>{" "}
          is a free, no-account file converter operated by{" "}
          <a
            href="https://vanrcg.tech"
            target="_blank"
            rel="noreferrer"
            className="text-[var(--accent)] underline-offset-4 hover:underline"
          >
            vanrcg
          </a>
          . By uploading or converting files with mOrph, you agree to these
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
          2. Automatic File Deletion &amp; Backups
        </h2>
        <p>
          mOrph is not a file storage or backup service. Your original uploaded
          files are deleted right away as soon as conversion finishes (even if a
          conversion fails). Converted files are kept for{" "}
          <span className="font-mono-tech text-[var(--text-primary)]">
            5 minutes
          </span>{" "}
          so you can download them, and are permanently deleted afterward.
          Please keep copies of your original files and save your converted
          files before the download link expires.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="font-mono-tech text-xs uppercase tracking-[0.16em] text-[var(--text-primary)]">
          3. Fair Use &amp; Limits
        </h2>
        <p>
          To keep the service fast and reliable for everyone, usage is limited
          to 25 MB per file, up to 10 files at once, and 10 conversions per hour
          per IP address. You agree not to:
        </p>
        <ul className="list-disc space-y-1 pl-5">
          <li>
            Upload viruses, malware, or files meant to harm or disrupt the
            service.
          </li>
          <li>
            Upload illegal content or files you do not have permission to use.
          </li>
          <li>
            Bypass usage limits or run automated bulk scripts against the site.
          </li>
        </ul>
      </section>

      <section className="space-y-2">
        <h2 className="font-mono-tech text-xs uppercase tracking-[0.16em] text-[var(--text-primary)]">
          4. Your Files Stay Yours
        </h2>
        <p>
          You keep full ownership of every file you upload and every converted
          file you download. You give mOrph permission only to process your
          files and send the converted version back to you.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="font-mono-tech text-xs uppercase tracking-[0.16em] text-[var(--text-primary)]">
          5. Disclaimer
        </h2>
        <p>
          mOrph is provided{" "}
          <span className="font-mono-tech text-[var(--text-primary)]">
            &quot;as is&quot;
          </span>{" "}
          without guarantees of perfect formatting, uninterrupted availability,
          or fitness for a specific purpose. To the fullest extent allowed by
          law, vanrcg is not liable for any loss of data or damages resulting
          from using the service.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="font-mono-tech text-xs uppercase tracking-[0.16em] text-[var(--text-primary)]">
          6. Updates &amp; Contact
        </h2>
        <p>
          We may update these terms as mOrph improves; continuing to use the
          site means you accept the latest version. For questions or takedown
          requests, reach out via{" "}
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
