# Docker Environment & Application Analysis Report — Part D1

- **Project:** FranchiseOps AI – Infosys Springboard Internship 7.0 (Milestone 4)
- **Target Application Copy:** [Milestone-4/app](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/app)
- **Date:** 2026-12-02 (IST)
- **Scope:** Environment readiness audit, application runtime inspection, official requirements gap check, blocker list, and Docker implementation plan *(no Docker files created and no application source modified in Part D1)*.

---

## 1. Host Docker, WSL2 & Hardware Environment

| Check | Measured Output / Status | Readiness |
|---|---|---|
| **Docker CLI** | `Docker version 29.6.1, build 8900f1d` (context `desktop-linux`), `Buildx v0.35.0-desktop.2` | Installed |
| **Docker Compose** | `Docker Compose version v5.3.0` (`docker-compose` / `docker compose` plugin) | Installed |
| **Docker Desktop / Daemon** | `failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine` (`exit 1`) | **Not running** — must start Docker Desktop before image build/run |
| **WSL2 (Windows)** | `Default Distribution: docker-desktop`, `Default Version: 2` (`wsl --status` exit `0`) | Ready |
| **Python Runtime (Host)** | `3.11.6` (`AMD64`) | Ready |
| **CPU** | `AMD64` 6 physical / 12 logical cores | Ready for `OFF` / lightweight CPU |
| **System RAM** | `7.33 GB` total (`0.24 GB` free at inspection under desktop load) | **Constrained** — insufficient headroom for large CPU LLMs alongside Docker Desktop VM |
| **Disk Free (`C:\`)** | `11.0 GB` free of `175.4 GB` total | **Tight** — GPU CUDA PyTorch images + Qwen2.5/NLLB weights exceed `11 GB` free |
| **NVIDIA GPU / Container Toolkit** | `nvidia-smi` not found (`WinError 2`); `torch 2.10.0+cpu`, `cuda=False`, `0.0 GB` VRAM | **Unavailable** on this host (`docker-compose.gpu.yml` requires external NVIDIA GPU host) |
| **Local HF Weight Cache** | Only `sentence-transformers/all-MiniLM-L6-v2` cached under `~/.cache/huggingface/hub` | **Missing** Qwen2.5, NLLB-200, MiniLM-L12-v2, CrossEncoder, and GGUF weights |

---

## 2. Existing Application Architecture Audit (`Milestone-4/app`)

### Entrypoint, Startup & Background Worker
- **Web App:** FastAPI `0.143.0` (`app = FastAPI(...)` in [server.py](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/app/server.py)) served via Uvicorn (`0.54.0`), typically `uvicorn server:app --host 0.0.0.0 --port 8000 --workers 1`.
- **Startup Hook (`@app.on_event("startup")`, `server.py:98-103`):**
  1. Calls `_boot()` (initializes DB/RAG/Colab-free local seed including `taught_questions.csv` and `questions_to_test.txt`, plus `_sync_drive_rag()` and `_warm_up()` threads).
  2. Calls `gpu.start()` (background threads for model loading).
  3. If `NO_WORKER != "1"`, spawns `subprocess.Popen([sys.executable, "worker.py"])` running background live sales ticks (`LIVE_TICK_SEC=5`), agent decision cycles (`LIVE_CYCLE_SEC=60`), escalation, feed polling, and daily digests (`worker.py:10-35`).
- **Concurrency Constraint:** Because `server.py` spawns `worker.py` in `startup()`, running Uvicorn with `--workers > 1` would spawn multiple competing `worker.py` processes writing SQLite simultaneously. Container startup **must** keep `--workers 1` (or set `NO_WORKER=1` and run a single dedicated worker).

### Persistent Storage, RAG Paths & Hugging Face Cache
- **Data Directory (`config.py:12-15`):** `DATA_DIR` resolves `PERSIST_DIR` -> `APP_DATA_DIR` -> `FRANCHISEOPS_DATA_DIR` -> `FREIGHTQUOTE_DATA_DIR` -> `/content/app_data` (Colab fallback) -> `<app>/runtime_data`. Setting `APP_DATA_DIR=/data` directs `DB_PATH` to `/data/franchise_database.db`, `.jwt_secret` to `/data/.jwt_secret`, `.admin_initial` to `/data/.admin_initial`, `access.log`, `errors.log`, and `inbox/`.
- **Hardcoded Matplotlib Directory Issue (`config.py:4-6`):** Before reading `APP_DATA_DIR`, `config.py` creates `<APP_DIR>/runtime_data/matplotlib` (`os.makedirs(_mpl_dir, exist_ok=True)`) and sets `MPLCONFIGDIR`. Under a non-root Docker user, `/app/runtime_data` **must** be writable or `MPLCONFIGDIR` overridden to `/data/matplotlib` (or `/tmp/matplotlib`).
- **RAG Knowledge Base Paths (`rag.py:67-95`):** Built-in policy documents seed from `kb_pack.py` directly into `kb_chunks` in SQLite. External RAG Builder imports read `KB_DRIVE_DIR` (defaults to `/content/drive/MyDrive/FranchiseOps_AI`, safely no-oping when absent).
- **Hugging Face Cache (`gpu.py:43-145`):** Uses standard `huggingface_hub` / `transformers` / `sentence_transformers` cache (`HF_HOME` / `HF_HUB_CACHE`), defaulting to `$HOME/.cache/huggingface`. For non-root execution, `HF_HOME` must point to a writable mounted cache path (e.g. `/hf_cache`).

### Required & Observed Environment Variables
- **Core App / Storage:** `APP_KIND` (`Franchise`), `APP_DATA_DIR` (`/data`), `PERSIST_DIR`, `KB_DRIVE_DIR`, `DRIVE_DB_DIR`, `TZ` (`Asia/Kolkata`), `MPLCONFIGDIR`.
- **Auth & Security:** `DEMO_MODE` (`1` demo / `0` production), `ADMIN_EMAIL_ID`, `ADMIN_PASSWORD`, `JWT_SECRET_KEY`, `METRICS_TOKEN`, `INGEST_KEY`, `RATE_LIMIT_OFF`, `PUBLIC_DOCS`.
- **Worker & Alerts:** `NO_WORKER`, `LIVE_TICK_SEC`, `LIVE_CYCLE_SEC`, `FEED_SEC`, `DB_BACKUP_EVERY`, `DIGEST_EVERY_H`, `EMAIL_ID`, `EMAIL_PASSWORD`, `EMAIL_APP_PASSWORD`, `ALERT_EMAIL_TO`, `USE_PROPHET`.
- **AI & Models:** `LLM_MODEL`, `NLLB_MODEL`, `HF_TOKEN` / `HUGGINGFACE_TOKEN`, `HF_HOME` / `HF_HUB_CACHE`, `HF_HUB_OFFLINE`, `TRANSFORMERS_OFFLINE`, `HF_HUB_ENABLE_HF_TRANSFER`, and target `AI_MODE` (`auto` / `full` / `lite` / `off` — currently missing).

### Health Endpoint, Auth & `AI_MODE` Status
- **Health Check:** `GET /api/health` (`server.py:896`) returns `{"ok": true, "gpu": gpu.status()}` immediately once ASGI accepts connections; `GET /api/ready` (`hardening.py:59`) reports uptime; `GET /api/pulse` reports background worker readiness.
- **Auth & Secrets:** Uses HS256 JWT (`PyJWT==2.8.0`) stored in `HttpOnly` `sid` cookie, progressive lockout, and auto-generated `/data/.jwt_secret` (`0o600`) + `/data/.admin_initial` when secrets are unset (`config.py:38-55`). Colab `google.colab.userdata` is wrapped in `try/except`.
- **`AI_MODE` Status:** **Not implemented.** `gpu.py` (`config.py`, `server.py`) has zero checks for `AI_MODE`; `gpu.start()` always attempts all 4 models (`llm`, `nllb`, `embed`, `rerank`) in background threads, and `_load_llm()` raises if `cuda == False` with no CPU quantized `LITE` path or clean `OFF` skip.

### Frontend Static Assets Audit (`Milestone-4/app/static/`)
- **Present:** `index.html`, `login.html`, `app.js`, `auth.js`, `style.css`, `auth.css`.
- **Missing Vendor Assets (`404` on load):**
  - `/static/vendor/echarts.min.js` (**fatal UI blocker** — `app.js:95` calls `echarts.registerTheme(...)` at top level, halting UI rendering with `ReferenceError: echarts is not defined` if missing!)
  - `/static/vendor/leaflet.js`, `/static/vendor/leaflet.css`, `/static/vendor/topojson-client.min.js`, `/static/vendor/world.topo.json`
  - `/static/vendor/fonts/inter-latin-wght-normal.woff2`, `/static/vendor/fonts/inter-latin-ext-wght-normal.woff2`

### Python Dependencies Discovered via AST & Runtime Audit
- **Core / Installed (`Milestone-4/app` imports):** `fastapi==0.143.0`, `uvicorn==0.54.0`, `starlette==1.7.0`, `pydantic==2.13.4`, `python-multipart==0.0.6` *(required for CSV/KB `UploadFile` endpoints)*, `httpx==0.28.1`, `requests==2.32.5`, `PyJWT==2.8.0`, `pandas==2.3.3`, `numpy==2.4.6`, `scipy==1.17.0`, `scikit-learn==1.8.0`, `matplotlib==3.11.0`, `reportlab==5.0.0`, `openpyxl==3.1.5` *(Excel upload)*, `pypdf==6.7.0` *(PDF KB extract)*, `langdetect==1.0.9`, `torch==2.10.0`, `transformers==5.1.0`, `sentence-transformers==5.2.2`, `huggingface-hub==1.4.1`, `langgraph==1.0.8`.
- **Optional / Missing Packages in Environment:** `hf_transfer`, `PyMuPDF`, `vaderSentiment`, `prophet`, `llama-cpp-python` / `bitsandbytes` (for future `LITE` mode), `domain_freight` (unused unless `APP_KIND=Freight`).

---

## 3. Official Milestone-4 Docker Requirements Gap Assessment

| Requirement | Current State | Gap / Action Needed |
|---|---|---|
| `Dockerfile`, `docker-compose.yml`, `docker-compose.gpu.yml` | Missing | Author cleanly in Part D2 (multi-stage/slim CPU base + NVIDIA CUDA GPU override) |
| `entrypoint.sh`, `.env.example`, `requirements.txt`, `.dockerignore` | Missing | Author in Part D2 (exclude `runtime_data`, `.db`, `__pycache__`, `tests/results/screenshots` from build context cleanly) |
| Port `8000`, `APP_KIND=Franchise`, `APP_DATA_DIR=/data` | Supported in `config.py` / `server.py` CLI | Wire defaults in `entrypoint.sh` & Compose |
| `AI_MODE=auto/full/lite/off` & graceful fallback | **Missing in `gpu.py`** | Coordinate minimal `AI_MODE` routing in `gpu.py` (or separate D2 task if approved) so `off` disables threads, `lite` supports CPU quantized inference, `full` uses CUDA, `auto` selects `full -> lite -> off` |
| Persistent volumes `app_data` (`/data`) & `hf_cache` | Supported via env | Mount `app_data:/data` & `hf_cache:/hf_cache` with non-root ownership |
| Healthcheck `/api/health` | Endpoint exists (`200 OK`) | Add `HEALTHCHECK` using `python -c "import urllib.request..."` or `curl -f http://127.0.0.1:8000/api/health` |
| Non-root execution (`appuser`) | Fails if `/app/runtime_data` or `/data` root-owned | Create UID `1000` `appuser`, `chown` `/app`, `/data`, `/hf_cache` + set `MPLCONFIGDIR=/tmp/matplotlib` |
| Restart `unless-stopped` & NVIDIA GPU support | Not configured | Configure in `docker-compose.yml` + `deploy.resources.reservations.devices` in `docker-compose.gpu.yml` |

---

## 4. Identified Blockers Before Part D2/D3 Execution

1. **Docker Desktop Daemon Stopped:** Cannot build or run containers on this machine until Docker Desktop (`dockerDesktopLinuxEngine`) is started.
2. **Host Disk (`11.0 GB` free) & RAM (`7.33 GB` total, `0.24 GB` free) + No NVIDIA GPU:** Prohibits building multi-GB CUDA GPU containers or caching full `Qwen2.5` + `NLLB-200` weights locally; container builds here must target slim CPU `AI_MODE=off` (and `lite` only if lightweight GGUF weights + disk headroom are freed). GPU deployment (`docker-compose.gpu.yml`) can be authored and Compose-validated cleanly, then executed on a GPU host.
3. **Missing `/static/vendor/*` Frontend Libraries:** `echarts.min.js`, `leaflet.js`, `leaflet.css`, `topojson-client.min.js`, and `world.topo.json` are missing from `Milestone-4/app/static/vendor/`. Without bundling them in the Docker build (or CDN fallback during build), the web UI crashes at `echarts.registerTheme(...)` in offline containers.
4. **Unimplemented `AI_MODE` Switch in `gpu.py`:** Setting `AI_MODE=off` currently still spawns background HuggingFace downloads and logs model state `"failed"` instead of cleanly staying disabled; `AI_MODE=lite` has no CPU quantized loader (`llama-cpp-python` / GGUF).
5. **Non-root `runtime_data/matplotlib` Creation (`config.py:4-6`):** Importing `config` writes inside `/app/runtime_data/matplotlib` before `APP_DATA_DIR` is used, requiring pre-created writable directory or `MPLCONFIGDIR` env override for non-root containers.
6. **Admin Pre-seeded SQLite Path vs Volume Mounts:** `_boot()` in `server.py` seeds `taught_questions.csv` (`60` rows) on an empty DB; post-build/deploy runs should import [validated_taught_questions.csv](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/validated_taught_questions.csv) cleanly into `/data/franchise_database.db` (`233` total) rather than baking a `.db` file inside the Docker image.

---

## 5. Recommended Docker Implementation Plan (Ready for Part D2)

### 1. Base Image & Multi-Profile Strategy
- **CPU / Default (`Dockerfile`):** `python:3.11-slim` (`linux/amd64`), installing minimal OS packages (`curl`, `libgomp1` for `scikit-learn`/`torch`/`llama-cpp-python` OpenMP) and CPU PyTorch wheels (`--index-url https://download.pytorch.org/whl/cpu` when CPU-only to avoid pulling multi-GB CUDA pip wheels into the `11 GB` free disk!), keeping image footprint small.
- **GPU Override (`docker-compose.gpu.yml`):** Extends `docker-compose.yml` via NVIDIA `deploy.resources.reservations.devices` (`driver: nvidia`, `count: 1`, `capabilities: [gpu]`) + `NVIDIA_VISIBLE_DEVICES=all` and optional build arg `TORCH_INDEX_URL=https://download.pytorch.org/whl/cu121` / `nvidia/cuda:12.1.1-runtime-ubuntu22.04` for CUDA deployments.

### 2. Dependency Strategy (`requirements.txt`)
- Pin exact tested core runtime dependencies (`fastapi==0.143.0`, `uvicorn[standard]==0.54.0`, `python-multipart==0.0.6`, `PyJWT==2.8.0`, `httpx==0.28.1`, `requests==2.32.5`, `pandas==2.3.3`, `numpy==2.4.6`, `scipy==1.17.0`, `scikit-learn==1.8.0`, `matplotlib==3.11.0`, `reportlab==5.0.0`, `openpyxl==3.1.5`, `pypdf==6.7.0`, `langdetect==1.0.9`, `langgraph==1.0.8`, `torch==2.10.0`, `transformers==5.1.0`, `sentence-transformers==5.2.2`, `huggingface-hub==1.4.1`).
- Document optional `llama-cpp-python` / `bitsandbytes` in `requirements-lite.txt` or conditional install step so CPU `OFF` builds stay fast and compact.
- Bundle missing `/app/static/vendor/` assets (`echarts`, `leaflet`, `topojson-client`, `world.topo.json`) at build time (or verify offline fallback) so the browser UI operates air-gapped.

### 3. Target Directory & Volume Architecture
```text
Milestone-4/
├── app/                     # Existing Member 4 application source
├── tests/                   # Existing Member 4 test harnesses & results
├── Dockerfile
├── docker-compose.yml       # CPU / OFF / LITE / AUTO orchestration
├── docker-compose.gpu.yml   # NVIDIA GPU override (FULL mode)
├── entrypoint.sh            # Non-root dir prep, effective mode log, exec uvicorn --workers 1
├── .env.example             # Documented safe configuration template (no real secrets)
├── .dockerignore            # Excludes *.db, runtime_data/, __pycache__, tests/results/screenshots, .git
└── requirements.txt
```
- **Volumes:**
  - `app_data:/data` -> holds `franchise_database.db`, `.jwt_secret`, `access.log`, `errors.log`, `inbox/`
  - `hf_cache:/hf_cache` -> mounted with `HF_HOME=/hf_cache`, `HF_HUB_CACHE=/hf_cache/hub`
- **Container User & Startup Sequence (`entrypoint.sh`):**
  1. Ensure `/data`, `/hf_cache`, and `/tmp/matplotlib` exist and are writable by `appuser` (UID `1000`).
  2. Export `TZ=Asia/Kolkata`, `MPLCONFIGDIR=/tmp/matplotlib`, `APP_KIND=${APP_KIND:-Franchise}`, `APP_DATA_DIR=${APP_DATA_DIR:-/data}`, `HF_HOME=${HF_HOME:-/hf_cache}`, `AI_MODE=${AI_MODE:-auto}`.
  3. Launch single-worker ASGI server: `exec uvicorn server:app --host 0.0.0.0 --port "${PORT:-8000}" --workers 1`.
- **Healthcheck & Restart Policy:**
  - `HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=5)"`
  - `restart: unless-stopped` in `docker-compose.yml`.
