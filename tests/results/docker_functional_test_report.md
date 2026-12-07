# FranchiseOps AI — Application Functional Test Report (Part 4.10)

- **Timestamp:** 2026-12-02T14:59:02
- **Target URL:** `http://127.0.0.1:8000`
- **Total Functional Checks:** 41
- **Passed / Failed:** **40 / 1** (**97.6%**)

## Area Breakdown

| Area | Passed | Total |
|---|---:|---:|
| Auth & Session | 7 | 7 |
| Registration & Reset | 5 | 6 |
| RBAC & Masking | 9 | 9 |
| Dashboards & Reports | 3 | 3 |
| AI Agents | 4 | 4 |
| Simulator & Digital Twin | 5 | 5 |
| Approvals Workflow | 7 | 7 |

## Detailed Test Cases

| ID | Area | Test Case | Status | Detail |
|---|---|---|---|---|
| AUTH-01 | Auth & Session | GET /api/public exposes demo accounts and security questions | **PASS** | roles=['Admin', 'Franchise Owner', 'Store Manager', 'Staff', 'Auditor'] |
| AUTH-02 | Auth & Session | Invalid password rejected with HTTP 401 | **PASS** | HTTP 401 |
| AUTH-03 | Auth & Session | Admin login & /api/me scope check | **PASS** | role=Admin, scope=None |
| AUTH-04 | Auth & Session | Franchise Owner login & /api/me scope check | **PASS** | role=Franchise Owner, scope=None |
| AUTH-05 | Auth & Session | Store Manager login & /api/me scope check | **PASS** | role=Store Manager, scope=OUT-003 |
| AUTH-06 | Auth & Session | Staff login & /api/me scope check | **PASS** | role=Staff, scope=OUT-003 |
| AUTH-07 | Auth & Session | POST /api/logout invalidates session cookie | **PASS** | after logout HTTP 401 |
| REG-01 | Registration & Reset | Register new Customer account succeeds | **PASS** | {"ok":true,"msg":"Account created. Sign in."} |
| REG-02 | Registration & Reset | Self-registration cannot create Admin privilege | **PASS** | Forced role=Customer |
| REG-03 | Registration & Reset | Duplicate email registration rejected cleanly | **PASS** | {"ok":false,"msg":"An account with this email or username already exists."} |
| REG-04 | Registration & Reset | Newly registered Customer can sign in | **PASS** | HTTP 200 |
| REG-05 | Registration & Reset | GET /api/question returns security question for reset | **PASS** | {"q":"What was the name of your first pet?","locked":false,"msg":""} |
| REG-06 | Registration & Reset | Password reset works and invalidates old password | **FAIL** | reset=True, old=401, new=429 |
| RBAC-01 | RBAC & Masking | Admin allowed /api/page/admin and /api/page/feeds | **PASS** | 200 / 200 |
| RBAC-02 | RBAC & Masking | Admin staff.csv includes salary column | **PASS** | staff_id,outlet_id,name,role,salary,overtime_hrs,job_satisfaction,age,tenure_years,work_life_balance |
| RBAC-03 | RBAC & Masking | Franchise Owner denied /api/page/admin (403) but allowed /api/page/feeds (200) | **PASS** | admin=403, feeds=200 |
| RBAC-04 | RBAC & Masking | Store Manager denied /api/page/admin and /api/page/feeds (403) | **PASS** | admin=403, feeds=403 |
| RBAC-05 | RBAC & Masking | Store Manager detail scoped to OUT-003 (200) and denied OUT-007 (403) | **PASS** | OUT-003=200, OUT-007=403 |
| RBAC-06 | RBAC & Masking | Store Manager staff.csv masks salary/age/name PII | **PASS** | staff_id,outlet_id,role,overtime_hrs,job_satisfaction,tenure_years,work_life_balance,predicted_attri |
| RBAC-07 | RBAC & Masking | Staff allowed /api/detail/OUT-003 (200) & denied OUT-007 + /api/page/reports (403) | **PASS** | OUT-003=200, OUT-007=403, reports=403 |
| RBAC-08 | RBAC & Masking | Customer denied internal operational dashboards (403) | **PASS** | all 5 operational pages returned 403 |
| RBAC-09 | RBAC & Masking | Customer allowed permitted pages (copilot, sentiment, profile) | **PASS** | copilot/sentiment/profile=200 |
| DASH-01 | Dashboards & Reports | All 15 Admin dashboard pages load with blocks | **PASS** | failed=[] |
| DASH-02 | Dashboards & Reports | Executive PDF report endpoint (/api/report/fr_exec) returns valid PDF | **PASS** | status=200, bytes=84752 |
| DASH-03 | Dashboards & Reports | Audit log CSV export returns HTTP 200 with header | **PASS** | ts,actor,event,target,detail |
| AGT-01 | AI Agents | /api/pulse shows active background worker and ready state | **PASS** | stage=ready, health=59.8, dec=201 |
| AGT-02 | AI Agents | On-demand /api/run_agent executes outlet/inventory/staff/audit & logs runs | **PASS** | ['outlet:200', 'inventory:200', 'staff:200', 'audit:200'], runs 1411->1415 |
| AGT-03 | AI Agents | POST /api/run_cycle runs all agents & records decision cycle | **PASS** | Agents finished in 2.1s, dec 201->202 |
| AGT-04 | AI Agents | Staff blocked from running agents manually (HTTP 403) | **PASS** | HTTP 403 |
| TWIN-01 | Simulator & Digital Twin | Digital Twin shock simulation succeeds without altering live DB | **PASS** | staff=(1250, 49280.77)==(1250, 49280.77), outlets_n=120==120, blocks=16 |
| TWIN-02 | Simulator & Digital Twin | Saved scenarios persist & appear under Digital Twin > Saved scenarios | **PASS** | saved scenarios present=b58521 |
| TWIN-03 | Simulator & Digital Twin | Re-run saved scenario & side-by-side compare return blocks | **PASS** | saved rerun & compare ok |
| TWIN-04 | Simulator & Digital Twin | Digital Twin propose allowed for Admin (200) and blocked for Store Manager (403) | **PASS** | mgr=403, adm=200 |
| TWIN-05 | Simulator & Digital Twin | Per-agent Simulator (/api/sim/run workforce) succeeds | **PASS** | blocks=11 |
| APPR-01 | Approvals Workflow | POST /api/approval/request creates proposed ticket | **PASS** | aid1=3302 |
| APPR-02 | Approvals Workflow | Scoped Store Manager cannot raise request for OUT-007 | **PASS** | {"ok":false,"msg":"You can only raise requests for your outlet (OUT-003)."} |
| APPR-03 | Approvals Workflow | Store Manager blocked from approving OUT-007 spend ticket (HTTP 403) | **PASS** | HTTP 403 |
| APPR-04 | Approvals Workflow | Franchise Owner comments and approves proposed ticket | **PASS** | status=resolved |
| APPR-05 | Approvals Workflow | Admin rejects proposed ticket & updates status | **PASS** | aid2=3303, status=rejected |
| APPR-06 | Approvals Workflow | Store Manager resolves OUT-003 ticket (200) & denied OUT-007 ticket (403) | **PASS** | out003=200, out007=403 |
| APPR-07 | Approvals Workflow | Audit log records login, agent runs, and actions | **PASS** | audit rows matching=40 |
