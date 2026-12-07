import { NextResponse } from "next/server";

import { createPresignedGetUrl, deleteR2Objects } from "@/lib/r2";
import { verifyDownloadToken } from "@/lib/tokens";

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
    // Lazy purge fallback in case QStash callback hasn't fired yet.
    try {
      await deleteR2Objects([verification.payload.u]);
    } catch {
      // Ignore already-deleted object errors.
    }
    return NextResponse.json(
      { error: "Download link expired and file has been deleted." },
      { status: 410, headers: { "Cache-Control": "no-store" } },
    );
  }

  const { u: objectKey, n: filename } = verification.payload;
  try {
    const presignedUrl = await createPresignedGetUrl(objectKey, filename, 60);
    return NextResponse.redirect(presignedUrl, {
      status: 302,
      headers: { "Cache-Control": "no-store" },
    });
  } catch (err) {
    return NextResponse.json(
      { error: (err as Error).message },
      { status: 500 },
    );
  }
}
