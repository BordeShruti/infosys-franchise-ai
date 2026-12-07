# FranchiseOps AI — Off Mode Benchmark Report (Milestone 4)

- **Timestamp:** 2026-12-01T21:29:49
- **Target URL:** `http://127.0.0.1:8017`
- **Taught Questions in DB:** 233
- **Hardware / Model Config:** `cuda=False, torch=2.10.0+cpu, llm=failed, nllb=failed, embed=failed, rerank=failed, AI_MODE=off`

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
| Average response time | 47.2 ms |
| P50 response time | 46.5 ms |
| P95 response time | 103.1 ms |

## Benchmark Results (20 Questions)

| ID | Category | Expected Route | Actual Route | Time (ms) | Status | Failure / Notes |
|---|---|---|---|---:|---|---|
| B-01 | SQL-based | `exact` | `exact` | 14.4 | **PASS** | OK |
| B-02 | SQL-based | `exact` | `exact` | 48.6 | **PASS** | OK |
| B-03 | SQL-based | `exact` | `exact` | 51.6 | **PASS** | OK |
| B-04 | SQL-based | `exact` | `exact` | 112.9 | **PASS** | OK |
| B-05 | RAG-based | `knowledge` | `knowledge` | 46.2 | **PASS** | OK |
| B-06 | RAG-based | `knowledge` | `knowledge` | 27.8 | **PASS** | OK |
| B-07 | RAG-based | `knowledge` | `knowledge` | 44.1 | **PASS** | OK |
| B-08 | Taught | `taught` | `taught` | 61.9 | **PASS** | OK |
| B-09 | Taught | `taught` | `taught` | 33.9 | **PASS** | OK |
| B-10 | Follow-up | `exact` | `exact` | 46.7 | **PASS** | OK |
| B-11 | Follow-up | `exact` | `exact` | 47.1 | **PASS** | OK |
| B-12 | Typographical error | `exact` | `exact` | 25.6 | **PASS** | OK |
| B-13 | Typographical error | `exact` | `exact` | 63.6 | **PASS** | OK |
| B-14 | Chart generation | `exact` | `exact` | 26.6 | **PASS** | OK |
| B-15 | Chart generation | `exact` | `exact` | 59.7 | **PASS** | OK |
| B-16 | Multilingual | `exact` | `exact` | 17.6 | **BLOCKED** | Translation unavailable: NLLB-200 state is 'failed' in current hardware/network environment. |
| B-17 | Small talk | `chat` | `chat` | 26.9 | **PASS** | OK |
| B-18 | Unknown question | `unanswered` | `unanswered` | 24.9 | **PASS** | OK |
| B-19 | Live database | `exact|exact+llm` | `exact` | 102.6 | **PASS** | OK |
| B-20 | Live database | `exact` | `exact` | 62.2 | **PASS** | OK |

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
