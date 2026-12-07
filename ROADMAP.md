# `morph` — Project Roadmap

Modular file-to-file conversion workbench powered by pure-Python converters on Vercel, built as a warm-neutral design sibling of [vanrcg.tech](https://vanrcg.tech).

---

## 1. Core Specifications

| Area | Decision |
|---|---|
| **Runtime** | 100% native Vercel (`Next.js` App Router + TypeScript + Tailwind CSS + `Python FastAPI` under `/api/py/` in a single Vercel project; Hobby-compatible, ≤ 250 MB unzipped Python bundle) |
| **Transfer & Storage** | Vercel Blob from Day 1 (direct client-to-Blob upload; bypasses Vercel's 4.5 MB function payload limit) |
| **5-Minute Ephemeral Retention** | Source blob deleted **immediately** after conversion (success or failure). Converted output served via HMAC-signed `/api/download?token=...` (enforces 5-min TTL; returns `410 Gone` after expiry). Deletion guaranteed via Upstash QStash 5-min delayed callback to `/api/cleanup` + lazy purge on expired access. |
| **Access & Abuse Limits** | Zero-auth anonymous utility; single + batch drag-and-drop (ZIP output for batch); 25 MB/file, max 10 files/batch, 10 conversions/hr/IP. |
| **Modularity** | Auto-discovered Python `BaseConverter` plugin registry; `GET /api/py/formats` dynamically drives UI format pickers so adding a converter requires zero frontend edits. |
| **Design System** | Shifted neutral sibling of `vanrcg.tech`: identical typography (`Plus Jakarta Sans`, `Geist`, `JetBrains Mono`), hairline grid, dot-matrix canvas, and `--ease-blueprint` motion, warmed to **stone/graphite** neutrals + **Warm Amber** (`#d97706` light / `#f59e0b` dark) accent. |

---

## 2. System Architecture & Data Flow

```text
Browser (Next.js App Router UI)
  1. GET  /api/py/formats       -> auto-discovered converters + allowed extensions/options
  2. POST /api/blob/upload      -> Next.js mints scoped @vercel/blob client upload token (size/type validated)
  3. PUT  Vercel Blob           -> direct browser-to-Blob upload (<= 25 MB/file, <= 10 files)
  4. POST /api/py/convert       -> FastAPI fetches source blob(s)
                                   -> runs BaseConverter (or batch -> ZIP)
                                   -> uploads output to Vercel Blob
                                   -> deletes source blob(s) immediately (finally block)
                                   -> schedules Upstash QStash t+5m delete callback
                                   -> returns HMAC-signed 5-min download token + expiresAt
  5. GET  /api/download?token=  -> verifies HMAC + exp (5m); streams file or returns 410 Gone + lazy deletes blob
  6. POST /api/cleanup          -> QStash signature-verified webhook deletes output blob at t+5m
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
- **Pure-Python Dependency Budget** (zero native OS binaries like LibreOffice/Pango/Cairo):
  - **Images (`PNG/JPG/WEBP/GIF -> PDF`, `PNG/JPG/WEBP <-> PNG/JPG/WEBP`)**: `Pillow`, `img2pdf`
  - **Text & Markup (`MD/TXT/HTML -> PDF`)**: `markdown`, `fpdf2`
  - **Structured Data (`CSV/JSON -> PDF`)**: stdlib `csv`/`json` + `fpdf2` table renderer
  - **Basic Documents (`DOCX -> PDF`)**: `python-docx` + `fpdf2`
  - **Batch Packaging**: stdlib `zipfile`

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
| `--accent` / `--accent-soft` | `#d97706` / `#fef3c7` | `#f59e0b` / `#451a03` | Active dropzone, progress bar, 5-min TTL ring |

---

## 5. Phased Milestones

### M0 — Repo & Vercel Skeleton
- [ ] Initialize Git repository, Next.js (App Router, TS, Tailwind), and `api/index.py` (FastAPI).
- [ ] Configure `vercel.json` rewrites for `/api/py/:path*` and `requirements.txt`.
- [ ] Add `GET /api/py/health` and verify local dev (`next dev` + `uvicorn`) + baseline Vercel preview deploy.

### M1 — Modular Converter Engine (Python)
- [ ] Implement `BaseConverter` ABC, `registry.py` auto-discovery, and `GET /api/py/formats`.
- [ ] Build MVP converters:
  - `image_to_pdf.py` (`png/jpg/jpeg/webp -> pdf`)
  - `image_convert.py` (`png/jpg/webp <-> png/jpg/webp`, proves non-PDF modularity)
  - `text_to_pdf.py` (`md/txt/html -> pdf`)
  - `data_to_pdf.py` (`csv/json -> pdf`)
  - `docx_to_pdf.py` (basic `docx -> pdf`)
- [ ] Write `pytest` suite with fixture files validating output headers (`%PDF-`, image signatures), batch ZIP output, and graceful failure on corrupt/oversized inputs.

### M2 — Ephemeral Storage, 5-Min TTL & Rate Limiting
- [ ] Implement `/api/blob/upload` (`@vercel/blob` client upload token route enforcing 25 MB/file and allowed extensions).
- [ ] Implement `POST /api/py/convert`: fetch Blob(s) → convert (or ZIP batch) → upload output Blob → delete source Blob(s) immediately in `finally` → schedule Upstash QStash 5-min delete → return HMAC-signed download token.
- [ ] Implement `GET /api/download` (HMAC + 5-min expiry check; streams output or returns `410 Gone` + lazy deletes expired blob) and `POST /api/cleanup` (QStash signature-verified purge).
- [ ] Add IP rate limiting (10 conversions/hr/IP).

### M3 — Workbench UI (`vanrcg.tech` Sibling Design System)
- [ ] Implement `tokens.css` (stone/graphite light + dark `[data-theme="dark"]`, Warm Amber accent, dot-matrix canvas, hairline grid, `--ease-blueprint` transitions).
- [ ] Build single-canvas workbench:
  - Drag-and-drop / file picker zone (single + batch up to 10 files)
  - Dynamic target format selector driven by `GET /api/py/formats`
  - Per-file status queue (`uploading -> converting -> ready`)
  - Live **5:00 monospace TTL countdown** + download button (transitions to `Expired & Purged` at `0:00`)
- [ ] Add `// morph` header, theme toggle, and supported-formats matrix drawer.

### M4 — Hardening, Verification & Production Deploy
- [ ] Audit Python bundle size (< 250 MB) and execution time on 25 MB / 10-file batch inputs within Vercel Hobby limits.
- [ ] Run Playwright E2E smoke tests: single file → PDF, batch → ZIP, image → WEBP, expired link → `410 Gone`.
- [ ] Configure production env vars (`BLOB_READ_WRITE_TOKEN`, `QSTASH_TOKEN`, `QSTASH_CURRENT_SIGNING_KEY`, `QSTASH_NEXT_SIGNING_KEY`, `DOWNLOAD_SIGNING_SECRET`) and deploy to Vercel.

### M5 — Post-MVP Expansion (Plug-in Converters)
- [ ] Drop new pure-Python modules into `api/converters/` with zero frontend changes: `pdf -> txt/images`, `csv <-> xlsx/json`, `md -> html`, PDF merge/split/compress.
- [ ] Optional Phase 2: add a `RemoteConverter` adapter backed by a containerized Gotenberg/LibreOffice worker if pixel-perfect `PPTX/XLSX/DOCX -> PDF` fidelity is needed later.

---

## 6. Key Constraints & Guardrails
- **Bundle Size**: Keep `requirements.txt` strictly pure-Python/lightweight wheels (`Pillow`, `img2pdf`, `fpdf2`, `markdown`, `python-docx`, `fastapi`, `httpx`) to stay well under Vercel's 250 MB unzipped limit.
- **Zero-Leak Cleanup**: Always wrap conversion in `try/finally` so source blobs are purged even when conversion fails; combine QStash delayed delete + lazy delete on `/api/download` so no file survives past 5 minutes on Vercel Hobby.
- **Security**: Validate file magic bytes (not just filename extensions) before converting; sign download tokens with HMAC-SHA256 + `exp` timestamp; verify QStash signatures on `/api/cleanup`.
