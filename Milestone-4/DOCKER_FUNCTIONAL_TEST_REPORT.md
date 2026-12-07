# Milestone 4 – Part D4 Docker Functional Testing and Deployment Verification Report

**Project:** FranchiseOps AI (Infosys Springboard Internship 7.0 – Milestone 4)  
**Phase:** Part D4 – Full Functional, Security, Regression, Hardware & Deployment Verification on Running Container  
**Target Container:** `franchiseops-ai` (`milestone-4-franchiseops:latest`, `AI_MODE=off`, `http://localhost:8000`)  
**Result Artifacts Directory:** `Milestone-4/tests/results/`

---

## 1. Test Execution Summary (PASS / FAIL / BLOCKED)

| Suite / Verification Area | Executed | Passed | Failed | Blocked | Status / Root Cause Notes |
| --- | ---: | ---: | ---: | ---: | --- |
| **20-Question Copilot Benchmark** ([docker_off_report.md](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/docker_off_report.md)) | 19 / 20 | 17 | 1 | 1 | **89.5% in-scope / 90.0% overall** (`224.1 ms` avg, `P50 114.3 ms`, `P95 773.1 ms`). **`B-15` FAIL:** fresh single-day DB has 1 day of `sales` (`analyst.sales_trend()` requires `>= 2` days). **`B-16` BLOCKED:** `NLLB-200` is `off` under `AI_MODE=off`. |
| **13 Security & RBAC Tests** ([docker_off_summary.json](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/docker_off_summary.json)) | 13 / 13 | 13 | 0 | 0 | **PASS (100%)** — Admin 200, Manager/Staff 403 admin & cross-outlet `OUT-007`, salary masking enforced. |
| **32 Regression Tests** ([docker_regression_results.json](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/docker_regression_results.json)) | 32 / 32 | 32 | 0 | 0 | **PASS (100%)** — RBAC, unassigned fail-closed, salary masking, cache isolation, OOD/RAG/follow-up/typo checks. |
| **41 Application Functional Tests** ([docker_functional_test_report.md](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/docker_functional_test_report.md)) | 41 / 41 | 40 | 1 | 0 | **40/41 PASS** standalone. **`REG-06` FAIL** in burst run only because rapid sequential logins from one IP hit HTTP `429` rate limit after `reset=True` & `old=401`. Verified **`PASS`** in isolated check (`new=200`). |
| **10-Question Hardware Benchmark (`OFF`)** ([docker_hardware_perf_10q.csv](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/docker_hardware_perf_10q.csv)) | 9 / 10 | 8 | 1 | 1 | **`HQ-01,02,04..09` PASS**. **`HQ-03` FAIL:** `"Show its inventory."` safely prompted disambiguation (`chat`) after multi-outlet `HQ-02` output instead of guessing. **`HQ-10` BLOCKED:** `NLLB-200` `off`. **`FULL` / `LITE` NOT RUN** (unsupported CPU/low-RAM host). |
| **All 8 AI Agents Execution** ([docker_d4_extras.json](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/docker_d4_extras.json)) | 8 / 8 | 8 | 0 | 0 | **PASS** — `outlet`, `inventory`, `staff`, `marketing`, `audit`, `feedback`, `anomaly`, `digest` all returned HTTP `200`, `ok: true`, incrementing `agent_runs` (`1513 -> 1521`). |
| **Simulators (Start/Stop/Updates & Interactive)** | 7 / 7 | 7 | 0 | 0 | **PASS** — Background `worker.py` updated `sales` (`20760 -> 20880`, sum `3,279,629,095.43 -> 3,280,677,895.0` in `12s`), stopped cleanly on `docker compose stop`, resumed on `start`. All 6 agent `/api/sim/run` pages (`10–12` blocks each) + Twin passed. |
| **All 6 User Roles & HTTP 403 Restrictions** | 6 / 6 | 6 | 0 | 0 | **PASS** — `Admin`, `Franchise Owner`, `Store Manager`, `Staff`, `Auditor`, `Customer` verified (including `Auditor` read-only access and HTTP `403` on `/api/run_agent` & `/api/page/feeds`). |
| **Vendor Chart Rendering (No Shims)** | 4 / 4 | 4 | 0 | 0 | **PASS** — Restored `echarts 5.5.1` (`3` canvases on Outlets, `4` on Workforce) and `leaflet 1.9.4` maps rendered natively without shims. |
| **Persistence, Volumes & Container Config** | 6 / 6 | 6 | 0 | 0 | **PASS** — `233` taught Qs & DB survived `stop`/`start`; `app_data` & empty `hf_cache` volumes attached; `user=appuser`, `restart=unless-stopped`, `/api/health` `(healthy)`. |

---

## 2. Copilot, Security, Regression & Hardware Benchmark Details

### 2.1 20-Question Copilot Benchmark (`AI_MODE=off`)
- **Result Files:** [docker_off_results.csv](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/docker_off_results.csv), [docker_off_summary.json](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/docker_off_summary.json), [docker_off_report.md](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/docker_off_report.md)
- **Metrics:** `17/19` executed passed (`89.5%` in-scope answer rate, `90.0%` overall pass rate, `90.0%` intent routing accuracy, `0` incorrect answers, `1` unanswered in-scope, `1` appropriate unknown refusal, `1` blocked multilingual). Mean latency `224.1 ms` (`P50 = 114.3 ms`, `P95 = 773.1 ms`).
- **Exact `B-15` Explanation:** `"Show the sales trend over the last 14 days"` returned `route=unanswered` because the fresh container DB contained `1` distinct calendar date in `sales` (`2026-12-02`), and `analyst.sales_trend()` (`app/analyst.py:71`) explicitly returns `None` when fewer than `2` distinct days exist rather than fabricating a multi-day trend.
- **Exact `B-16` Explanation:** Hindi query routed cleanly to `exact` locally, marked **BLOCKED** because `NLLB-200` is intentionally disabled (`state='off'`) in `AI_MODE=off`.

### 2.2 13 Security Tests & 32 Regression Tests
- **Security Checks:** **13 / 13 PASS** (`Admin` allowed admin view; `Store Manager` and `Staff` blocked HTTP `403` on `/api/page/admin` and cross-outlet `/api/detail/OUT-007`, blocked on cross-outlet Copilot lookups & Mumbai staff leaks, and masked/denied on all salary queries).
- **Regression Suite:** **32 / 32 PASS** (`failed: 0`, saved in [docker_regression_results.json](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/docker_regression_results.json)).

### 2.3 Official 10-Question Hardware Performance Benchmark (`OFF` Mode)
Saved in [docker_hardware_perf_10q.csv](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/docker_hardware_perf_10q.csv):

| ID | Category | Expected Route | Actual Route | Latency (ms) | Status | Notes |
| --- | --- | --- | --- | ---: | --- | --- |
| HQ-01 | SQL-based | `exact` | `exact` | 922.7 | **PASS** | Top 5 outlets by revenue |
| HQ-02 | Live database | `exact` | `exact` | 303.2 | **PASS** | Immediate stock refill SKUs (`1,480` records) |
| HQ-03 | Follow-up | `exact` | `chat` | 85.9 | **FAIL** | Safety disambiguation triggered (`Multiple entities were referenced... OUT-046, OUT-039, OUT-008`) |
| HQ-04 | Typographical error | `exact` | `exact` | 146.5 | **PASS** | Outlets with highest attrition risk |
| HQ-05 | Chart generation | `exact` | `exact` | 120.2 | **PASS** | Outlets by tier, revenue & CSAT |
| HQ-06 | RAG-based | `knowledge` | `knowledge` | 127.0 | **PASS** | FSSAI cold storage / deep freezer temperatures |
| HQ-07 | Taught (New) | `taught` | `taught` | 111.0 | **PASS** | `5 kilometers` territorial exclusivity |
| HQ-08 | Small talk | `chat` | `chat` | 83.9 | **PASS** | Honest assistant greeting |
| HQ-09 | Unknown question | `unanswered` | `unanswered` | 79.6 | **PASS** | Honest refusal on stock price / IPL score |
| HQ-10 | Multilingual | `exact` | `blocked` | — | **BLOCKED** | NLLB-200 disabled (`AI_MODE=off`) |

- **`FULL` / `LITE` Hardware Modes:** Deliberately **NOT EXECUTED (BLOCKED on this host)** (`cuda=false`, host `C:` free `~5.28 GB`, physical RAM `0.45 GB` free / `7.33 GiB` total) per test constraints.

---

## 3. Application Functional Tests, Agents, Simulators, Roles & Persistence

### 3.1 41-Case Functional Suite & Isolated Reset Check
- **Artifacts:** [docker_functional_test_results.csv](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/docker_functional_test_results.csv), [docker_functional_test_summary.json](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/docker_functional_test_summary.json), [docker_functional_test_report.md](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/docker_functional_test_report.md)
- **Standalone Suite Result:** **40 / 41 PASS** (`AUTH-01..07`, `REG-01..05`, `RBAC-01..09`, `DASH-01..03`, `AGT-01..04`, `TWIN-01..05`, `APPR-01..07` all passed). **`REG-06`** returned `reset=True`, `old=401`, `new=429` due to per-IP `/api/login` rate limiting after ~10 rapid consecutive logins within the same minute.
- **Isolated `REG-06` Confirmation (`docker_d4_extras.json`):** Re-tested after rate-limit reset -> `reset_ok: true`, `old_password_status: 401`, `new_password_status: 200` (**PASS**).

### 3.2 All 8 AI Agents & Simulators (`docker_d4_extras.json`)
- **8/8 Agents Executed via `POST /api/run_agent`:** `outlet`, `inventory`, `staff`, `marketing`, `audit`, `feedback`, `anomaly`, `digest` all returned HTTP `200`, `ok: true`; SQLite `agent_runs` rose `1513 -> 1521`.
- **Interactive Simulators (`POST /api/sim/run`):** All 6 agent simulator pages (`outlets`, `inventory`, `workforce`, `marketing`, `audit`, `sentiment`) succeeded HTTP `200` returning `10–12` UI blocks each without modifying live DB tables (`TWIN-01` confirmed identical `staff=(1250, 49280.77)` and `outlets=120`).
- **Background Live Simulator (`worker.py` / `Runtime`):** While running, `sales` rows increased `20,760 -> 20,880` (`+120` rows) and total sales increased `3,279,629,095.43 -> 3,280,677,895.0` over `12s`; `docker compose stop` stopped container & worker cleanly (`Exited (137)` in `29.34s`); `docker compose start` automatically resumed ticks and cycles (`worker_alive: true`).

### 3.3 Supported User Roles & Access Matrix (All Verified)
- **`Admin`:** Full access across all 15 `/api/page/*` pages, unmasked `/api/export/staff.csv` (includes `salary`), manual `/api/run_agent` & `/api/run_cycle`, and approval controls.
- **`Franchise Owner`:** Allowed `/api/detail/OUT-007` (`200`), `/api/page/feeds` (`200`), `/api/twin/propose` (`200`), ticket comment/approve; denied `/api/page/admin` (`403`).
- **`Store Manager` (`OUT-003`):** Allowed `/api/detail/OUT-003` (`200`) and OUT-003 resolve (`200`); denied `/api/detail/OUT-007` (`403`), cross-outlet approval/resolve (`403`), `/api/page/admin` & `/api/page/feeds` (`403`), `/api/twin/propose` (`403`); masked `staff.csv` (`salary`/`age`/`name` stripped).
- **`Staff` (`OUT-003`):** Allowed `/api/detail/OUT-003` (`200`); denied `/api/detail/OUT-007` (`403`), `/api/page/reports` (`403`), `/api/page/admin` (`403`), `/api/run_agent` (`403`).
- **`Auditor`:** Allowed `/api/page/audit` (`200`) and read-only Admin access (`/api/page/admin` -> `200`); denied `/api/run_agent` (`403`) and `/api/page/feeds` (`403`).
- **`Customer` (self-registered):** Forced role `Customer` even when requesting `Admin`; allowed `/api/page/copilot`, `sentiment`, `profile` (`200`); denied `command`, `approvals`, `workforce`, `admin`, `feeds` (`403`).

---

## 4. Docker CLI, Container Configuration, Persistence & Resource Metrics

### 4.1 Verbatim Docker Command Evidence (`docker_d4_extras.json`)

- **`docker compose ps`:**
  `franchiseops-ai   milestone-4-franchiseops   "/entrypoint.sh"   franchiseops   Up 3 minutes (healthy)   0.0.0.0:8000->8000/tcp, [::]:8000->8000/tcp`
- **`docker images`:**
  - `milestone-4-franchiseops:latest` (`5955a4185c31`): **Disk usage `2.32 GB`**, **Content size `499 MB`**
  - Pre-existing images preserved untouched: `myapp:latest` (`241 MB`), `ubuntu:latest` (`161 MB`)
- **`docker stats --no-stream franchiseops-ai`:**
  `CPU %: 9.77%` (during active test cycle; `0.29%` at idle), **`MEM USAGE: 593.2 MiB / 3.489 GiB` (`16.60%`)**, `NET I/O: 150kB / 245kB`, `BLOCK I/O: 103MB / 44.4MB`, `PIDS: 67`
- **`docker volume ls`:**
  - `local   milestone-4_app_data` -> mounted at `/data`
  - `local   milestone-4_hf_cache` -> mounted at `/hf_cache` (`find /hf_cache -type f` = empty, zero large model weights downloaded)
- **`docker inspect` Security & Lifecycle Verification:**
  - `user=appuser` (`uid=1000`, non-root)
  - `restart=unless-stopped`
  - `status=running`, `health=healthy`
  - `healthcheck=["CMD","python","-c","import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=5)"]`

### 4.2 Controlled Stop/Start Timing & Data Persistence
- **Graceful Stop Time (`docker compose stop`):** `29.34 s`
- **Container Start Command (`docker compose start`):** `8.91 s`
- **Time Until Docker `healthy` Status:** `99.15 s`
- **Data Persistence Across Stop/Start:**
  - `copilot_taught`: `233` pre-stop == `233` post-start
  - `outlets`: `120` pre-stop == `120` post-start
  - `users`: `5` pre-stop == `5` post-start
  - `agent_actions`: `3395` pre-stop == `3395` post-start
  - `kb_chunks`: `241` pre-stop == `241` post-start
  - `/data/.jwt_secret` SHA-256: `e4bed524db6a0914ad4dbed7f9cd35d637fac45b7c40f48f5c8fde6a90c7dfdb` (unchanged)

---

## 5. Genuine Rendered UI Verification Screenshots (`tests/results/screenshots/`)

| Screen | Screenshot File | Observed Verification |
| --- | --- | --- |
| Admin → System Check | [docker_d4_admin_system_check.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_d4_admin_system_check.png) | `CHECKS: 27`, `CRITICAL: 0`, `WARNINGS: 7`, live tables (`120` outlets, `1250` staff, `1507` inventory, `17640` sales), all agents `OK`. |
| Agents Overview & Latency Chart | [docker_d4_agents_overview.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_d4_agents_overview.png) | Live agent timeline across all 8 agents, real ECharts Health trend & Latency bar chart, live Open-Meteo/Nager.Date/Simulated feed statuses. |
| Workforce Rendered ECharts | [docker_d4_workforce_charts.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_d4_workforce_charts.png) | 4 ECharts canvases (`echarts 5.5.1`, no shims): Attrition histogram, Outlet attrition ranking bars, Live attendance donut. |
| Outlets & Command Charts / Map | [docker_03b_outlets_echarts.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_03b_outlets_echarts.png) / [docker_03_command_dashboard_vendor.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_03_command_dashboard_vendor.png) | ECharts KMeans tier bar + scatter plot (`3` canvases) and Leaflet `1.9.4` interactive outlet map. |
| Per-Agent Simulator | [docker_d4_agent_simulator.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_d4_agent_simulator.png) | Live simulation completed in `2.1s` (`TOTAL PROFIT: ₹13.38 Cr`, `OPERATING MARGIN: 24.9%`, `0` loss-making outlets). |
| Digital Twin Scenario Lab | [docker_d4_simulator_twin.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/docker_d4_simulator_twin.png) | Digital Twin Scenario lab sliders & shock configuration interface (`AI_MODE=off`, `NO GPU · LLM off · NLLB off`). |

---

## 6. Deployment Readiness Conclusion

- **CPU Container Deployment (`AI_MODE=off`) Status:** **Verified Healthy & Production-Ready for Offline/CPU Rules, SQL, Taught Q&A, BM25 RAG, Agents, Simulators & RBAC.**
- **Explicit Remaining Blockers:** `HQ-10` / `B-16` multilingual NLLB translation and `LITE` / `FULL` GPU modes remain **BLOCKED** on this host due to `AI_MODE=off`, zero NVIDIA GPU/CUDA, and low host RAM/disk (`0.45 GB` free RAM, `5.28 GB` free disk).
- **Git Status:** No commits or pushes were made to GitHub.
