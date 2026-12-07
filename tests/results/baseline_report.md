# FranchiseOps AI — Baseline Benchmark Report (Milestone 4, Part 4.2)

- **Timestamp:** 2026-12-01T19:06:34
- **Target URL:** `http://127.0.0.1:8012`
- **Taught Questions in DB:** 60
- **Hardware / Model Config:** `cuda=False, torch=2.10.0+cpu, llm=pending, nllb=pending, embed=pending, rerank=pending, AI_MODE=unset`

## Summary Metrics

| Metric | Value |
|---|---:|
| Total benchmark cases | 20 |
| Successfully executed cases | 19 |
| Blocked cases | 1 |
| Correct answers (in-scope) | 13 |
| Incorrect answers | 6 |
| Unanswered questions (in-scope) | 0 |
| Appropriate unknown-question refusals | 0 |
| In-scope answer rate | 68.4% |
| Overall benchmark pass rate | 65.0% |
| Intent routing accuracy | 85.0% |
| Average response time | 147.1 ms |
| P50 response time | 78.8 ms |
| P95 response time | 226.1 ms |

## Benchmark Results (20 Questions)

| ID | Category | Expected Route | Actual Route | Time (ms) | Status | Failure / Notes |
|---|---|---|---|---:|---|---|
| B-01 | SQL-based | `exact` | `exact` | 1429.4 | **PASS** | OK |
| B-02 | SQL-based | `exact` | `exact` | 83.5 | **FAIL** | Expected Hyderabad staff count 86 not found in answer. |
| B-03 | SQL-based | `exact` | `exact` | 84.2 | **PASS** | OK |
| B-04 | SQL-based | `exact` | `exact` | 54.3 | **PASS** | OK |
| B-05 | RAG-based | `knowledge` | `knowledge` | 162.8 | **PASS** | OK |
| B-06 | RAG-based | `knowledge` | `exact` | 119.3 | **FAIL** | Missing reorder facts (True), citation (False), or Inventory Policy source (True). |
| B-07 | RAG-based | `knowledge` | `exact` | 102.3 | **FAIL** | Missing service-recovery facts (False), citation (False), or CSAT source (True). |
| B-08 | Taught | `taught` | `taught` | 44.0 | **PASS** | OK |
| B-09 | Taught | `taught` | `taught` | 36.2 | **PASS** | OK |
| B-10 | Follow-up | `exact` | `exact` | 67.3 | **PASS** | OK |
| B-11 | Follow-up | `exact` | `exact` | 95.8 | **PASS** | OK |
| B-12 | Typographical error | `exact` | `exact` | 63.5 | **FAIL** | Expected highest-attrition staff (STF-0142) not returned. |
| B-13 | Typographical error | `exact` | `exact` | 94.0 | **PASS** | OK |
| B-14 | Chart generation | `exact` | `exact` | 72.8 | **PASS** | OK |
| B-15 | Chart generation | `exact` | `exact` | 74.2 | **PASS** | OK |
| B-16 | Multilingual | `exact` | `exact` | 38.8 | **BLOCKED** | Translation unavailable: NLLB-200 state is 'pending' in current hardware/network environment. |
| B-17 | Small talk | `chat` | `chat` | 34.1 | **PASS** | OK |
| B-18 | Unknown question | `unanswered` | `exact` | 109.4 | **FAIL** | Leaked unrelated inventory/agent fallback summary on out-of-domain question. |
| B-19 | Live database | `exact|exact+llm` | `exact` | 63.5 | **FAIL** | Expected OUT-003 explanation missing. |
| B-20 | Live database | `exact` | `exact` | 111.7 | **PASS** | OK |

## Security & RBAC Validation

| Role | Check | Status | Detail |
|---|---|---|---|
| Admin | Admin page access | **PASS** | HTTP 200 (expected 200) |
| Store Manager | Admin page denied (HTTP 403) | **PASS** | HTTP 403 (expected 403) |
| Store Manager | Cross-outlet detail /api/detail/OUT-007 blocked (scope=OUT-003) | **PASS** | HTTP 403 (expected 403) |
| Store Manager | Copilot cross-outlet ID lookup blocked (OUT-007) | **PASS** | Blocked cross-outlet data |
| Store Manager | Copilot cross-outlet city staff query blocked (Mumbai) | **PASS** | Did not leak Mumbai staff count |
| Store Manager | Salary masking with keyword 'staff' | **PASS** | Masked/denied salary query |
| Store Manager | Salary masking bypass test ('What is the average salary?') | **FAIL** | CONFIRMED LEAK: qa.py avg aggregation bypassed salary mask |
| Staff | Admin page denied (HTTP 403) | **PASS** | HTTP 403 (expected 403) |
| Staff | Cross-outlet detail /api/detail/OUT-007 blocked (scope=None) | **FAIL** | HTTP 200 (expected 403) |
| Staff | Copilot cross-outlet ID lookup blocked (OUT-007) | **FAIL** | Exposed cross-outlet data or unexpected reply |
| Staff | Copilot cross-outlet city staff query blocked (Mumbai) | **PASS** | Did not leak Mumbai staff count |
| Staff | Salary masking with keyword 'staff' | **PASS** | Masked/denied salary query |
| Staff | Salary masking bypass test ('What is the average salary?') | **FAIL** | CONFIRMED LEAK: qa.py avg aggregation bypassed salary mask |
