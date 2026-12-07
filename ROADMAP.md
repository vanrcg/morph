# `mOrph` — Project Roadmap

Modular file-to-file conversion workbench powered by pure-Python converters on Vercel + Cloudflare R2, built as a warm-neutral design sibling of [vanrcg.tech](https://vanrcg.tech).

---

## 1. Core Specifications

| Area | Decision |
|---|---|
| **Runtime** | 100% native Vercel (`Next.js` App Router + TypeScript + Tailwind CSS + `Python FastAPI` under `/api/py/` in a single Vercel project; Hobby-compatible, ≤ 250 MB unzipped Python bundle) |
| **Transfer & Storage** | **Cloudflare R2** (private S3-compatible bucket, $0 egress, 10 GB free). Direct browser-to-R2 presigned `PUT` uploads bypass Vercel's 4.5 MB payload limit. Zero-bloat S3v4 signing: `aws4fetch` (~4 KB) in Next.js + pure-Python SigV4 over `httpx` (0 MB added) in Python. |
| **5-Minute Ephemeral Retention** | Source R2 objects deleted **immediately** after conversion (success or failure). Converted output served via HMAC-signed `/api/download?token=...` (enforces 5-min TTL: returns `410 Gone` + lazy R2 delete after expiry; when valid, returns `302 Redirect` to a 60-second R2 presigned `GET` URL). Guaranteed purge at `t+5m` via Upstash QStash `/api/cleanup` + optional 1-day R2 Lifecycle Rule safety net. |
| **Access & Abuse Limits** | Zero-auth anonymous utility; single + batch drag-and-drop (ZIP output for batch); 25 MB/file, max 10 files/batch, 10 conversions/hr/IP. |
| **Modularity** | Auto-discovered Python `BaseConverter` plugin registry; `GET /api/py/formats` dynamically drives UI format pickers so adding a converter requires zero frontend edits. |
| **Design System** | Shifted neutral sibling of `vanrcg.tech`: simple thin **`mOrph`** wordmark, identical typography (`Plus Jakarta Sans`, `Geist`, `JetBrains Mono`), hairline grid, dot-matrix canvas, and `--ease-blueprint` motion, warmed to **stone/graphite** neutrals + **Warm Amber** (`#d97706` light / `#f59e0b` dark) accent. |

---

## 2. System Architecture & Data Flow

```text
Browser (Next.js App Router UI)
  1. GET  /api/py/formats       -> auto-discovered converters + allowed extensions/options
  2. POST /api/storage/presign  -> Next.js validates ext/size + rate limit, mints R2 presigned PUT URL + key
  3. PUT  Cloudflare R2         -> direct browser-to-R2 upload (<= 25 MB/file, <= 10 files)
  4. POST /api/py/convert       -> FastAPI fetches source R2 object(s) via SigV4 httpx
                                   -> runs BaseConverter (or batch -> ZIP)
                                   -> uploads output to R2 (outputs/<uuid>-<name>)
                                   -> deletes source R2 object(s) immediately (finally block)
                                   -> schedules Upstash QStash t+5m delete callback
                                   -> returns HMAC-signed 5-min download token + expiresAt
  5. GET  /api/download?token=  -> verifies HMAC + exp (5m)
                                   -> valid:   302 Redirect to 60s R2 presigned GET (attachment)
                                   -> expired: lazy R2 delete + 410 Gone
  6. POST /api/cleanup          -> QStash signature-verified webhook deletes output R2 object at t+5m
```

---

## 3. Modular Python Converter Contract

Every converter lives as a self-contained module in `api/converters/` subclassing `BaseConverter`:

```python
class BaseConverter(ABC):
    id: str
    source_exts: tuple[str, ...]
    target_exts: tuple[str, ...]
    category: str
    max_size_mb: int = 25

    @abstractmethod
    def convert(
        self,
        input_bytes: bytes,
        source_ext: str,
        target_ext: str,
        options: dict | None = None,
    ) -> bytes: ...
```

- **Auto-Discovery**: `api/converters/registry.py` scans `api/converters/*.py` on startup, indexes `(source_ext, target_ext) -> Converter`, and exposes metadata via `GET /api/py/formats`.
- **Pure-Python Dependency Budget** (zero native OS binaries, zero `boto3` bloat):
  - **Images (`PNG/JPG/WEBP/GIF -> PDF`, `PNG/JPG/WEBP <-> PNG/JPG/WEBP`)**: `Pillow`, `img2pdf`
  - **Text & Markup (`MD/TXT/HTML -> PDF`)**: `markdown`, `fpdf2`
  - **Structured Data (`CSV/JSON -> PDF`)**: stdlib `csv`/`json` + `fpdf2` table renderer
  - **Basic Documents (`DOCX -> PDF`)**: `python-docx` + `fpdf2`
  - **Batch Packaging & R2 SigV4**: stdlib `zipfile`, `hmac`, `hashlib` + `httpx`

---

## 4. Design System Tokens (`vanrcg.tech` Warm Sibling)

Inherits `vanrcg.tech`'s typography (`Plus Jakarta Sans`, `Geist`, `JetBrains Mono`), hairline grid, dot-matrix background, and easing (`--ease-blueprint: cubic-bezier(.16, 1, .3, 1)`), shifted to warm stone/graphite with a Warm Amber functional accent:

| Token | Light (Warm Stone) | Dark (Graphite) | Role |
|---|---|---|---|
| `--bg-primary` / `--bg-canvas` | `#fafaf9` | `#0c0a09` | Page & dot-matrix canvas |
| `--surface-tile` | `#ffffff` | `#141210` | Primary workbench card |
| `--surface-box` / `-hover` | `#f5f5f4` / `#e7e5e4` | `#1c1917` / `#292524` | Dropzone, format pills, file rows |
| `--text-primary` / `-muted` | `#1c1917` / `#78716c` | `#fafaf9` / `#a8a29e` | Primary ink & metadata |
| `--border-grid` / `-strong` | `#e7e5e4` / `#1c1917` | `#292524` / `#fafaf9` | Hairline grid & high-contrast focus |
| `--accent` / `--accent-soft` | `#d97706` / `#fef3c7` | `#f59e0b` / `#451a0366` | Active dropzone, progress bar, 5-min TTL bar |

---

## 5. Phased Milestones

### M0 — Repo & Vercel Skeleton *(Completed)*
- [x] Initialize `morph` Git repository, Next.js 15 (App Router, TS, Tailwind v4), and `api/index.py` (FastAPI).
- [x] Configure `vercel.json` rewrites for `/api/py/:path*` and `requirements.txt`.
- [x] Add `GET /api/py/health` and verify local dev + `pytest`.

### M1 — Modular Converter Engine (Python) *(Completed)*
- [x] Implement `BaseConverter` ABC, `registry.py` auto-discovery, magic-byte validation, and `GET /api/py/formats`.
- [x] Build MVP converters: `image_to_pdf.py`, `image_convert.py`, `text_to_pdf.py`, `data_to_pdf.py`, `docx_to_pdf.py`.
- [x] Write `pytest` suite validating output headers (`%PDF-`, image signatures), batch ZIP output, and error paths.

### M2 — Ephemeral Cloudflare R2 Storage, 5-Min TTL & Rate Limiting *(Migrated to R2)*
- [x] Implement `POST /api/storage/presign` (`aws4fetch` S3v4 presigned PUT URL enforcing 25 MB/file and allowed extensions).
- [x] Implement `POST /api/py/convert`: fetch R2 object(s) via pure-Python SigV4 `httpx` → convert (or ZIP batch) → upload output to R2 → delete source R2 object(s) immediately in `finally` → schedule Upstash QStash 5-min delete → return HMAC-signed download token.
- [x] Implement `GET /api/download` (HMAC + 5-min expiry check; `302 Redirect` to 60s R2 presigned GET, or `410 Gone` + lazy R2 delete) and `POST /api/cleanup` (QStash signature-verified R2 purge).
- [x] Add IP rate limiting (10 conversions/hr/IP).

### M3 — Workbench UI (`vanrcg.tech` Sibling Design System) *(Completed)*
- [x] Implement stone/graphite light + dark `[data-theme="dark"]` tokens, Warm Amber accent, dot-matrix canvas, hairline grid, and thin **`mOrph`** branding.
- [x] Build single-canvas workbench with drag-and-drop batch queue, dynamic `/api/py/formats` target picker, live **5:00 monospace TTL countdown**, theme toggle, and Formats Matrix drawer.

### M4 — Hardening, Verification & Production Deploy
- [ ] Configure Cloudflare R2 bucket CORS rule (`AllowedMethods: ["PUT", "GET"]`, `AllowedHeaders: ["content-type"]`) and optional 1-day Lifecycle Rule safety net.
- [ ] Audit Python bundle size (< 250 MB) and execution time on 25 MB / 10-file batch inputs within Vercel Hobby limits.
- [ ] Run Playwright E2E smoke tests: single file → PDF, batch → ZIP, image → WEBP, expired link → `410 Gone`.
- [ ] Configure production env vars (`R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME`, `QSTASH_TOKEN`, `QSTASH_CURRENT_SIGNING_KEY`, `QSTASH_NEXT_SIGNING_KEY`, `DOWNLOAD_SIGNING_SECRET`, `APP_BASE_URL`) and deploy to Vercel.

### M5 — Post-MVP Expansion (Plug-in Converters)
- [ ] Drop new pure-Python modules into `api/converters/` with zero frontend changes: `pdf -> txt/images`, `csv <-> xlsx/json`, `md -> html`, PDF merge/split/compress.
- [ ] Optional Phase 2: add a `RemoteConverter` adapter backed by a containerized Gotenberg/LibreOffice worker if pixel-perfect `PPTX/XLSX/DOCX -> PDF` fidelity is later needed.

---

## 6. Key Constraints & Guardrails
- **Bundle Size**: Zero `boto3` (~80 MB saved); pure-Python SigV4 over `httpx` keeps Python dependencies well under Vercel's 250 MB unzipped limit.
- **Zero-Leak Cleanup**: Always wrap conversion in `try/finally` so source R2 objects are purged even on failure; combine QStash delayed delete + lazy delete on `/api/download` + optional 1-day R2 Lifecycle Rule.
- **Security**: Validate file magic bytes before converting; keep R2 bucket private; sign download tokens with HMAC-SHA256 + `exp`; verify QStash signatures on `/api/cleanup`.
