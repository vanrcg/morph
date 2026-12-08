import { randomUUID } from "node:crypto";
import { NextResponse } from "next/server";

import { createPresignedPutUrl, sanitizeFilename } from "@/lib/r2";
import { checkRateLimit, getClientIp } from "@/lib/rate-limit";

const MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024;
const ALLOWED_EXTS = new Set([
  "png",
  "jpg",
  "jpeg",
  "webp",
  "gif",
  "md",
  "txt",
  "html",
  "csv",
  "json",
  "docx",
  "pdf",
]);

interface PresignBody {
  filename?: string;
  contentType?: string;
  size?: number;
}

export async function POST(request: Request): Promise<NextResponse> {
  const ip = getClientIp(request);
  const rl = await checkRateLimit(ip, "upload", 100);
  if (!rl.allowed) {
    return NextResponse.json(
      { error: "Rate limit exceeded. Try again later." },
      { status: 429 },
    );
  }

  let body: PresignBody;
  try {
    body = (await request.json()) as PresignBody;
  } catch {
    return NextResponse.json({ error: "Invalid JSON body." }, { status: 400 });
  }

  const filename = body.filename?.trim() ?? "";
  const size = Number(body.size ?? 0);
  const contentType = body.contentType?.trim() || "application/octet-stream";

  const dotIdx = filename.lastIndexOf(".");
  const ext = dotIdx > 0 ? filename.slice(dotIdx + 1).toLowerCase() : "";

  if (!filename || !ALLOWED_EXTS.has(ext)) {
    return NextResponse.json(
      { error: `Unsupported file extension '.${ext || "unknown"}'.` },
      { status: 400 },
    );
  }
  if (!Number.isFinite(size) || size <= 0 || size > MAX_FILE_SIZE_BYTES) {
    return NextResponse.json(
      { error: "File size must be between 1 byte and 25 MB." },
      { status: 400 },
    );
  }

  const key = `uploads/${randomUUID()}-${sanitizeFilename(filename)}`;
  try {
    const uploadUrl = await createPresignedPutUrl(key, contentType, 300);
    return NextResponse.json({ uploadUrl, key, contentType });
  } catch (err) {
    return NextResponse.json(
      { error: (err as Error).message },
      { status: 500 },
    );
  }
}
