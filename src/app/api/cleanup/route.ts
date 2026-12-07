import { Receiver } from "@upstash/qstash";
import { NextResponse } from "next/server";

import { deleteR2Objects } from "@/lib/r2";

interface CleanupPayload {
  key?: string;
  keys?: string[];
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
    ...(payload.key ? [payload.key] : []),
    ...(Array.isArray(payload.keys) ? payload.keys : []),
  ].filter((k) => typeof k === "string" && k.length > 0);

  if (targets.length > 0) {
    await deleteR2Objects(targets);
  }

  return NextResponse.json({ deleted: targets.length });
}
