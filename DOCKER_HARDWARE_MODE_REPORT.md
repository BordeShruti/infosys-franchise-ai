# Milestone 4 – Part D5 Hardware Mode Integration & Final Deployment Fixes Report

**Project:** FranchiseOps AI (Infosys Springboard Internship 7.0 – Milestone 4)  
**Phase:** Part D5 – Explicit `AI_MODE` (`auto`/`full`/`lite`/`off`), Graceful Fallback, Signal Handling (`Exit 0`) & Final Deployment Verification  
**Environment:** Windows 11 Host + Docker Desktop `29.6.1` (`CPU-only`, container cgroup RAM `3.49 GB` total / `2.69 GB` free, `torch 2.10.0+cpu`)

---

## 1. Summary Matrix (Implemented vs Verified vs Hardware-Blocked)

| Requirement / Capability | Category | Status | Evidence / Notes |
| --- | --- | --- | --- |
| Explicit `AI_MODE` (`auto`, `full`, `lite`, `off`) & RAM/GPU/VRAM `_probe()` | Implemented & Verified | **VERIFIED** | Implemented in [gpu.py](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/app/gpu.py); 16-scenario matrix (`gpu-full`, `gpu-lite`, `cpu-lite`, `cpu-low`) verified (`exit 0`). |
| `AUTO` selects `OFF` on current low-memory CPU machine | Live Container Test | **PASS** | With `AI_MODE=auto`, `/api/health` returned `requested_mode="auto"`, `effective_mode="off"`, `0` HF files downloaded. |
| `OFF` mode never downloads/initializes large AI models | Live Container Test | **PASS** | `_is_off()` blocks all 4 loaders (`llm`, `nllb`, `embed`, `rerank`); `/hf_cache` empty (`""`). |
| Graceful `FULL → LITE → OFF` fallback chain | Implemented & Partially Verified | **VERIFIED (Logic + AUTO->OFF)** | Hardware gating + runtime try/except fallback implemented (`_resolve_mode()`, `_load_llm()`, `_load_lite_llm()`, `_apply_off()`). Actual GPU OOM fallback path unexecuted due to no CUDA GPU. |
| `FULL` mode (`Qwen2.5` + `NLLB-200`) | Implemented Only | **HARDWARE-BLOCKED** | Configured for CUDA GPUs (`>=6 GB VRAM`, `>=8 GB RAM`); execution blocked on this host (no NVIDIA GPU, `5.28 GB` disk free). |
| `LITE` mode (quantized GPU / CPU GGUF via `llama-cpp-python` or small HF GPU model) | Implemented Only | **HARDWARE-BLOCKED** | Implemented `_load_lite_llm()` + `llm_stream()` GGUF branch (`Qwen2.5-1.5B-Instruct-GGUF`); unexecuted on host (`3.49 GB` RAM < `6.0 GB` min, `llama_cpp` not installed). |
| `/api/health` & Admin System Check mode/fallback visibility | Live Container & UI Test | **PASS** | Added `requested_mode`, `effective_mode`, `fallback_reason` to [server.py](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/app/server.py) `/api/health` and [views_misc.py](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/app/views_misc.py) System Check & GPU tabs. |
| Container shutdown `Exit 137` fix (`SIGTERM` handling) | Live Container Test | **PASS** | `docker compose stop` completed in **`9.08 s`** with **`exit_code=0`** (`status=exited`, `oom=false`). Restart to `(healthy)` took **`11.31 s`**. |
| Copilot 32-case regression suite after D5 changes | Live Container Test | **PASS (32/32)** | Executed against live container ([docker_d5_regression_results.json](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/docker_d5_regression_results.json)), `exit_code=0`. |
| Official 20-question & 10-question OFF benchmarks | Completed in D4 (Confirmed) | **CONFIRMED** | Completed in Part D4: 20Q (`17/19` / `90.0%` + `13/13` security) in [docker_off_report.md](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/docker_off_report.md); 10Q (`8/9` + `HQ-10` blocked) in [docker_hardware_perf_10q.csv](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/docker_hardware_perf_10q.csv). |

---

## 2. Implemented Changes & Architecture

### 2.1 Explicit `AI_MODE` Router & Hardware Probing ([gpu.py](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/app/gpu.py))
- **Cgroup-aware RAM & GPU Probing (`_read_ram_gb()`, `_probe()`):** Reads `psutil.virtual_memory()` and container cgroup memory limits (`/sys/fs/cgroup/memory.max` / `memory.limit_in_bytes`), `torch.cuda`, GPU name, VRAM, and optional `llama_cpp` availability.
- **Thresholds & Resolution (`_resolve_mode()`):**
  - `FULL` minimum: CUDA available, `VRAM >= 6.0 GB` (`AI_FULL_MIN_VRAM_GB`), `RAM >= 8.0 GB` (`AI_FULL_MIN_RAM_GB`).
  - `LITE` minimum: (`CUDA` with `VRAM >= 2.0 GB` and `RAM >= 4.0 GB`) OR (`CPU` with `RAM >= 6.0 GB` total and `>= 3.5 GB` available).
  - Below `LITE` minimum: `AUTO`, `FULL`, and `LITE` gracefully resolve/downgrade to `OFF` with a clear `fallback_reason` (never starting HF/GGUF downloads).
- **`FULL` Configuration:** Loads `Qwen/Qwen2.5-{7B|3B|1.5B}-Instruct`, `facebook/nllb-200-distilled-600M`, `paraphrase-multilingual-MiniLM-L12-v2`, and `ms-marco-MiniLM-L-6-v2` on supported CUDA hardware; if runtime initialization fails, downgrades via `_load_lite_llm()` → `_apply_off()`.
- **`LITE` Configuration (`_load_lite_llm()`, `llm_stream()`):** Supports GGUF quantized execution (`LITE_GGUF_REPO`, `LITE_GGUF_FILE`, CPU threads or CUDA offload via `llama_cpp`) or compact CUDA FP16/BF16 `Qwen2.5-1.5B/0.5B-Instruct` (`quant="q4_k_m/gguf"` or `*-lite`), skipping NLLB translation to conserve memory and falling back to `OFF` if initialization fails.
- **Strict `OFF` Guard (`_is_off()`):** Both `_is_off()` inside `start()` and early guards in `_load_nllb()`, `_load_embed()`, `_load_rerank()`, `_load_llm()`, and `_load_lite_llm()` halt before importing heavy model libraries or contacting Hugging Face whenever `effective_mode == "off"`.

### 2.2 Signal Handling & Exit Code `137` Root Cause Fix
- **Root Cause Observed in D4:** During `docker compose stop`, Uvicorn PID 1 did not bound graceful shutdown for long-lived `/api/stream` SSE loops, `@app.on_event("shutdown")` sent `_worker.terminate()` without `.wait()`, and `worker.py` slept inside `while True: time.sleep(3600)` / `digest_loop()` (`time.sleep(60)`) without catching `SIGTERM` to stop `LE.Runtime`. Exceeding Docker's `10s` grace period triggered `SIGKILL` (`Exit 137`, `29.34 s`).
- **Fixes Applied:**
  1. [worker.py](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/app/worker.py): Added `SIGTERM`/`SIGINT` handlers setting `stop_ev` and `rt.stop`, replaced blocking `time.sleep` loops with interruptible `stop_ev.wait(...)`, joined `rt.th`, and exited cleanly (`sys.exit(0)`).
  2. [server.py](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/app/server.py): Added `_STOPPING = threading.Event()` checked in `/api/stream`, set `_STOPPING.set()` in `shutdown()`, and waited up to `4s` on `_worker.terminate()` before `.kill()` fallback.
  3. [entrypoint.sh](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/entrypoint.sh) & [docker-compose.yml](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/docker-compose.yml): Added `--timeout-graceful-shutdown 5` to Uvicorn and `stop_grace_period: 20s` + documented hardware tuning vars in [.env.example](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/.env.example).

### 2.3 Visibility in Health Endpoint & Admin UI
- `/api/health` in [server.py](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/app/server.py) now returns top-level and `gpu.*` fields: `requested_mode`, `effective_mode`, and `fallback_reason`.
- Admin → **GPU & models** and Admin → **System check** in [views_misc.py](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/app/views_misc.py) surface requested mode, effective mode, hardware tier, RAM/GPU/VRAM capacity, and fallback reason.

---

## 3. Live Container & Regression Verification Results ([docker_d5_verification.json](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/docker_d5_verification.json))

1. **`AI_MODE=auto` Live `/api/health` Response:**
   - `requested_mode`: `"auto"`, `effective_mode`: `"off"`, `hardware_tier`: `"cpu-low"`, `ram_total_gb`: `3.49`, `ram_avail_gb`: `2.69`, `cuda`: `false`
   - `fallback_reason`: `"AUTO selected OFF: no CUDA GPU and 3.49 GB RAM (2.69 GB free) below LITE minimum (6.0 GB total / 3.5 GB free)."`
   - All 4 models (`llm`, `nllb`, `embed`, `rerank`): `state="off"`; `/hf_cache`: `0` files downloaded.
2. **Graceful Container Stop & Restart:**
   - `docker compose stop`: **`9.08 s`**, `status=exited`, **`exit_code=0`**, `oom=false` (eliminated Exit 137).
   - `docker compose start` to `(healthy)`: **`11.31 s`** (`524.7 MiB / 3.489 GiB`, `0.17%` CPU at idle).
3. **Regression Suite (`regression_suite.py`):** **32 / 32 PASS** (`exit_code=0`, saved in [docker_d5_regression_results.json](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/docker_d5_regression_results.json)).
4. **D5 Admin UI Screenshots Verified:**
   - [docker_d5_admin_gpu_auto_off.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_d5_admin_gpu_auto_off.png) (`AI MODE: OFF`, `requested=auto -> effective=off`, hardware policy banner & RAM/VRAM display)
   - [docker_d5_admin_system_check.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_d5_admin_system_check.png) (`30` checks, `0` critical, `8` warnings, `AI Hardware Mode`, `Hardware Resources`, and `AI Mode Fallback Reason` confirmed in `/api/page/admin?tab=check`)

---

## 4. D4 Benchmark Confirmation & Pending Hardware Items

- **Confirmed D4 Benchmarks Completed:** Both the 20-question Copilot benchmark (`17/19` PASS / `90.0%` overall / `13/13` security) and the 10-question `OFF` hardware benchmark (`8/9` PASS / `HQ-10` blocked) were executed against the live container during Part D4 and remain intact under `Milestone-4/tests/results/`.
- **Blocked / Deferred to GPU Host:** Live `FULL` (`Qwen2.5` + `NLLB-200` on CUDA) and `LITE` (GGUF/`llama-cpp-python` or quantized small GPU model) execution, runtime GPU OOM fallback testing, and multilingual `B-16`/`HQ-10` live translation cannot execute on this CPU-only, low-memory (`3.49 GB` Docker VM limit) host and must be validated on a CUDA GPU or `>=8 GB` RAM host.
- **Git Status:** All database volumes preserved; no changes were committed or pushed.
