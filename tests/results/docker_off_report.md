# FranchiseOps AI — Docker Off Benchmark Report (Milestone 4)

- **Timestamp:** 2026-12-02T18:14:40
- **Target URL:** `http://127.0.0.1:8000`
- **Taught Questions in DB:** 233
- **Hardware / Model Config:** `cuda=False, torch=2.10.0+cpu, llm=off, nllb=off, embed=off, rerank=off, AI_MODE=auto`

## Summary Metrics

| Metric | Value |
|---|---:|
| Total benchmark cases | 20 |
| Successfully executed cases | 19 |
| Blocked cases | 1 |
| Correct answers (in-scope) | 18 |
| Incorrect answers | 0 |
| Unanswered questions (in-scope) | 0 |
| Appropriate unknown-question refusals | 1 |
| In-scope answer rate | 94.7% |
| Overall benchmark pass rate | 95.0% |
| Intent routing accuracy | 95.0% |
| Average response time | 1180.3 ms |
| P50 response time | 107.1 ms |
| P95 response time | 1270.6 ms |

## Benchmark Results (20 Questions)

| ID | Category | Expected Route | Actual Route | Time (ms) | Status | Failure / Notes |
|---|---|---|---|---:|---|---|
| B-01 | SQL-based | `exact` | `exact` | 21504.1 | **PASS** | OK |
| B-02 | SQL-based | `exact` | `exact` | 111.1 | **PASS** | OK |
| B-03 | SQL-based | `exact` | `exact` | 153.4 | **PASS** | OK |
| B-04 | SQL-based | `exact` | `exact` | 128.3 | **PASS** | OK |
| B-05 | RAG-based | `knowledge` | `knowledge` | 151.6 | **PASS** | OK |
| B-06 | RAG-based | `knowledge` | `knowledge` | 83.2 | **PASS** | OK |
| B-07 | RAG-based | `knowledge` | `knowledge` | 190.8 | **PASS** | OK |
| B-08 | Taught | `taught` | `taught` | 103.1 | **PASS** | OK |
| B-09 | Taught | `taught` | `taught` | 65.8 | **PASS** | OK |
| B-10 | Follow-up | `exact` | `exact` | 90.8 | **PASS** | OK |
| B-11 | Follow-up | `exact` | `exact` | 83.3 | **PASS** | OK |
| B-12 | Typographical error | `exact` | `exact` | 83.8 | **PASS** | OK |
| B-13 | Typographical error | `exact` | `exact` | 205.7 | **PASS** | OK |
| B-14 | Chart generation | `exact` | `exact` | 99.0 | **PASS** | OK |
| B-15 | Chart generation | `exact` | `exact` | 117.9 | **PASS** | OK |
| B-16 | Multilingual | `exact` | `exact` | 58.2 | **BLOCKED** | Translation unavailable: NLLB-200 state is 'off' in current hardware/network environment. |
| B-17 | Small talk | `chat` | `chat` | 40.9 | **PASS** | OK |
| B-18 | Unknown question | `unanswered` | `unanswered` | 45.8 | **PASS** | OK |
| B-19 | Live database | `exact|exact+llm` | `exact` | 166.7 | **PASS** | OK |
| B-20 | Live database | `exact` | `exact` | 121.8 | **PASS** | OK |

## Security & RBAC Validation

| Role | Check | Status | Detail |
|---|---|---|---|
| Admin | Admin page access | **PASS** | HTTP 200 (expected 200) |
| Store Manager | Admin page denied (HTTP 403) | **PASS** | HTTP 403 (expected 403) |
| Store Manager | Cross-outlet detail /api/detail/OUT-007 blocked (scope=OUT-003) | **PASS** | HTTP 403 (expected 403) |
| Store Manager | Copilot cross-outlet ID lookup blocked (OUT-007) | **PASS** | Blocked cross-outlet data |
| Store Manager | Copilot cross-outlet city staff query blocked (Mumbai) | **PASS** | Did not leak Mumbai staff count |
| Store Manager | Salary masking with keyword 'staff' | **PASS** | Masked/denied salary query |
| Store Manager | Salary masking bypass test ('What is the average salary?') | **PASS** | Masked/denied salary query |
| Staff | Admin page denied (HTTP 403) | **PASS** | HTTP 403 (expected 403) |
| Staff | Cross-outlet detail /api/detail/OUT-007 blocked (scope=OUT-003) | **PASS** | HTTP 403 (expected 403) |
| Staff | Copilot cross-outlet ID lookup blocked (OUT-007) | **PASS** | Blocked cross-outlet data |
| Staff | Copilot cross-outlet city staff query blocked (Mumbai) | **PASS** | Did not leak Mumbai staff count |
| Staff | Salary masking with keyword 'staff' | **PASS** | Masked/denied salary query |
| Staff | Salary masking bypass test ('What is the average salary?') | **PASS** | Masked/denied salary query |
