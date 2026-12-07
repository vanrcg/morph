import { createHmac, timingSafeEqual } from "node:crypto";

export const DOWNLOAD_TTL_SECONDS = 300;

export interface DownloadTokenPayload {
  /** Vercel Blob URL or pathname */
  u: string;
  /** Download filename */
  n: string;
  /** Content-Type */
  c: string;
  /** Expiry unix timestamp in seconds */
  e: number;
}

export type TokenVerifyResult =
  | { status: "valid"; payload: DownloadTokenPayload }
  | { status: "expired"; payload: DownloadTokenPayload }
  | { status: "invalid" };

function getSigningSecret(): string {
  const secret = process.env.DOWNLOAD_SIGNING_SECRET;
  if (!secret) {
    throw new Error("DOWNLOAD_SIGNING_SECRET is not configured.");
  }
  return secret;
}

function signPayload(payloadB64: string, secret: string): string {
  return createHmac("sha256", secret).update(payloadB64).digest("base64url");
}

export function verifyDownloadToken(
  token: string,
  nowSec: number = Math.floor(Date.now() / 1000),
): TokenVerifyResult {
  const parts = token.split(".");
  if (parts.length !== 2 || !parts[0] || !parts[1]) {
    return { status: "invalid" };
  }

  const [payloadB64, sigB64] = parts;
  let secret: string;
  try {
    secret = getSigningSecret();
  } catch {
    return { status: "invalid" };
  }

  const expectedSig = signPayload(payloadB64, secret);
  const sigBuf = Buffer.from(sigB64, "utf8");
  const expectedBuf = Buffer.from(expectedSig, "utf8");
  if (
    sigBuf.length !== expectedBuf.length ||
    !timingSafeEqual(sigBuf, expectedBuf)
  ) {
    return { status: "invalid" };
  }

  try {
    const raw = Buffer.from(payloadB64, "base64url").toString("utf8");
    const payload = JSON.parse(raw) as Partial<DownloadTokenPayload>;
    if (
      typeof payload.u !== "string" ||
      typeof payload.n !== "string" ||
      typeof payload.c !== "string" ||
      typeof payload.e !== "number"
    ) {
      return { status: "invalid" };
    }
    const validPayload: DownloadTokenPayload = {
      u: payload.u,
      n: payload.n,
      c: payload.c,
      e: payload.e,
    };
    if (nowSec > validPayload.e) {
      return { status: "expired", payload: validPayload };
    }
    return { status: "valid", payload: validPayload };
  } catch {
    return { status: "invalid" };
  }
}
