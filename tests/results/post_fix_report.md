# FranchiseOps AI — Post Fix Benchmark Report (Milestone 4)

- **Timestamp:** 2026-12-01T19:37:14
- **Target URL:** `http://127.0.0.1:8014`
- **Taught Questions in DB:** 60
- **Hardware / Model Config:** `cuda=False, torch=2.10.0+cpu, llm=failed, nllb=failed, embed=pending, rerank=pending, AI_MODE=unset`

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
| Intent routing accuracy | 100.0% |
| Average response time | 125.5 ms |
| P50 response time | 61.9 ms |
| P95 response time | 180.9 ms |

## Benchmark Results (20 Questions)

| ID | Category | Expected Route | Actual Route | Time (ms) | Status | Failure / Notes |
|---|---|---|---|---:|---|---|
| B-01 | SQL-based | `exact` | `exact` | 1286.2 | **PASS** | OK |
| B-02 | SQL-based | `exact` | `exact` | 78.5 | **PASS** | OK |
| B-03 | SQL-based | `exact` | `exact` | 85.2 | **PASS** | OK |
| B-04 | SQL-based | `exact` | `exact` | 78.9 | **PASS** | OK |
| B-05 | RAG-based | `knowledge` | `knowledge` | 59.9 | **PASS** | OK |
| B-06 | RAG-based | `knowledge` | `knowledge` | 38.9 | **PASS** | OK |
| B-07 | RAG-based | `knowledge` | `knowledge` | 48.4 | **PASS** | OK |
| B-08 | Taught | `taught` | `taught` | 31.0 | **PASS** | OK |
| B-09 | Taught | `taught` | `taught` | 34.8 | **PASS** | OK |
| B-10 | Follow-up | `exact` | `exact` | 59.7 | **PASS** | OK |
| B-11 | Follow-up | `exact` | `exact` | 77.1 | **PASS** | OK |
| B-12 | Typographical error | `exact` | `exact` | 61.6 | **PASS** | OK |
| B-13 | Typographical error | `exact` | `exact` | 118.3 | **PASS** | OK |
| B-14 | Chart generation | `exact` | `exact` | 66.4 | **PASS** | OK |
| B-15 | Chart generation | `exact` | `exact` | 62.1 | **PASS** | OK |
| B-16 | Multilingual | `exact` | `exact` | 41.4 | **BLOCKED** | Translation unavailable: NLLB-200 state is 'failed' in current hardware/network environment. |
| B-17 | Small talk | `chat` | `chat` | 30.8 | **PASS** | OK |
| B-18 | Unknown question | `unanswered` | `unanswered` | 36.1 | **PASS** | OK |
| B-19 | Live database | `exact|exact+llm` | `exact` | 122.7 | **PASS** | OK |
| B-20 | Live database | `exact` | `exact` | 91.0 | **PASS** | OK |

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
