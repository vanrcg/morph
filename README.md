# mOrph

**Drop files. Pick a target format. Gone in 5 minutes.**

`mOrph` is a zero-auth, ephemeral file-to-file conversion workbench designed for fast, private document and image transformations—built as a warm-neutral precision instrument sibling of [vanrcg.tech](https://vanrcg.tech).

- **Live App**: [morph-dhxb.vercel.app](https://morph-dhxb.vercel.app)
- **Built by**: [vanrcg.tech](https://vanrcg.tech)

---

## Purpose

Most online file converters bury simple tasks behind ads, sign-up walls, opaque cloud retention, or 5 MB paywalls. `mOrph` exists to provide a fast, quiet, self-hostable conversion instrument with two core guarantees:

1. **Zero-retention privacy by design** — no accounts, no database, no public storage buckets, and automatic file destruction.
2. **Modular extensibility** — started around file-to-PDF conversion, architected so any new file-to-file converter can be dropped into `api/converters/` as a single Python file and automatically appear in the UI.

---

## What `mOrph` Does

- **Drag-and-drop single or batch conversion** — queue up to **10 files** at once (up to **25 MB per file**); single files download directly, multi-file batches package cleanly into a single `.zip`.
- **Dynamic target selection** — the UI queries `GET /api/py/formats` at runtime and computes valid target formats across your queued files.
- **Live conversion telemetry** — real-time `Source → mOrph → Target` pipeline indicator and a **05:00 countdown timer** for your download link.

### Supported Conversions

| Category | Input Formats | Output Formats |
| :--- | :--- | :--- |
| **Images → PDF** | `.png`, `.jpg`, `.jpeg`, `.webp`, `.gif` | `.pdf` |
| **Image ↔ Image** | `.png`, `.jpg`, `.jpeg`, `.webp` | `.png`, `.jpg`, `.webp` |
| **Text & Markup → PDF** | `.md`, `.txt`, `.html` | `.pdf` |
| **Structured Data → PDF** | `.csv`, `.json` | `.pdf` |
| **Documents → PDF** | `.docx` | `.pdf` |

### Limits & Abuse Protection
- **Max file size**: `25 MB` per file
- **Max batch size**: `10` files per job
- **Rate limit**: `10` conversions / hour / IP

---

## Privacy & Zero-Retention Lifecycle

`mOrph` stores **no user accounts, no conversion history, and no database records**. Files live only long enough to be converted and downloaded:

```text
  [1] Browser Upload          [2] Convert & Purge Source         [3] 5-Min Download Window         [4] Permanent Deletion
  ──────────────────          ──────────────────────────         ─────────────────────────         ──────────────────────
  Direct PUT to private  ───► Python fetches & converts     ───► HMAC-signed /api/download    ───► At t+05:00:
  Cloudflare R2 bucket        Source deleted IMMEDIATELY         Valid: 302 → 60s R2 GET           • QStash calls /api/cleanup
  (no public URL)             in try/finally (even on error)     Expired: 410 Gone + lazy purge    • Output deleted from R2
```

### Plain-English Guarantees
- **Private storage only**: Cloudflare R2 bucket has public access disabled; files are never exposed on a public `r2.dev` URL.
- **Immediate source destruction**: Uploaded input files are deleted from R2 inside a `finally` block the moment conversion completes or fails.
- **Hard 5-minute download cutoff**: Download links are signed with `HMAC-SHA256` and an expiry timestamp. After 5 minutes, `/api/download` returns `410 Gone` and triggers an immediate lazy delete if the object still exists.
- **Guaranteed background purge**: Upstash QStash delivers a signature-verified `POST /api/cleanup` webhook at `t + 5m` to delete the output file even if you never click the link again.
- **Orphan safety net**: An optional 1-day R2 Object Lifecycle Rule clears any abandoned uploads that never reached `/api/py/convert`.
- **Magic-byte validation**: Every file's binary header is verified before conversion (spoofed extensions are rejected).

---

## Architecture & Modularity

- **Frontend & Edge Routes (`src/`)**: Next.js 15 App Router, TypeScript, Tailwind CSS v4, `motion/react` (`LazyMotion`), and `aws4fetch` (~4 KB S3v4 signer).
- **Python Converter Engine (`api/`)**: FastAPI deployed as a native Vercel Python Serverless Function (`~85 MB` unzipped prod bundle—well under Vercel's 250 MB limit) with a zero-dependency pure-Python AWS SigV4 client over `httpx` (no `boto3`).

### Adding a New Converter

Drop one file into `api/converters/` subclassing `BaseConverter`:

```python
from api.converters.base import BaseConverter


class MarkdownToHtmlConverter(BaseConverter):
    id = "md-to-html"
    label = "Markdown to HTML"
    category = "document"
    source_exts = ("md",)
    target_exts = ("html",)

    def convert(self, input_bytes, source_ext, target_ext, options=None) -> bytes:
        ...
```

`api/converters/registry.py` auto-discovers it on startup and exposes it at `GET /api/py/formats`—zero frontend edits required.

---

## Self-Hosting & Deployment Guide

`mOrph` runs on **Vercel Hobby (free)** + **Cloudflare R2 (10 GB free, $0 egress)** + **Upstash QStash (free tier)**.

### 1. Cloudflare R2 Bucket
1. Open **Cloudflare Dashboard → Storage & databases → R2 object storage → Create bucket**.
   - Keep **Location**: `Automatic`, **Jurisdiction**: `Default`, and **Public access disabled**.
2. Go to **R2 → Overview → Account Details → Manage API Tokens → Create Account API token**.
   - Permission: **Object Read & Write**, scoped to your bucket.
   - Copy **Access Key ID**, **Secret Access Key**, and your 32-char hex **Account ID**.
3. Open **R2 → `<your-bucket>` → Settings → CORS Policy → Edit** and save (use your exact origin with **no trailing `/`**):

```json
[
  {
    "AllowedOrigins": [
      "http://localhost:3000",
      "https://your-domain.vercel.app"
    ],
    "AllowedMethods": ["GET", "PUT", "HEAD"],
    "AllowedHeaders": ["*"],
    "ExposeHeaders": ["ETag"],
    "MaxAgeSeconds": 3600
  }
]
```

4. *(Recommended)* Under **Settings → Object Lifecycles → Add rule**, set **Expire objects** after `1` day as an orphan safety net.

### 2. Upstash QStash (5-Minute Auto-Purge)
1. Open [console.upstash.com](https://console.upstash.com) → **QStash** → select **America (US)** (`https://qstash.upstash.io`).
2. Copy `QSTASH_TOKEN`, `QSTASH_CURRENT_SIGNING_KEY`, and `QSTASH_NEXT_SIGNING_KEY`.

### 3. Deploy to Vercel
1. Import this repository in **Vercel Dashboard → Add New → Project** (Next.js + `api/index.py` are auto-detected via `vercel.json`).
2. Generate a 32-byte signing secret:
   ```bash
   node -e "console.log(require('crypto').randomBytes(32).toString('hex'))"
   ```
3. Configure **Environment Variables** in Vercel:

| Variable | Required | Description |
| :--- | :---: | :--- |
| `R2_ACCOUNT_ID` | Yes | 32-char hex Cloudflare Account ID |
| `R2_ACCESS_KEY_ID` | Yes | R2 Account API Token Access Key ID |
| `R2_SECRET_ACCESS_KEY` | Yes | R2 Account API Token Secret Access Key |
| `R2_BUCKET_NAME` | Yes | Exact R2 bucket name |
| `DOWNLOAD_SIGNING_SECRET` | Yes | 32+ char random hex secret for HMAC 5m tokens |
| `QSTASH_TOKEN` | Prod | Upstash QStash (US) token |
| `QSTASH_CURRENT_SIGNING_KEY` | Prod | Upstash QStash current signing key |
| `QSTASH_NEXT_SIGNING_KEY` | Prod | Upstash QStash next signing key |
| `APP_BASE_URL` | Prod | Exact live URL, no trailing slash (e.g. `https://morph-dhxb.vercel.app`) |
| `UPSTASH_REDIS_REST_URL` | Optional | Distributed IP rate limiting (falls back to in-memory locally) |
| `UPSTASH_REDIS_REST_TOKEN` | Optional | Upstash Redis REST token |

4. Deploy, then verify `AllowedOrigins` in R2 CORS matches your live Vercel URL.

---

## Local Development

```bash
# Install Node dependencies
pnpm install

# Create Python venv & install dev dependencies
python -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt   # macOS/Linux: .venv/bin/pip

# Configure local env vars
cp .env.example .env.local

# Run Next.js (:3000) + FastAPI (:8000) concurrently
pnpm dev
```

### Verification

```bash
pnpm typecheck   # Strict TypeScript check
pnpm test:py     # 22 pytest tests (converters, R2 SigV4, ephemeral purge, latency)
pnpm build       # Production Next.js build
```

---

## License

MIT — built by [vanrcg.tech](https://vanrcg.tech).
