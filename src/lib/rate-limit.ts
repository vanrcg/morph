const WINDOW_SECONDS = 3600;
const MAX_REQUESTS_PER_WINDOW = 10;

const memoryBuckets = new Map<string, number[]>();

export interface RateLimitResult {
  allowed: boolean;
  remaining: number;
  resetAt: number;
}

export function getClientIp(request: Request): string {
  const forwarded = request.headers.get("x-forwarded-for");
  if (forwarded) {
    return forwarded.split(",")[0]?.trim() || "unknown";
  }
  return request.headers.get("x-real-ip")?.trim() || "unknown";
}

export async function checkRateLimit(
  ip: string,
  namespace: string = "convert",
  limit: number = MAX_REQUESTS_PER_WINDOW,
): Promise<RateLimitResult> {
  const redisUrl = process.env.UPSTASH_REDIS_REST_URL;
  const redisToken = process.env.UPSTASH_REDIS_REST_TOKEN;
  const nowSec = Math.floor(Date.now() / 1000);
  const windowBucket = Math.floor(nowSec / WINDOW_SECONDS);
  const resetAt = (windowBucket + 1) * WINDOW_SECONDS;

  if (redisUrl && redisToken) {
    const key = `morph:rl:${namespace}:${ip}:${windowBucket}`;
    try {
      const res = await fetch(`${redisUrl}/pipeline`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${redisToken}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify([
          ["INCR", key],
          ["EXPIRE", key, WINDOW_SECONDS],
        ]),
        cache: "no-store",
      });
      if (res.ok) {
        const data = (await res.json()) as Array<{ result?: number }>;
        const count = Number(data[0]?.result ?? 1);
        return {
          allowed: count <= limit,
          remaining: Math.max(0, limit - count),
          resetAt,
        };
      }
    } catch {
      // Fall through to in-memory limiter if Redis is transiently unreachable.
    }
  }

  const bucketKey = `${namespace}:${ip}`;
  const cutoff = nowSec - WINDOW_SECONDS;
  const timestamps = (memoryBuckets.get(bucketKey) ?? []).filter(
    (ts) => ts > cutoff,
  );
  if (timestamps.length >= limit) {
    memoryBuckets.set(bucketKey, timestamps);
    return { allowed: false, remaining: 0, resetAt };
  }
  timestamps.push(nowSec);
  memoryBuckets.set(bucketKey, timestamps);
  return {
    allowed: true,
    remaining: Math.max(0, limit - timestamps.length),
    resetAt,
  };
}
