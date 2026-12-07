import { Receiver } from "@upstash/qstash";
import { del } from "@vercel/blob";
import { NextResponse } from "next/server";

interface CleanupPayload {
  url?: string;
  urls?: string[];
}

export async function POST(request: Request): Promise<NextResponse> {
  const currentSigningKey = process.env.QSTASH_CURRENT_SIGNING_KEY;
  const nextSigningKey = process.env.QSTASH_NEXT_SIGNING_KEY;

  if (!currentSigningKey || !nextSigningKey) {
    return NextResponse.json(
      { error: "QStash signing keys are not configured." },
      { status: 500 },
    );
  }

  const signature = request.headers.get("upstash-signature") ?? "";
  const rawBody = await request.text();

  const receiver = new Receiver({ currentSigningKey, nextSigningKey });
  const isValid = await receiver
    .verify({
      body: rawBody,
      signature,
      url: request.url,
    })
    .catch(() => false);

  if (!isValid) {
    return NextResponse.json(
      { error: "Invalid QStash signature." },
      { status: 401 },
    );
  }

  let payload: CleanupPayload;
  try {
    payload = JSON.parse(rawBody) as CleanupPayload;
  } catch {
    return NextResponse.json({ error: "Invalid JSON body." }, { status: 400 });
  }

  const targets = [
    ...(payload.url ? [payload.url] : []),
    ...(Array.isArray(payload.urls) ? payload.urls : []),
  ].filter((u) => typeof u === "string" && u.length > 0);

  if (targets.length > 0) {
    await del(targets);
  }

  return NextResponse.json({ deleted: targets.length });
}
