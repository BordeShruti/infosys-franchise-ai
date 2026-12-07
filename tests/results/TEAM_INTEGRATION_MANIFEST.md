# Team Integration Manifest — Member 4 & Docker Handover (Parts 4.11 & D1–D6)

## 1. Modified & Added Application / Docker Files (`Milestone-4/`)

- `Milestone-4/app/server.py` — RBAC `ctx()`/`scoped_role`, fail-closed detail/ticket/report/export guards, `_RC` user+role+scope+mask cache keying & `gen_cached()` session sync, policy-only RAG branch + exact `[n]` citations, restored `@app.post("/api/copilot/teach/import")`, `_STOPPING` graceful shutdown & `/api/health` mode fields.
- `Milestone-4/app/copilot_pro.py` — `TYPO_MAP`, `is_out_of_domain()`, `is_policy_rule_q()` vs `_LIVE_DATA_CUE`, `_SAL_RE` before SQL/cache, follow-up ambiguity/place-swap/Top-N fixes, `taught_match()` ordering + `_LIVE_TAUGHT_GUARD` + phrase boost, `kb_answer()` & `weak_match()` precision.
- `Milestone-4/app/qa.py` — Table synonym deduplication, `outlets.revenue` vs `sales.amount`, pre-aggregation `mask`, `Fail`/`Action Required` audit separation, `profit`/`margin_pct`, `below safety stock`.
- `Milestone-4/app/analyst.py` — Scoped `staff_by_place` JOIN SQL, `outlets_in_place`/`by_state` scoping, compound `B-19` explanation, `refill()`/`risk_rank()` routing guards.
- `Milestone-4/app/rag.py` — 2x title weight, `exclude_taught`, `0.65` Taught de-prioritization, `0.18` BM25 floor, near-duplicate suppression, scoped `live_hits()`.
- `Milestone-4/app/domain_franchise.py` — Scoped `OUT-003` for demo `Store Manager`/`Staff` under `DEMO_MODE`; 90-day `'seed'` historical sales backfill when `<14` seed days exist (`B-15` fix).
- `Milestone-4/app/live_engine.py` — Protect `source='seed'` baseline sales rows during `maintenance()` pruning (`B-15` fix).
- `Milestone-4/app/gpu.py` — Explicit `AI_MODE` (`auto`/`full`/`lite`/`off`) with RAM/GPU/VRAM probing, aligned thresholds (`FULL >=12 GB VRAM`, `LITE >=4 GB GPU or >=16 GB CPU RAM`, `OFF <LITE`), GGUF/`bitsandbytes` quantized LITE support, and `FULL -> LITE -> OFF` fallback.
- `Milestone-4/app/worker.py` — Graceful `SIGTERM`/`SIGINT` signal handling (`Exit 0`).
- `Milestone-4/app/config.py` — `MPLCONFIGDIR` support in containerized `/data` mode.
- `Milestone-4/app/entities.py`, `reports.py`, `intent_router.py` — Scope & salary masking enforcement.
- `Milestone-4/app/views_misc.py` — Admin Teach Copilot `GOAL = 200` and System Check / GPU UI `requested_mode`/`effective_mode`/`fallback_reason` visibility.
- `Milestone-4/app/static/vendor/*` — All 7 offline ECharts/Leaflet/TopoJSON/Inter font assets restored.
- **Docker & Config Files:** `Dockerfile`, `docker-compose.yml`, `docker-compose.gpu.yml`, `entrypoint.sh`, `requirements.txt`, `.env.example`, `.dockerignore`, `README.md`, `ROOT_README_INTEGRATION.md`, `taught_questions.csv` (`233` rows), and D1–D6 reports (`DOCKER_ANALYSIS_REPORT.md`, `DOCKER_IMPLEMENTATION_REPORT.md`, `DOCKER_BUILD_REPORT.md`, `DOCKER_FUNCTIONAL_TEST_REPORT.md`, `DOCKER_HARDWARE_MODE_REPORT.md`).

---

## 2. Reusable Test Harnesses & Saved Evidence (`Milestone-4/tests/`)

- **Test Scripts:**
  - [benchmark_copilot.py](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/benchmark_copilot.py) + [benchmark_questions.csv](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/benchmark_questions.csv)
  - [regression_suite.py](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/regression_suite.py) (32 targeted tests across 9 areas)
  - [verify_taught_questions.py](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/verify_taught_questions.py) (48 Teach import, duplicate guard, category, rephrase & isolation checks)
  - [functional_suite.py](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/functional_suite.py) (41 auth, registration, RBAC, dashboards, agents, Twin/simulators & approvals checks)
- **Validated Dataset & Reports (`Milestone-4/tests/results/`):**
  - Baseline (preserved): `baseline_results.csv`, `baseline_summary.json`, `baseline_report.md`
  - Post-optimization (preserved): `post_fix_results.csv`, `post_fix_summary.json`, `post_fix_report.md`, `regression_results.json`
  - Part 4.8 dataset & final benchmark: `validated_taught_questions.csv`, `dataset_validation_report.md`, `teach_verification_results.csv`, `teach_verification_summary.json`, `final_results.csv`, `final_summary.json`, `final_report.md`, `final_regression_results.json`, `before_after_comparison.csv`
  - Part 4.9 hardware modes: `off_mode_results.csv`, `off_mode_summary.json`, `off_mode_report.md`, `off_mode_regression_results.json`, `auto_mode_results.csv`, `auto_mode_summary.json`, `auto_mode_report.md`, `lite_mode_results.csv` *(BLOCKED)*, `full_mode_results.csv` *(BLOCKED)*, `hardware_perf_10q.csv`, `hardware_mode_comparison.csv`, `hardware_mode_report.md`
  - Part 4.10 functional tests & docs: `functional_test_results.csv`, `functional_test_summary.json`, `functional_test_report.md`, `change_log.md`, `MEMBER4_FINAL_REPORT.md`, `TEAM_INTEGRATION_MANIFEST.md`, `screenshots/` (13 screenshots `01`, `03`–`14`)

---

## 3. Repository Hygiene Checklist Before Team Commit

Before staging or committing (`git add` / `git commit` — **not run automatically**):

- **Do NOT commit:**
  - Any `.db`, `.db-wal`, `.db-shm` SQLite files (Note: [Milestone-4/franchise_database (2).db](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/franchise_database%20(2).db) was placed as the source dataset; after exporting `validated_taught_questions.csv`, remove or gitignore `.db` files before pushing to remote!).
  - `Milestone-4/app/runtime_data/` (contains generated `.jwt_secret` and `matplotlib/` cache — add to `.gitignore`).
  - `__pycache__/` directories or HuggingFace / GGUF model weight files.
  - Real `.env` secrets or passwords.

---

## 4. Verification Commands on Target GPU / CPU Hosts

```bash
# 1. CPU auto mode (selects LITE on >=16 GB RAM CPU hosts or OFF below 16 GB RAM)
cd Milestone-4 && IMPORT_VALIDATED_TAUGHT=1 docker compose up -d --build

# 2. Full NVIDIA GPU mode (requires NVIDIA Container Toolkit and >=12 GB VRAM)
AI_MODE=full IMPORT_VALIDATED_TAUGHT=1 docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build

# 3. Re-run 20-question benchmark (including B-16 Hindi translation) & 32 regression + 41 functional checks
docker exec franchiseops-ai python /path/to/benchmark_copilot.py --base-url http://127.0.0.1:8000 --db-path /data/franchise_database.db --prefix full_mode
```
