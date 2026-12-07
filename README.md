# mOrph

Modular file-to-file conversion workbench built with **Next.js 15**, **Python FastAPI** on **Vercel**, and **Cloudflare R2** with 5-minute ephemeral retention.

Design sibling of [vanrcg.tech](https://vanrcg.tech) (warm stone/graphite neutrals + Warm Amber accent, `Plus Jakarta Sans` / `Geist` / `JetBrains Mono`, dot-matrix blueprint canvas).

---

## Architecture

- **Frontend & Edge API (`src/`)**: Next.js App Router + Tailwind CSS v4 + `aws4fetch` (~4 KB S3v4 client)
- **Converter Engine (`api/`)**: Auto-discovered Python `BaseConverter` plugin registry (`~85 MB` unzipped prod bundle, 66% below Vercel's 250 MB limit)
- **Ephemeral Lifecycle**:
  1. Browser requests a presigned `PUT` URL from `POST /api/storage/presign` and uploads directly to a private Cloudflare R2 bucket (≤ 25 MB/file, ≤ 10 files/batch).
  2. `POST /api/py/convert` fetches source object(s) via pure-Python SigV4 `httpx`, runs the matching converter (or ZIP batch), uploads the output to R2, and **deletes source object(s) immediately** in `finally:`.
  3. Upstash QStash schedules `POST /api/cleanup` with `Upstash-Delay: 5m` to purge the output object.
  4. `GET /api/download?token=...` verifies the HMAC-SHA256 5-minute token: redirects (`302`) to a 60-second R2 presigned `GET` URL if valid, or returns `410 Gone` + lazy R2 delete if expired.

---

## Local Development

```bash
# 1. Install JS dependencies
pnpm install

# 2. Create Python venv & install dev deps
python -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt   # macOS/Linux: .venv/bin/pip

# 3. Copy environment variables
cp .env.example .env.local

# 4. Run Next.js (:3000) + FastAPI (:8000) together
pnpm dev
```

### Verification Commands

```bash
pnpm typecheck   # TypeScript strict check
pnpm test:py     # Python unit, ephemeral, SigV4 & latency tests
pnpm build       # Production Next.js build
```

---

## Adding a New Converter

Drop a single `.py` file into `api/converters/` subclassing `BaseConverter`:

```python
from api.converters.base import BaseConverter

class MyConverter(BaseConverter):
    id = "my-converter"
    label = "My Converter"
    category = "document"
    source_exts = ("md",)
    target_exts = ("html",)

    def convert(self, input_bytes, source_ext, target_ext, options=None) -> bytes:
        ...
```

`api/converters/registry.py` auto-discovers it on boot and `GET /api/py/formats` exposes it to the UI automatically—zero frontend edits required.

---

## Production Deploy (Vercel + Cloudflare R2 + Upstash QStash)

### 1. Cloudflare R2 Bucket Setup
Create a **private** R2 bucket (e.g., `morph`) and add this **CORS policy** in R2 → Settings → CORS Policy:

```json
[
  {
    "AllowedOrigins": [
      "https://your-production-domain.com",
      "http://localhost:3000"
    ],
    "AllowedMethods": ["PUT", "GET"],
    "AllowedHeaders": ["content-type"],
    "MaxAgeSeconds": 3600
  }
]
```

*(Optional safety net)* Add an R2 **Object Lifecycle Rule** to expire objects after `1 day` so orphaned uploads never accumulate.

### 2. Vercel Environment Variables

| Variable | Purpose |
|---|---|
| `R2_ACCOUNT_ID` | Cloudflare Account ID |
| `R2_ACCESS_KEY_ID` | R2 S3 API Token Access Key ID (Object Read & Write) |
| `R2_SECRET_ACCESS_KEY` | R2 S3 API Token Secret Access Key |
| `R2_BUCKET_NAME` | R2 bucket name (e.g., `morph`) |
| `QSTASH_TOKEN` | Upstash QStash token for `5m` delayed cleanup |
| `QSTASH_CURRENT_SIGNING_KEY` | QStash Receiver signature verification |
| `QSTASH_NEXT_SIGNING_KEY` | QStash Receiver key rotation |
| `DOWNLOAD_SIGNING_SECRET` | Random 32+ char secret for HMAC 5-min download links |
| `APP_BASE_URL` | Public app URL (e.g., `https://morph.vanrcg.tech`) |
| `UPSTASH_REDIS_REST_URL` | *(Optional)* Distributed IP rate limiting (10/hr/IP) |
| `UPSTASH_REDIS_REST_TOKEN` | *(Optional)* Redis REST token |

### 3. Deploy
Connect `vanrcg/morph` in the Vercel Dashboard (auto-detects Next.js + `api/index.py` via `vercel.json`) or run:

```bash
npx vercel --prod
```
