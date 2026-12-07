# FranchiseOps AI — Milestone 4 (Dockerized Operations & AI Copilot)

Enterprise franchise operations monitor, multi-agent decision engine, digital twin simulator, and AI Copilot packaged for reproducible CPU & NVIDIA GPU Docker deployment.

---

## 1. Architecture Overview

- **Backend Web & API (`Milestone-4/app/server.py`):** FastAPI + Uvicorn serving REST APIs, Server-Sent Events (`/api/stream`, `/api/copilot`), JWT authentication (`auth.py`, `authx.py`), role-based access control (`rbac.py`, `live_rbac.py`), PII/salary masking (`privacy.py`), and static SPA assets (`/static/*`).
- **Background Simulator & Agent Worker (`Milestone-4/app/worker.py`, `live_engine.py`, `domain_franchise.py`):** Periodic simulation ticks (`LIVE_TICK_SEC=5`), 8 domain AI agents (`outlet`, `inventory`, `staff`, `marketing`, `audit`, `feedback`, `anomaly`, `digest`), escalation/approval workflows, and 90-day seeded historical sales baselines (`source='seed'`).
- **Hybrid AI Copilot (`copilot_pro.py`, `qa.py`, `analyst.py`, `rag.py`, `entities.py`):**
  1. Static Taught Knowledge (`233` validated entries: `60` Milestone-3 base + `173` Milestone-4 validated additions)
  2. Read-Only Deterministic SQL & Python Analytics (`qa.py`, `analyst.py`)
  3. Built-in/Indexed SQLite Hybrid RAG (`BM25` + optional Dense Embeddings & Cross-Encoder Reranker)
  4. Optional Local LLM (`Qwen2.5`) & Multilingual Translation (`NLLB-200`) managed via `gpu.py`
- **Hardware Mode Router (`Milestone-4/app/gpu.py`):**
  - **`FULL`:** Supported NVIDIA CUDA GPU (`>= 12.0 GB` VRAM, `>= 8.0 GB` RAM) → `Qwen/Qwen2.5-7B|3B|1.5B-Instruct`, `facebook/nllb-200-distilled-600M`, MiniLM embeddings & Cross-Encoder reranker.
  - **`LITE`:** Supported quantized GPU (`>= 4.0 GB` VRAM via 4-bit `bitsandbytes` or GGUF) or CPU (`>= 16.0 GB` RAM, `>= 8.0 GB` free via `llama-cpp-python` GGUF), skipping heavy NLLB weights.
  - **`OFF`:** Unsupported hardware or explicit `AI_MODE=off` → zero model downloads, running deterministically via SQL, Taught Q&As, 8 agents, Digital Twin, and BM25 RAG.
  - **`AUTO`:** Probes container/host RAM, GPU & VRAM and applies graceful fallback (`FULL → LITE → OFF`).

---

## 2. Docker Quick-Start Commands

> Execute inside `Milestone-4/`:

### CPU Deployment (Default `AI_MODE=auto`, resolves to `OFF` on <16 GB CPU hosts)
```bash
docker compose build
IMPORT_VALIDATED_TAUGHT=1 docker compose up -d
```

### Explicit CPU / Offline Rule+SQL+BM25 Mode (`AI_MODE=off`, Zero Model Downloads)
```bash
AI_MODE=off IMPORT_VALIDATED_TAUGHT=1 docker compose up -d
```

### NVIDIA GPU Deployment (`FULL` Mode, Requires NVIDIA Container Toolkit & >=12 GB VRAM)
```bash
docker compose -f docker-compose.yml -f docker-compose.gpu.yml build
AI_MODE=full IMPORT_VALIDATED_TAUGHT=1 docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d
```

### Health & Lifecycle Commands
```bash
# Check container health and effective hardware mode
curl http://localhost:8000/api/health

# Graceful stop (SIGTERM -> exit code 0) and inspect volumes
docker compose ps
docker compose stop
docker volume ls
```

---

## 3. Benchmark & Verification Summary

| Suite / Check | Environment | Result | Notes |
| --- | --- | --- | --- |
| **20-Question Copilot Benchmark** | Docker (`AUTO → OFF`, `233` taught Qs) | **18/19 executed PASS (`94.7%` in-scope, `95.0%` overall)** | `0` failed in-scope (`B-15` fixed via 90-day `seed` protection); `1` **BLOCKED** (`B-16` Hindi, NLLB `off`) |
| **13 Security & RBAC Tests** | Docker container (`http://127.0.0.1:8000`) | **13 / 13 PASS (`100%`)** | Outlet scoping (`OUT-003` vs `OUT-007`), Admin `403`, salary masking |
| **32 Targeted Regression Tests** | Docker container | **32 / 32 PASS (`100%`)** | Ambiguity guard, cache isolation, OOD refusal, RAG citations, typos |
| **10-Question OFF Hardware Perf** | Docker container (`AI_MODE=auto → off`) | **9/9 executed PASS, 1 BLOCKED** | `HQ-01..HQ-09` PASS (`HQ-03` single-entity antecedent); `HQ-10` Hindi **BLOCKED** |
| **41 Application Functional Tests** | Docker container (`AI_MODE=off`, Part D4) | **40 / 41 PASS** (standalone) + `REG-06` **PASS** isolated | `REG-06` hit HTTP `429` burst throttle right after `old=401`; verified `new=200` isolated |
| **8 AI Agents & Simulators** | Docker container | **PASS** | All 8 agents + 6 interactive `/api/sim/run` pages + live worker ticks |
| **Hardware Resolution Matrix** | Unit verification (`gpu._resolve_mode`) | **20 / 20 PASS** | Verified `FULL >=12GB`, `LITE >=4GB GPU / >=16GB RAM`, `OFF <LITE` |
| **`FULL` & `LITE` Live Model Exec.** | Local CPU/3.49 GB Docker host | **BLOCKED** | Unsupported hardware (no CUDA GPU, `<16 GB` RAM, constrained host disk) |

---

## 4. Taught Knowledge Dataset (`taught_questions.csv`)

- **Exported Combined Dataset:** `Milestone-4/taught_questions.csv` (`233` unique validated questions).
- **Breakdown:** `60` preserved Milestone-3 questions (`app/taught_questions.csv`) + `173` validated Milestone-4 questions ([validated_taught_questions.csv](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/validated_taught_questions.csv)); `69` raw DB2 rows excluded (section headers, test prompts, duplicates, conflicts, and `24` unique live-DB comparisons).
- **Documented Category Gaps (`6/10` static targets met):** Customer service (`12/20`, `-8`), Inventory & supply chain (`17/25`, `-8`), Marketing & ROI (`18/20`, `-2`), and Live why/what-if comparisons (`0` static rows; routed dynamically to SQL & Digital Twin).

---

## 5. Verification Screenshots (`tests/results/screenshots/`)

- [docker_01_api_health.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_01_api_health.png) — Live `/api/health` JSON response (`torch 2.10.0+cpu`, explicit mode state).
- [docker_02_login_screen.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_02_login_screen.png) — FranchiseOps AI login interface served from Docker container.
- [docker_03_command_dashboard_vendor.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_03_command_dashboard_vendor.png) — Command Center with native Leaflet `1.9.4` outlet map (restored offline vendor assets).
- [docker_03b_outlets_echarts.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_03b_outlets_echarts.png) — Outlets dashboard rendering native ECharts `5.5.1` KMeans tier & Revenue-vs-CSAT charts.
- [docker_04_admin_gpu_off.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_04_admin_gpu_off.png) — Admin → `GPU & models` under explicit `AI_MODE=off`.
- [docker_05_admin_teach_233.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_05_admin_teach_233.png) — Admin → `Teach Copilot` displaying `233 / 200` imported questions.
- [docker_06_copilot_sql_rag.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_06_copilot_sql_rag.png) — AI Copilot answering SQL analytics (`✓ SQL`, `✓ Agents 1`) and FSSAI RAG policy (`✓ RAG 2`, `[1]` source citation).
- [docker_d4_agents_overview.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_d4_agents_overview.png) — Command Center → `Agents` timeline, Health trend, and agent latency bar chart.
- [docker_d4_workforce_charts.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_d4_workforce_charts.png) — Workforce dashboard rendering 4 ECharts canvases natively without shims.
- [docker_d4_agent_simulator.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_d4_agent_simulator.png) — Outlet P&L per-agent simulator output (`Simulated in 2.1s`).
- [docker_d5_admin_gpu_auto_off.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_d5_admin_gpu_auto_off.png) — Admin → `GPU & models` displaying `AUTO → OFF` policy banner (`requested=auto -> effective=off`).
- [docker_d5_admin_system_check.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_d5_admin_system_check.png) — Admin → `System check` (`30` checks, `0` critical, hardware & mode diagnostics).
