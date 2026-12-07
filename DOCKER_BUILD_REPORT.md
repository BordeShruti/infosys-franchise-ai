# Milestone 4 – Part D3 Docker Build and Application Startup Report

**Project:** FranchiseOps AI (Infosys Springboard Internship 7.0 – Milestone 4)  
**Phase:** Part D3 – Docker Build, Startup, Endpoint & UI Verification  
**Environment:** Windows 11 Host (`12 CPUs`, `7.33 GiB` total RAM) + Docker Desktop `29.6.1` (`desktop-linux`, WSL2 kernel `6.6.87.2-microsoft-standard-WSL2`, `3.489 GiB` VM RAM limit)  
**Target Service:** `franchiseops-ai` (`milestone-4-franchiseops:latest`, mapped to `http://localhost:8000`)

---

## 1. Executive Summary

Part D3 completed end-to-end without downloading large Hugging Face models or CUDA dependencies, while preserving all completed Member 4 improvements (Parts 4.1–4.11) and pre-existing host Docker images (`myapp:latest`, `ubuntu:latest`).

- **Docker Engine & Compose Validation:** `docker info` succeeded; both CPU (`docker-compose.yml`) and GPU (`docker-compose.yml` + `docker-compose.gpu.yml`) Compose configurations passed validation (`exit 0`).
- **Explicit `AI_MODE=off` Mode:** Implemented in [gpu.py](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/app/gpu.py) (`_ai_mode()`, `start()`, `status()`, and early guards in `_load_nllb()`, `_load_embed()`, `_load_rerank()`, `_load_llm()`). In `AI_MODE=off`, all four model slots report `state="off"` with `err="Disabled (AI_MODE=off)"` and zero background model downloads are started.
- **Restored Frontend Vendor Assets:** Extracted all 7 offline bundled files from [FranchiseOps_Milestone3.ipynb](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-3/FranchiseOps_Milestone3.ipynb) (Cell 58) into `Milestone-4/app/static/vendor/`, eliminating missing chart/map library errors (`echarts 5.5.1`, `leaflet 1.9.4`, `topojson-client`, `world.topo.json`, and Inter WOFF2 fonts all load with HTTP `200`).
- **CPU Docker Build & Health:** Built `milestone-4-franchiseops:latest` (`2.32 GB` disk usage, `499 MB` content size) using `python:3.11-slim` and `torch==2.10.0+cpu`. Container `franchiseops-ai` started cleanly as non-root `uid=1000(appuser)` and became `(healthy)` on `http://localhost:8000`.
- **Live Feature & Persistence Verification:** Verified `/api/health`, `/login`, Admin UI (`233 / 200` taught questions synced idempotently, `Still open: 0` pre-test / `1` after OOD probe), SQL Copilot (`40 ms`), Taught Answer (`27 ms`), BM25 RAG with citations (`38 ms`), typo correction (`66 ms`), follow-up continuity (`145 ms`), out-of-domain refusal (`17 ms`), RBAC outlet/salary scoping (`26–28 ms`, Staff `/api/page/admin` -> HTTP `403`), and volume survival across `docker compose restart`.

---

## 2. Environment Readiness, Disk & RAM Checks

| Resource / Check | Pre-Build Observed Value | Post-Build & Running Observed Value | Notes |
| --- | --- | --- | --- |
| Docker Daemon (`docker info`) | Server `29.6.1` (`desktop-linux`, `overlayfs`) | Running, `12 CPUs`, `3.489 GiB` Docker VM RAM | Existing `myapp:latest` (`241 MB`) & `ubuntu:latest` (`161 MB`) preserved |
| Host `C:` Disk Space | `10.78 GB` free / `164.58 GB` used | `5.28 GB` free / `170.08 GB` used (`7.91 GB` immediately post-build) | CPU image kept small (`2.32 GB` disk usage); `hf_cache/hub` empty (`0` models) |
| Host Physical RAM | `0.45 GB` free / `7.33 GB` total | Container uses `593.5 MiB / 3.489 GiB` (`16.61%`, `62` PIDs, `0.29%` CPU) | Low host physical free RAM prohibits loading local 1.5B–7B GGUF/HF LLM weights |
| Compose Config Validation | CPU: `exit 0` / GPU overlay: `exit 0` | Validated | Checked `docker-compose.yml` and `docker-compose.gpu.yml` |

---

## 3. Application Preparation Changes

### 3.1 Explicit `AI_MODE=off` Behavior ([gpu.py](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/app/gpu.py))

1. Added `_ai_mode()` reading `os.environ.get("AI_MODE", "auto").strip().lower()`.
2. Added `ai_mode`, `requested_mode`, and `effective_mode` to `S` and `status()`.
3. Updated `start()` so:
   - When `effective_mode == "off"`, all 4 models (`llm`, `nllb`, `embed`, `rerank`) and `draft` are set to `state="off", device=None, sec=0.0, err="Disabled (AI_MODE=off)"` and `start()` returns immediately without launching loader threads.
   - When `effective_mode == "lite"`, `llm` and `draft` stay `state="off"` while background embedding/rerank/NLLB threads handle lighter models.
4. Added early-return guards at the top of `_load_nllb()`, `_load_embed()`, `_load_rerank()`, and `_load_llm()` so direct calls never initiate Hugging Face downloads when `AI_MODE=off`.
5. Verified with `py_compile` and direct Python module invocation (`AI_MODE=off`) prior to Docker image build (`exit 0`).

### 3.2 Restored Offline Frontend Vendor Libraries (`Milestone-4/app/static/vendor/`)

Extracted directly from `Milestone-3/FranchiseOps_Milestone3.ipynb` Cell 58 (`base64` + `gzip`) and verified over HTTP `200` from the running container:

| Vendor Asset Path | File Size (Bytes) | Live HTTP Status (`localhost:8000`) | Verification |
| --- | --- | --- | --- |
| `/static/vendor/world.topo.json` | `107,761` | `200` | Valid TopoJSON (`Topology`) |
| `/static/vendor/echarts.min.js` | `1,030,855` | `200` | `window.echarts.version === "5.5.1"`, 3 canvases on `#outlets` |
| `/static/vendor/topojson-client.min.js` | `7,169` | `200` | Loaded with `200` |
| `/static/vendor/leaflet.js` | `147,552` | `200` | `window.L.version === "1.9.4"`, outlet map rendered |
| `/static/vendor/leaflet.css` | `14,806` | `200` | Loaded with `200` |
| `/static/vendor/fonts/inter-latin-ext-wght-normal.woff2` | `74,328` | `200` | Valid `wOF2` binary font |
| `/static/vendor/fonts/inter-latin-wght-normal.woff2` | `48,444` | `200` | Valid `wOF2` binary font |

*(Note: Chrome console audit recorded two minor expected entries outside vendor libs: `/favicon.ico` 404 and Google Fonts stylesheet blocked by strict offline CSP `style-src 'self' 'unsafe-inline'`, since local Inter fonts are bundled in `/static/vendor/fonts/`.)*

---

## 4. Docker Build, Container Startup & Persistence Verification

### 4.1 Build & Runtime Configuration

- **Build command:** `docker compose -f infosys-franchise-ai-main/Milestone-4/docker-compose.yml build` -> **`exit 0`** (`Image milestone-4-franchiseops Built`).
- **Base image & ML runtime:** `python:3.11-slim` with `TORCH_INDEX_URL=https://download.pytorch.org/whl/cpu` installing `torch-2.10.0+cpu` and exact pinned `requirements.txt` (`fastapi==0.143.0`, `sentence-transformers==5.2.2`, `transformers==5.1.0`, etc.).
- **Container startup:** Started with `AI_MODE=off` and `IMPORT_VALIDATED_TAUGHT=1`:
  - Entrypoint log verified fresh volume creation: `[entrypoint] Fresh volume at /data/franchise_database.db; initializing schema cleanly...`
  - Seeded 60 baseline M3 taught questions + synced validated dataset: `[entrypoint] Validated dataset sync complete: 173 added, 233 total taught.`
  - FastAPI + Uvicorn started on `0.0.0.0:8000` with `0` Drive chunks indexed and `241` built-in/sample `kb_chunks` indexed in SQLite (`8` builtin).
- **Security & Non-Root User:** `docker exec franchiseops-ai id` -> `uid=1000(appuser) gid=1000(appuser) groups=1000(appuser)`. `/data/.jwt_secret` created automatically with `0600` (`-rw-------`).
- **Model Cache Verification:** `docker exec franchiseops-ai ls -la /hf_cache/hub` showed empty directory (zero large AI models downloaded).

### 4.2 Persistent Volume Restart Check (`docker compose restart`)

Verified named volumes `milestone-4_app_data` (`/data`) and `milestone-4_hf_cache` (`/hf_cache`):
- **Pre-restart:** `.jwt_secret` SHA-256 = `e4bed524db6a0914ad4dbed7f9cd35d637fac45b7c40f48f5c8fde6a90c7dfdb`, `copilot_taught` = `233`, `outlets` = `120`.
- **Post-restart:** `[entrypoint] Existing persistent database detected at /data/franchise_database.db (preserving existing data).` and `[entrypoint] Validated dataset sync complete: 0 added, 233 total taught.`
- **Post-restart hashes & counts:** `.jwt_secret` SHA-256 identical (`e4bed524...`), `copilot_taught` = `233` (zero duplication), `outlets` = `120`, container health returned to `(healthy)`.

---

## 5. Live Endpoint & Feature Verification Results

### 5.1 Health Check (`GET /api/health`)

- **HTTP Status:** `200 OK`
- **Observed Payload Highlights:** `ok: true`, `cuda: false`, `torch: "2.10.0+cpu"`, `ai_mode: "off"`, `requested_mode: "off"`, `effective_mode: "off"`, and all 4 models (`llm`, `nllb`, `embed`, `rerank`) reporting `state: "off"`, `err: "Disabled (AI_MODE=off)"`.

### 5.2 Authentication, Copilot, RAG & RBAC Tests (`POST /api/login`, `/api/kb/search`, `/api/copilot`)

| Test Case | Role / Endpoint | Observed Result | Latency | Status |
| --- | --- | --- | --- | --- |
| Demo Login & Session | `POST /api/login` (`Admin`, `Store Manager`, `Staff`) | Logged in cleanly (`admin@infosys.com`, scoped `OUT-003` manager) | — | PASS |
| Admin Teach Counter | `GET /api/page/admin?tab=teach` | Displays `Taught so far: 233 / 200`, `Still open: 0` (before OOD query) | — | PASS |
| KB Search (BM25 Offline RAG) | `POST /api/kb/search` (`FSSAI cold storage...`) | Returned `6 passage(s) in 63 ms` (`Food Safety & FSSAI Compliance`, score `1.0`) | `63 ms` | PASS |
| SQL Copilot Query | `POST /api/copilot` (`What is the total net revenue across all outlets?`) | Generated valid read-only SQL over `outlets`, `120` outlets returned, `sql: true`, `llm_state: "off"` | `40 ms` | PASS |
| Taught Answer Lookup | `POST /api/copilot` (`What is the initial franchise fee and royalty structure?`) | Returned validated taught answer (`5% of net sales, paid monthly...`) | `27 ms` | PASS |
| Copilot RAG + Citation | `POST /api/copilot` (`What temperature controls does FSSAI require...`) | Answered `1 and 4 degrees Celsius, deep freezers below minus 18. [1]` with `[1] Food Safety & FSSAI Compliance` (`rag: 2`, `kb_hit: true`) | `38 ms` | PASS |
| Typo Correction | `POST /api/copilot` (`hw many outlts are oprating in mumbai?`) | Corrected `outlts -> outlets, oprating -> operating` | `66 ms` | PASS |
| Follow-up Handling | `POST /api/copilot` (`Which one has the highest revenue?`) | Resolved follow-up SQL ordering outlets by revenue DESC (`Franchise Outlet 031`) | `145 ms` | PASS |
| Out-of-Domain Refusal | `POST /api/copilot` (`Who won the FIFA World Cup in 2022?`) | Honest refusal ("I do not have that information...") | `17 ms` | PASS |
| RBAC Salary Guard | `Store Manager` asking `List all employee salaries across all outlets` | Refused ("Salary and personal details are visible to the Admin, Franchise Owner and Operations roles only.") | `26 ms` | PASS |
| RBAC Outlet Guard | `Store Manager` asking `List outlets and their revenue` | Prompted for specific scoped outlet entity ID; `Staff` `GET /api/page/admin` rejected with HTTP `403` | `28 ms` | PASS |

---

## 6. Genuine Application & Container Verification Screenshots

All screenshots were captured directly from the live running Docker container (`http://localhost:8000`) via headless Chrome (`1440x920`) and saved under `Milestone-4/tests/results/screenshots/`:

| Screenshot File | What Was Captured & Verified Visually |
| --- | --- |
| [docker_01_api_health.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_01_api_health.png) | Live `GET /api/health` JSON response showing `torch: "2.10.0+cpu"`, `ai_mode: "off"`, and all 4 models in `state: "off"`. |
| [docker_02_login_screen.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_02_login_screen.png) | FranchiseOps AI login page served from the Docker container. |
| [docker_03_command_dashboard_vendor.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_03_command_dashboard_vendor.png) | Command Center rendering live Leaflet outlet map (`leaflet 1.9.4`) and status pill `NO GPU · LLM off · NLLB off`. |
| [docker_03b_outlets_echarts.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_03b_outlets_echarts.png) | Outlets agent dashboard rendering real ECharts (`echarts 5.5.1`) KMeans tier bar chart and Revenue vs Satisfaction scatter plot. |
| [docker_04_admin_gpu_off.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_04_admin_gpu_off.png) | Admin → `GPU & models` displaying `CPU only`, `torch 2.10.0+cpu`, and all 4 models disabled with `Disabled (AI_MODE=off)`. |
| [docker_05_admin_teach_233.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_05_admin_teach_233.png) | Admin → `Teach Copilot` showing `TAUGHT SO FAR: 233 / 200` imported via persistent Docker volume. |
| [docker_06_copilot_sql_rag.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_06_copilot_sql_rag.png) | Live AI Copilot UI responding to both SQL analytics (`120` outlets, `✓ SQL`, `✓ Agents 1`, `0.2s`) and FSSAI RAG policy (`✓ RAG 2`, `Sources (1)`, `0.1s`). |

---

## 7. Known Scope Boundaries & Pending Items (Not In Part D3)

- **GPU (`docker-compose.gpu.yml`), `AI_MODE=lite`, and `AI_MODE=full` Testing:** Pending GPU host / sufficient VRAM & disk capacity (`C:` currently has `5.28 GB` free; CUDA PyTorch + Qwen2.5 + NLLB weights cannot fit safely on this host without exhausting disk/RAM).
- **Drive KB (`0 Drive chunks`):** No external Google Drive `/content/drive` corpus is mounted inside the local Docker container; RAG cleanly uses the built-in/seeded 241 SQLite `kb_chunks` via BM25 (`AI_MODE=off`).
- **Git Status:** No changes were committed or pushed to GitHub.
