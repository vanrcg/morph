import { AwsClient } from "aws4fetch";

interface R2Config {
  accountId: string;
  accessKeyId: string;
  secretAccessKey: string;
  bucket: string;
}

function getR2Config(): R2Config {
  const accountId = process.env.R2_ACCOUNT_ID;
  const accessKeyId = process.env.R2_ACCESS_KEY_ID;
  const secretAccessKey = process.env.R2_SECRET_ACCESS_KEY;
  const bucket = process.env.R2_BUCKET_NAME;

  if (!accountId || !accessKeyId || !secretAccessKey || !bucket) {
    throw new Error(
      "Cloudflare R2 env vars (R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET_NAME) are not configured.",
    );
  }
  return { accountId, accessKeyId, secretAccessKey, bucket };
}

function getR2Client(cfg: R2Config): AwsClient {
  return new AwsClient({
    accessKeyId: cfg.accessKeyId,
    secretAccessKey: cfg.secretAccessKey,
    service: "s3",
    region: "auto",
  });
}

function buildObjectUrl(cfg: R2Config, key: string): URL {
  const encodedKey = key
    .split("/")
    .map((segment) => encodeURIComponent(segment))
    .join("/");
  return new URL(
    `https://${cfg.accountId}.r2.cloudflarestorage.com/${encodeURIComponent(cfg.bucket)}/${encodedKey}`,
  );
}

export function sanitizeFilename(name: string): string {
  return name.replace(/[^a-zA-Z0-9._-]/g, "_") || "download";
}

export async function createPresignedPutUrl(
  key: string,
  contentType: string,
  expiresSeconds: number = 300,
): Promise<string> {
  const cfg = getR2Config();
  const client = getR2Client(cfg);
  const url = buildObjectUrl(cfg, key);
  url.searchParams.set("X-Amz-Expires", String(expiresSeconds));

  const signed = await client.sign(
    new Request(url, {
      method: "PUT",
      headers: { "Content-Type": contentType },
    }),
    { aws: { signQuery: true } },
  );
  return signed.url;
}

export async function createPresignedGetUrl(
  key: string,
  filename: string,
  expiresSeconds: number = 60,
): Promise<string> {
  const cfg = getR2Config();
  const client = getR2Client(cfg);
  const url = buildObjectUrl(cfg, key);
  url.searchParams.set("X-Amz-Expires", String(expiresSeconds));
  url.searchParams.set(
    "response-content-disposition",
    `attachment; filename="${sanitizeFilename(filename)}"`,
  );

  const signed = await client.sign(new Request(url, { method: "GET" }), {
    aws: { signQuery: true },
  });
  return signed.url;
}

export async function deleteR2Objects(keys: string[]): Promise<void> {
  const targets = keys.filter((k) => typeof k === "string" && k.length > 0);
  if (targets.length === 0) return;

  const cfg = getR2Config();
  const client = getR2Client(cfg);
  await Promise.all(
    targets.map(async (key) => {
      const url = buildObjectUrl(cfg, key);
      await client.fetch(url.toString(), { method: "DELETE" });
    }),
  );
}
