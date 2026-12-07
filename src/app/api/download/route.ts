import { del } from "@vercel/blob";
import { NextResponse } from "next/server";

import { verifyDownloadToken } from "@/lib/tokens";

function sanitizeFilename(name: string): string {
  return name.replace(/[^a-zA-Z0-9._-]/g, "_") || "download";
}

export async function GET(request: Request): Promise<Response> {
  const { searchParams } = new URL(request.url);
  const token = searchParams.get("token");

  if (!token) {
    return NextResponse.json(
      { error: "Missing download token." },
      { status: 400 },
    );
  }

  const verification = verifyDownloadToken(token);
  if (verification.status === "invalid") {
    return NextResponse.json(
      { error: "Invalid download token." },
      { status: 400 },
    );
  }

  if (verification.status === "expired") {
    // Lazy purge fallback in case QStash callback hasn't run yet.
    try {
      await del(verification.payload.u);
    } catch {
      // Ignore already-deleted blob errors.
    }
    return NextResponse.json(
      { error: "Download link expired and file has been deleted." },
      { status: 410, headers: { "Cache-Control": "no-store" } },
    );
  }

  const { u: blobUrl, n: filename, c: contentType } = verification.payload;
  const headers: Record<string, string> = {};
  if (process.env.BLOB_READ_WRITE_TOKEN) {
    headers.Authorization = `Bearer ${process.env.BLOB_READ_WRITE_TOKEN}`;
  }

  const upstream = await fetch(blobUrl, { headers, cache: "no-store" });
  if (upstream.status === 404 || !upstream.ok) {
    return NextResponse.json(
      { error: "File is no longer available." },
      { status: 410, headers: { "Cache-Control": "no-store" } },
    );
  }

  return new Response(upstream.body, {
    status: 200,
    headers: {
      "Content-Type": contentType,
      "Content-Disposition": `attachment; filename="${sanitizeFilename(filename)}"`,
      "Cache-Control": "no-store",
    },
  });
}
