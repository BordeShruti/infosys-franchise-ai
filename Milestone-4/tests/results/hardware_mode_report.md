# Hardware Mode Integration & Performance Report — Part 4.9

## 1. Team Integration & Local Environment Readiness (Step 1)

### Missing Team Integration Files
Repository-wide inspection found **0** Docker or hardware-mode configuration files checked into the workspace:

| Artifact | Status | Details |
|---|---|---|
| `Dockerfile` | **Missing** | Not present anywhere in workspace |
| `docker-compose.yml` | **Missing** | Not present anywhere in workspace |
| `docker-compose.gpu.yml` | **Missing** | Not present anywhere in workspace |
| `entrypoint.sh` | **Missing** | Not present anywhere in workspace |
| `.env.example` | **Missing** | Not present anywhere in workspace |
| `requirements.txt` | **Missing** | Not present anywhere in workspace |
| `AI_MODE` routing in `Milestone-4/app` | **Not implemented** | `gpu.py`, `config.py`, and `server.py` contain zero `AI_MODE` (`off`/`lite`/`full`/`auto`) branches; `gpu.start()` always spawns all 4 model-loader threads (`llm`, `nllb`, `embed`, `rerank`), and `gpu._load_llm()` raises immediately when `cuda == False` |

### Local Hardware, Docker & Model Cache Audit
- **CPU:** `AMD64 Family 23 Model 104 Stepping 1` (6 physical / 12 logical cores)
- **System RAM:** `7.33 GB` total (`~0.35–1.5 GB` available depending on host IDE load)
- **NVIDIA GPU / CUDA:** Unavailable (`nvidia-smi` binary absent, `torch 2.10.0+cpu`, `cuda=False`, `device_count=0`, `0.0 GB` VRAM)
- **Docker:** CLI installed (`Docker version 29.6.1`), but `docker info` exits `1` (Docker Desktop daemon not running / `Access is denied` on `~/.docker/config.json`)
- **Installed AI packages:** `transformers=True`, `sentence_transformers=True`, `accelerate=True`, `onnxruntime=True`; **missing:** `bitsandbytes=False`, `llama_cpp=False`, `ctransformers=False`, `openvino=False`
- **Cached HuggingFace weights (`~/.cache/huggingface/hub`):** Only `sentence-transformers/all-MiniLM-L6-v2` is cached locally. None of `Qwen/Qwen2.5-*`, `facebook/nllb-200-distilled-600M`, `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, `cross-encoder/ms-marco-MiniLM-L-6-v2`, or any `.gguf` quantized weights exist locally.

---

## 2. Mode-by-Mode Execution Summary (Steps 2–5)

### `AI_MODE=off` (Executed)
- **Requested / Effective Behavior:** Requested `AI_MODE=off`. Because `gpu.py` does not gate startup on `AI_MODE`, all 4 loader threads still executed and failed fast offline (`HF_HUB_OFFLINE=1`, `cuda=False`), settling in `50.26s` with **`llm=failed`, `nllb=failed`, `embed=failed`, `rerank=failed`**, `llm_calls=0`, `translations=0`. All operational queries ran deterministically via SQL, Analytics (`analyst.py`), `233` Taught Q&As, and BM25 RAG.
- **20-Question Benchmark ([off_mode_results.csv](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/off_mode_results.csv)):**
  - Executed: `19/20` | Blocked: `1` (`B-16` Hindi)
  - In-scope answer rate: **`94.7%`** (`18/19`) | Overall pass rate: **`95.0%`** (`19/20` incl. `B-18` unknown refusal) | Incorrect: `0`
  - Intent routing accuracy (excluding blocked `B-16`): **`95.0%`** (`19/20` total; **`100.0%`** of executed cases)
  - Latency (20Q benchmark): Avg **`47.2 ms`**, P50 **`46.5 ms`**, P95 **`103.1 ms`**
  - Security & RBAC: **`13/13` PASS** | Regression suite: **`32/32` PASS** (`off_mode_regression_results.json`)

### `AI_MODE=lite` (BLOCKED)
- **Reason Blocked:**
  1. `Milestone-4/app/gpu.py` implements only CUDA HuggingFace loading (`_load_llm` raises `No CUDA GPU`) with no `AI_MODE=lite` / GGUF / CPU quantized loader.
  2. Required packages (`llama_cpp`, `ctransformers`, `bitsandbytes`) are not installed and no `.gguf` / quantized weights are cached locally.
  3. Team Docker / environment configuration files (`Dockerfile`, `docker-compose.yml`, `.env.example`, `requirements.txt`) are missing.
- **Evidence:** All 20 benchmark cases recorded honestly as **`BLOCKED`** in [lite_mode_results.csv](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/lite_mode_results.csv) (`0` passed, `20` blocked, `route_match=False`).

### `AI_MODE=full` (BLOCKED)
- **Reason Blocked:**
  1. Host lacks NVIDIA CUDA hardware (`nvidia-smi` unavailable, `torch 2.10.0+cpu`, `cuda=False`, `0.0 GB` VRAM).
  2. Required HuggingFace weights (`Qwen2.5-*-Instruct`, `facebook/nllb-200-distilled-600M`, `paraphrase-multilingual-MiniLM-L12-v2`, `ms-marco-MiniLM-L-6-v2`) are not cached and cannot be fetched offline without download approval.
  3. `docker-compose.gpu.yml` is missing and Docker daemon is inactive.
- **Evidence:** All 20 benchmark cases recorded honestly as **`BLOCKED`** in [full_mode_results.csv](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/full_mode_results.csv) (`0` passed, `20` blocked, `route_match=False`). Because NLLB-200 could not load, `B-16` remains blocked and cannot count as routed or passed.

### `AI_MODE=auto` (Executed — Implicit CPU Fallback)
- **Requested / Effective Behavior:** Requested `AI_MODE=auto`. Note that `gpu.py` has **no explicit `AI_MODE=auto` hardware router** (no graceful `FULL -> LITE -> OFF` state machine); instead, it reaches deterministic CPU execution only implicitly when CUDA fails and offline weights raise `OSError`/`RuntimeError` (`state="failed"` across all 4 models).
- **20-Question Benchmark ([auto_mode_results.csv](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/auto_mode_results.csv)):**
  - Executed: `19/20` | Blocked: `1` (`B-16` Hindi)
  - In-scope answer rate: **`94.7%`** (`18/19`) | Overall pass rate: **`95.0%`** (`19/20`) | Incorrect: `0`
  - Intent routing accuracy (excluding blocked `B-16`): **`95.0%`** (`19/20` total; **`100.0%`** of executed cases)
  - Latency (20Q benchmark): Avg **`106.9 ms`**, P50 **`80.4 ms`**, P95 **`276.3 ms`** | Security & RBAC: **`13/13` PASS**

---

## 3. Side-by-Side Hardware Comparison (10 Fixed Performance Queries + 20 Benchmark Queries)

Data stored in [hardware_mode_comparison.csv](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/hardware_mode_comparison.csv) and [hardware_perf_10q.csv](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/hardware_perf_10q.csv):

| Requested Mode | Effective Mode | Status | Startup / Model Settle | Process RSS / VRAM | 10Q Perf Avg / P50 / P95 (executed 9/10) | 20Q Answer Rate | 20Q Overall Pass | 20Q Routing (excl. blocked) | Security |
|---|---|---|---|---|---|---:|---:|---:|---:|
| `off` | Deterministic CPU *(no `AI_MODE` gate in `gpu.py`)* | Executed (`19/20`; `B-16` blocked) | `41.78s` / `50.26s` *(threads failed)* | `701.2 MB` / `0.0 GB` | `151.0` / `47.0` / `619.8 ms` *(0 LLM tok/s)* | `94.7%` (`18/19`) | `95.0%` (`19/20`) | `95.0%` (`100.0%` exec) | `13/13` |
| `lite` | **BLOCKED** | **BLOCKED** (`0/20`) | — | — | — | `0.0%` *(BLOCKED)* | `0.0%` *(BLOCKED)* | `0.0%` *(BLOCKED)* | N/A |
| `full` | **BLOCKED** | **BLOCKED** (`0/20`) | — | — | — | `0.0%` *(BLOCKED)* | `0.0%` *(BLOCKED)* | `0.0%` *(BLOCKED)* | N/A |
| `auto` | Deterministic CPU *(implicit fallback on offline fail)* | Executed (`19/20`; `B-16` blocked) | `77.38s` / `103.37s` *(threads failed)* | `620.2 MB` / `0.0 GB` | `388.0` / `162.9` / `1471.3 ms` *(0 LLM tok/s)* | `94.7%` (`18/19`) | `95.0%` (`19/20`) | `95.0%` (`100.0%` exec) | `13/13` |

*(Note: `10Q` cold start on `HQ-01` dominates `P95` at `966.5 ms` in `off` and `2239.8 ms` in `auto` because the first SQL/Copilot query warms caches; subsequent queries execute in `21–100 ms`.)*

---

## 4. Genuine Verification Screenshots & Remaining Work

### Captured UI Screenshots (`AI_MODE=off`)
- [08_admin_system_check_off_mode.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/08_admin_system_check_off_mode.png) — `Admin -> System check` showing `27` checks (`0` Critical, `7` Warnings due to offline models/Drive), IST clock, and all 5 SQL tables + 5 operational agents `OK`.
- [09_admin_gpu_models_off_mode.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/09_admin_gpu_models_off_mode.png) — `Admin -> GPU & models` showing `DEVICE: CPU only`, `VRAM USED: 0 GB`, `LLM SPEED: - tok/s`, `TRANSLATIONS: 0`, and explicit model `failed` states (`No CUDA GPU` / offline HF error).
- **Frontend Shim Disclosure:** Because `Milestone-4/app/static/vendor/` (`echarts.min.js`, `leaflet.js`, `topojson-client.min.js`) is omitted from the offline repository copy, headless Chrome DevTools Protocol injected an in-page `window.echarts` stub solely so `static/app.js` could render the Admin UI without halting at `echarts.registerTheme(...)`. Docker screenshots were **not** captured because `Dockerfile` / `docker-compose.yml` are missing and the Docker daemon is not running.

### Remaining Team Integration Work Needed Before `LITE`/`FULL` Verification
1. Add missing Docker & environment deliverables (`Dockerfile`, `docker-compose.yml`, `docker-compose.gpu.yml`, `entrypoint.sh`, `.env.example`, `requirements.txt`).
2. Implement explicit `AI_MODE` (`off` / `lite` / `full` / `auto`) handling in `gpu.py` so `AI_MODE=off` skips background HuggingFace model loading cleanly (state `off`/`disabled` instead of `failed`) and `AI_MODE=lite` provides CPU quantized inference (`llama_cpp` / `ctransformers` GGUF or `bitsandbytes`).
3. Re-run `lite_mode` on a host with quantized GGUF/CPU support and `full_mode` (including `B-16` Hindi multilingual translation) on an NVIDIA CUDA GPU host with Qwen2.5 and NLLB-200 weights available.

