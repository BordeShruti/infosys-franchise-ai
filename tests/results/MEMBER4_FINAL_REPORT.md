# Member 4 Final Report — AI Copilot Fine-Tuning & Testing (Milestone 4)

- **Project:** FranchiseOps AI – Infosys Springboard Internship 7.0
- **Role:** Member 4 – AI Copilot Fine-tuning, Security/RBAC Hardening, Dataset Integration & Verification Testing
- **Source Copy Modified:** [Milestone-4/app](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/app) (with [Milestone-3](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-3) and baseline outputs preserved untouched)

---

## 1. End-to-End Accuracy & Functional Progression

| Phase | Taught Qs | In-Scope Answer Rate | Overall Pass Rate | Intent Routing | Avg Latency | Security & RBAC | Additional Suites |
|---|---:|---:|---:|---:|---:|---:|---|
| **Baseline (M3, Part 4.2)** | `60` | `68.4%` (`13/19`) | `65.0%` (`13/20`) | `85.0%` *(incl. `B-16` in runner)* | `147.1 ms` | `9 / 13` | — |
| **Post-Code Optimization (Parts 4.3–4.7)** | `60` | `94.7%` (`18/19`) | `95.0%` (`19/20`) | `100.0%` *(before blocked-route fix)* | `125.5 ms` | `13 / 13` | `32/32` regression |
| **Post-Dataset Integration (Part 4.8)** | `233` | `94.7%` (`18/19`) | `95.0%` (`19/20`) | `100.0%` *(before blocked-route fix)* | `79.5 ms` | `13 / 13` | `48/48` teach · `32/32` reg |
| **OFF Mode (`AI_MODE=off`, Part 4.9)** | `233` | **`94.7%`** (`18/19`) | **`95.0%`** (`19/20`) | **`95.0%`** (`19/20`; `100.0%` executed) | **`47.2 ms`** | **`13 / 13`** | `32/32` reg · `10Q` avg `151.0 ms` |
| **AUTO Mode (`AI_MODE=auto`, Part 4.9)** | `233` | **`94.7%`** (`18/19`) | **`95.0%`** (`19/20`) | **`95.0%`** (`19/20`; `100.0%` executed) | **`106.9 ms`** | **`13 / 13`** | `10Q` avg `388.0 ms` |
| **LITE Mode (`AI_MODE=lite`, Part 4.9)** | — | `0.0%` *(BLOCKED)* | `0.0%` *(BLOCKED)* | `0.0%` *(BLOCKED)* | — | N/A | `20/20` blocked (missing GGUF/`gpu.py` LITE code) |
| **FULL Mode (`AI_MODE=full`, Part 4.9)** | — | `0.0%` *(BLOCKED)* | `0.0%` *(BLOCKED)* | `0.0%` *(BLOCKED)* | — | N/A | `20/20` blocked (no NVIDIA CUDA / cached weights) |
| **Functional Suite (Part 4.10)** | `233` | — | **`100.0%`** (`41/41`) | — | — | Enforced | Local FastAPI: Auth(7), Reg(6), RBAC(9), Dash(3), Agents(4), Twin(5), Approvals(7) |
| **Docker Deployment (`AUTO → OFF`, Part D6)** | `233` | **`94.7%`** (`18/19`) | **`95.0%`** (`19/20`) | **`95.0%`** (`19/20`; `100.0%` executed) | `1180.3 ms` *(cold first SQL)* | **`13 / 13`** | `32/32` reg · `9/9` executed `10Q` (`HQ-10` blocked) · `40/41` D4 func (+`REG-06` isolated) |

---

## 2. Key Technical Improvements Delivered

Full line-level log preserved in [change_log.md](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/change_log.md):

1. **RBAC, Outlet Scoping & Salary Masking (`domain_franchise.py`, `server.py`, `copilot_pro.py`, `qa.py`, `analyst.py`, `entities.py`, `reports.py`, `intent_router.py`):**
   - Scoped both demo `manager@infosys.com` and `staff@infosys.com` to `OUT-003` under `DEMO_MODE`; failed closed (`HTTP 403` / Copilot `denied`) whenever restricted roles lack an assigned outlet.
   - Enforced salary/PII restrictions (`salary`, `age`, `name`) **before** SQL execution, `GROUP BY`/`AVG` aggregation, chart generation, CSV export (`/api/export/staff.csv`), entity lookup, and Copilot response caching (`_RC` keyed by email, role, scope, mask, language, normalized query).
2. **Copilot Intent Routing, SQL, Typo & Follow-up Fixes (`copilot_pro.py`, `qa.py`, `analyst.py`, `server.py`):**
   - Added out-of-domain guardrails (`B-18`), Policy-vs-SQL disambiguation (`_LIVE_DATA_CUE`, `_LIVE_TAUGHT_GUARD`), revenue table disambiguation (`outlets.revenue` vs `sales.amount`), `Fail`/`Action Required` audit filtering, `profit`/`margin_pct` and `below safety stock` SQL intents, and `TYPO_MAP` (`staf`, `attrtion`, `invntory`, `reordr`, `turnovr`, `empoyee`).
   - Fixed ambiguous multi-entity pronoun resolution, `Top N instead` / place-swap follow-ups, `taught_match()` ordering vs standalone sentence pronouns (`NEW-24`), and `_RC` cache-hit session synchronization in `gen_cached()` (`B-10`).
3. **RAG Precision & Citation Integrity (`rag.py`, `copilot_pro.py`, `server.py`):**
   - Eliminated live review noise on policy queries (`policy_only` branch skipping `rag.live_hits()`), filtered secondary `Taught:` chunks on document policy answers (`exclude_taught=True`), added BM25 floor & near-duplicate suppression, and enforced exact `[n]` citation-to-SSE index mapping.
4. **Expanded Dataset Validation & Teach Import Repair (`server.py`, `views_misc.py`, `copilot_pro.py`):**
   - Restored `@app.post("/api/copilot/teach/import")` in `server.py` and updated `GOAL = 200` in `views_misc.py`.
   - Extracted and validated `242` raw rows from [franchise_database (2).db](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/franchise_database%20(2).db) (`Milestone-4/taught_questions_expanded.csv` was not on disk) into **173** validated new static Q&As ([validated_taught_questions.csv](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/validated_taught_questions.csv)) combined with **60** preserved M3 rows = **233 unique taught questions** (`69` excluded: `4` section headers, `6` test prompts/curveballs, `24` unique live-DB questions, `30` near-duplicates/mismatches, `5` M3 overlaps/conflicts).

---

## 3. Application Functional Verification (Part 4.10)

Executed against isolated local FastAPI (`AI_MODE=off`, `233` taught Qs) via [functional_suite.py](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/functional_suite.py): **`41 / 41 passed (100.0%)`** ([functional_test_report.md](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/functional_test_report.md)).

- **Auth & Session (`7/7`):** Multi-role logins, `OUT-003` scoping, `401` invalid password rejection, `/api/logout` session invalidation.
- **Registration & Reset (`6/6`):** Customer registration, self-registration Admin privilege block (`Forced role=Customer`), duplicate rejection, security question lookup, and password reset invalidating old credentials.
- **RBAC & Masking (`9/9`):** `Admin`, `Franchise Owner`, `Store Manager`, `Staff`, and `Customer` matrix across pages, `/api/detail/*`, and masked `staff.csv`.
- **Dashboards & Reports (`3/3`):** All 15 Admin dashboard pages render cleanly, `/api/report/fr_exec` returns valid `84,502`-byte PDF (`%PDF-`), and `/api/audit.csv` exports clean records.
- **AI Agents (`4/4`):** Worker pulse active, `/api/run_agent` (`outlet`, `inventory`, `staff`, `audit`) + `/api/run_cycle` log DB runs and decisions, and `Staff` blocked with `HTTP 403`.
- **Simulator & Digital Twin (`5/5`):** Shock simulation runs without mutating live staff/outlet counts or applying negative revenue shock to SQLite; saved scenario persistence, re-run, side-by-side compare, Admin-only `/api/twin/propose` (`403` for Store Manager), and per-agent `/api/sim/run` verified.
- **Approvals Workflow (`7/7`):** Ticket creation, cross-outlet request block (`OUT-003` Store Manager cannot raise `OUT-007`), `403` approval block for Store Manager, Franchise Owner comment + approve, Admin reject, Store Manager `OUT-003` resolve vs `OUT-007` `403`, and `audit_log` persistence.

---

## 4. Known Gaps, Docker Status & Hardware Disclosures

1. **Docker & Hardware Mode Integration (Completed in D1–D6):** `Dockerfile`, `docker-compose.yml`, `docker-compose.gpu.yml`, `entrypoint.sh`, `requirements.txt`, `.env.example`, `.dockerignore`, restored offline `static/vendor/*` assets, graceful `SIGTERM` (`Exit 0`) signal handling, 90-day `seed` sales protection (`B-15` fix), and explicit `AI_MODE` (`auto`/`full`/`lite`/`off`) routing in `gpu.py` (`FULL >= 12 GB VRAM`, `LITE >= 4 GB GPU or >= 16 GB CPU RAM`, `OFF < LITE`) are now integrated and verified.
2. **Unavailable Hardware / Offline Model Tests (`BLOCKED`):**
   - Live `LITE` (`GGUF`/`bitsandbytes`) and `FULL` GPU (`Qwen2.5-*`, `facebook/nllb-200-distilled-600M` for `B-16`/`HQ-10` Hindi, MiniLM embeddings, CrossEncoder reranker) execution remain `BLOCKED` on this CPU-only, low-memory (`3.49 GB` Docker VM limit, `~5 GB` free host disk) host and must be executed on supported GPU/`>=16 GB` RAM hardware.
3. **Dataset Category Shortfalls (Reported Unmasked):** Combined `233` static rows (`Milestone-4/taught_questions.csv`) meet `6/10` targets; shortfalls remain in **Customer service** (`12/20`, `-8`), **Inventory and supply chain** (`17/25`, `-8`), **Marketing and ROI** (`18/20`, `-2`), and **Live why/what-if/comparison** (`0` static imports by rule; `27` raw DB2 prompts require live SQL/Digital Twin routing).
4. **Genuine Vendor Rendering vs Earlier Local Shim:** Part 4.10 screenshots (`01`–`14`) used Chrome CDP vendor shims before `/static/vendor/` restoration; Parts D3–D6 Docker screenshots (`docker_*`) capture native `echarts 5.5.1` and `leaflet 1.9.4` rendering directly from the restored vendor bundle without shims.

---

## 5. Complete Screenshot Evidence Index

- Teach & Copilot: [01_admin_teach_counter_and_import.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/01_admin_teach_counter_and_import.png), [03_copilot_taught_answer.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/03_copilot_taught_answer.png), [04_copilot_sql_answer.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/04_copilot_sql_answer.png), [05_copilot_rag_citations.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/05_copilot_rag_citations.png), [06_copilot_unknown_refusal.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/06_copilot_unknown_refusal.png), [07_copilot_insights.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/07_copilot_insights.png)
- System / Hardware Mode (`AI_MODE=off`): [08_admin_system_check_off_mode.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/08_admin_system_check_off_mode.png), [09_admin_gpu_models_off_mode.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/09_admin_gpu_models_off_mode.png)
- Functional Workflows (Part 4.10): [10_login_screen.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/10_login_screen.png), [11_command_dashboard.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/11_command_dashboard.png), [12_approvals_queue.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/12_approvals_queue.png), [13_digital_twin_simulation.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/13_digital_twin_simulation.png), [14_agent_outlets_dashboard.png](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/screenshots/14_agent_outlets_dashboard.png)
