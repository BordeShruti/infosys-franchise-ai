# Docker Implementation Report — Part D2

- **Project:** FranchiseOps AI – Infosys Springboard Internship 7.0 (Milestone 4)
- **Primary Reference:** [DOCKER_ANALYSIS_REPORT.md](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/DOCKER_ANALYSIS_REPORT.md)
- **Date:** 2026-12-02 (IST)
- **Scope:** Created production Docker deployment configuration inside [Milestone-4](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4), applied one minimal non-root `MPLCONFIGDIR` fix in `app/config.py`, and ran pre-build validations *(stopped before Docker image build as instructed)*.

---

## 1. Created Deployment Files (`Milestone-4/`)

| File | Purpose & Key Configuration |
|---|---|
| [Dockerfile](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/Dockerfile) | `python:3.11-slim` base; installs `curl`, `libgomp1`, `ca-certificates`; installs `torch>=2.10.0,<2.11` from configurable `TORCH_INDEX_URL` (CPU wheels default to avoid multi-GB CUDA pulls on CPU builds) + pinned `requirements.txt`; creates non-root `appuser` (UID `1000`); copies `app/` + `validated_taught_questions.csv` + LF-normalized `entrypoint.sh`; creates writable `/data`, `/data/inbox`, `/hf_cache`, `/tmp/matplotlib`, `/app/runtime_data`; exposes `8000`; adds `/api/health` `HEALTHCHECK`. No large AI models are downloaded at build time. |
| [docker-compose.yml](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/docker-compose.yml) | Single service `franchiseops` (`8000:8000`), `APP_KIND=Franchise`, `APP_DATA_DIR=/data`, `PERSIST_DIR=/data`, `AI_MODE=auto` default, `HF_HOME=/hf_cache`, `MPLCONFIGDIR=/tmp/matplotlib`, named volumes `app_data:/data` and `hf_cache:/hf_cache`, `restart: unless-stopped`, and `/api/health` healthcheck. CPU deployment requires no NVIDIA hardware. |
| [docker-compose.gpu.yml](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/docker-compose.gpu.yml) | NVIDIA GPU Compose overlay setting `TORCH_INDEX_URL=https://download.pytorch.org/whl/cu121`, `AI_MODE=full`, `NVIDIA_VISIBLE_DEVICES=all`, and `deploy.resources.reservations.devices` (`driver: nvidia`, `count: 1`, `capabilities: [gpu]`). |
| [entrypoint.sh](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/entrypoint.sh) | Strict LF line endings (`CRLF count = 0`); validates non-root write access to `/data` and `/hf_cache`; avoids Colab `/content` paths; initializes fresh persistent SQLite + 60 baseline taught questions safely only when `franchise_database.db` does not exist; optionally imports `/app/validated_taught_questions.csv` without duplicates when `IMPORT_VALIDATED_TAUGHT=1`; launches `exec uvicorn server:app --host 0.0.0.0 --port "$PORT" --workers 1` so `SIGTERM`/`SIGINT` reaches PID 1 cleanly. |
| [requirements.txt](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/requirements.txt) | Pinned runtime stack (`fastapi==0.143.0`, `uvicorn[standard]==0.54.0`, `starlette==1.7.0`, `pydantic==2.13.4`, `python-multipart==0.0.6`, `PyJWT==2.8.0`, `pandas==2.3.3`, `numpy==2.4.6`, `scipy==1.17.0`, `scikit-learn==1.8.0`, `matplotlib==3.11.0`, `reportlab==5.0.0`, `openpyxl==3.1.5`, `pypdf==6.7.0`, `transformers==5.1.0`, `sentence-transformers==5.2.2`, `huggingface-hub==1.4.1`, etc.). |
| [.env.example](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/.env.example) | Complete non-secret environment template documenting storage, auth/JWT/admin secrets, worker cadence, `IMPORT_VALIDATED_TAUGHT`, HF cache/offline flags, and `AI_MODE`. |
| [.dockerignore](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/.dockerignore) | Excludes `.git`, `.env`, all `*.db`/`*.db-wal`/`*.db-shm` (including `franchise_database (2).db`), `app/runtime_data/`, `.jwt_secret`, `inbox/`, `__pycache__/`, logs, model binaries (`.gguf`/`.safetensors`), and test screenshots/reports. |

---

## 2. Modified Application Files (`Milestone-4/app/`)

Only one minimal compatibility change was made; all Member 4 Copilot routing, SQL, RAG, RBAC, follow-up, and Teach import fixes remain preserved untouched:

- **[config.py](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/app/config.py#L4-L10):** Updated `MPLCONFIGDIR` initialization to honor a pre-configured `MPLCONFIGDIR` environment variable and fall back to `/tmp/matplotlib` on `OSError`, preventing `PermissionError` if non-root `appuser` cannot create `<APP_DIR>/runtime_data/matplotlib` before reading `APP_DATA_DIR`.

---

## 3. Pre-Build Configuration & Validation Results

| Check | Outcome | Observed Result |
|---|---|---|
| `docker-compose -f docker-compose.yml config` | **PASS** | Resolved valid Compose schema (`franchiseops`, `8000:8000`, `app_data:/data`, `hf_cache:/hf_cache`, `AI_MODE: auto`, `unless-stopped`, `/api/health`) |
| `docker-compose -f docker-compose.yml -f docker-compose.gpu.yml config` | **PASS** | Valid GPU overlay (`cu121`, `AI_MODE: full`, NVIDIA GPU reservation) |
| `sh -n Milestone-4/entrypoint.sh` *(Git Bash POSIX sh)* | **PASS** | Exit code `0`; valid POSIX shell syntax |
| `entrypoint.sh` line ending audit | **PASS** | `CRLF count: 0` (`2883` bytes, pure LF `\n`) |
| `py_compile` across `app/*.py` & `tests/*.py` | **PASS** | `52 / 52` Python files compiled cleanly (`0` errors) |
| `requirements.txt` dependency self-consistency (`23` packages) | **PASS** | `0` mutual specifier conflicts among all 23 declared packages |
| Host Python environment `python -m pip check` | **INFO** | Pre-existing host packages outside `requirements.txt` (`mcp`, `open-webui`, `numba`, `spacy`, `thinc`, `opentelemetry`, `unstructured-client`) show host-env mismatches unrelated to isolated container `requirements.txt` |
| `config.py` override probe | **PASS** | Confirmed `APP_DATA_DIR` and `MPLCONFIGDIR` env overrides take effect cleanly |

---

## 4. Explicit Remaining Blockers & Honest Disclosure

1. **Docker Desktop Daemon Inactive:** `docker info` fails with `open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified`. **Resolution before Part D3 build:** Start **Docker Desktop** on Windows and wait until `docker info` returns exit code `0`.
2. **Missing `AI_MODE` Runtime Switch in `app/gpu.py`:** Passing `AI_MODE=auto/full/lite/off` sets the container environment variable as specified, **but `gpu.py` itself does not implement `AI_MODE` gating or CPU GGUF `LITE` inference yet** (`gpu.start()` still invokes all 4 HuggingFace loader threads and `_load_llm()` raises when CUDA is absent). Explicit `AI_MODE` routing in `gpu.py` remains pending.
3. **Missing Frontend Vendor Libraries (`Milestone-4/app/static/vendor/`):** `echarts.min.js`, `leaflet.js`, `leaflet.css`, `topojson-client.min.js`, `world.topo.json`, and `fonts/inter-latin-*.woff2` are not present in `app/static/`. Until added to `app/static/vendor/`, browser UI rendering fails with `ReferenceError: echarts is not defined` unless shimmed or provided.
4. **Local Host Resource & GPU Constraints:** Host has `11.0 GB` free disk on `C:\`, `7.33 GB` RAM, and no NVIDIA GPU/VRAM. CPU `OFF` builds (`python:3.11-slim` + CPU PyTorch) are feasible once Docker Desktop is started and disk headroom is verified; `FULL` GPU mode requires an external NVIDIA GPU host with CUDA drivers + NVIDIA Container Toolkit and cached/downloaded `Qwen2.5` & `NLLB-200` weights.

---

## 5. Next Steps (Awaiting Approval for Part D3 Build)

1. Start Docker Desktop on Windows and verify `docker info` succeeds (`Server` section active).
2. Confirm whether to proceed with **Part D3 (CPU Docker Image Build & Container Verification)** with `AI_MODE=off` / `IMPORT_VALIDATED_TAUGHT=1`.
3. Coordinate adding missing `static/vendor/*` assets and `gpu.py` `AI_MODE` routing if browser UI in Docker and `OFF`/`LITE`/`AUTO` switches are to be tested inside the container.
