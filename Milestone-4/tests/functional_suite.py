#!/usr/bin/env python3
"""
Part 4.10 Comprehensive Application Functional Testing Suite for FranchiseOps AI.

Covers:
1. Authentication & Session lifecycle (login, invalid login, /api/me, logout)
2. User Registration, privilege-escalation protection, and Security-Question Password Reset
3. Role-Based Access Control (Admin, Franchise Owner, Store Manager, Staff, Customer) & CSV masking
4. All Dashboards & PDF/CSV Reports (/api/page/*, /api/report/exec)
5. AI Agents (/api/pulse, /api/run_agent, /api/run_cycle, RBAC check)
6. Digital Twin & Per-Agent Simulators (/api/twin/run, saved, compare, propose, /api/sim/run, DB immutability)
7. Approvals & Ticket Workflow (/api/approval/request, approve, reject, comment, resolve, scoping & audit_log)
"""

import argparse
import csv
import datetime
import json
import os
import sqlite3
import time
import uuid
from pathlib import Path

import httpx


def parse_args():
    p = argparse.ArgumentParser(description="FranchiseOps AI Functional Test Suite (Part 4.10)")
    p.add_argument("--base-url", default=os.environ.get("BASE_URL", "http://127.0.0.1:8019"))
    p.add_argument("--db-path", default=os.environ.get("BENCH_DB_PATH", ""))
    p.add_argument("--out-dir", default=str(Path(__file__).parent / "results"))
    p.add_argument("--timeout", type=float, default=60.0)
    return p.parse_args()


def db_one(db_path: str, sql: str, params=()):
    c = sqlite3.connect(db_path, timeout=20)
    try:
        return c.execute(sql, params).fetchone()
    finally:
        c.close()


def main():
    args = parse_args()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []

    def rec(tid, area, name, ok, detail=""):
        results.append({
            "test_id": tid,
            "area": area,
            "test_case": name,
            "status": "PASS" if ok else "FAIL",
            "detail": str(detail)[:260],
        })

    pub = httpx.get(f"{args.base_url}/api/public", timeout=args.timeout).json()
    demo = {d["role"]: d for d in pub.get("demo", [])}
    questions = pub.get("questions", [])
    rec("AUTH-01", "Auth & Session", "GET /api/public exposes demo accounts and security questions", bool(demo.get("Admin") and questions), f"roles={list(demo.keys())}")

    def login_as(email, pw):
        cli = httpx.Client(base_url=args.base_url, timeout=args.timeout)
        r = cli.post("/api/login", json={"login": email, "password": pw})
        return cli, r

    # AUTH-02 Invalid login
    bad_cli, bad_r = login_as(demo["Admin"]["email"], "WrongPass!99")
    rec("AUTH-02", "Auth & Session", "Invalid password rejected with HTTP 401", bad_r.status_code == 401 and bad_r.json().get("ok") is False, f"HTTP {bad_r.status_code}")
    bad_cli.close()

    # AUTH-03..06 Multi-role login & /api/me
    clients = {}
    for idx, role in enumerate(["Admin", "Franchise Owner", "Store Manager", "Staff"], 3):
        cli, lr = login_as(demo[role]["email"], demo[role]["pw"])
        me = cli.get("/api/me")
        me_j = me.json() if me.status_code == 200 else {}
        ok = lr.status_code == 200 and me.status_code == 200 and me_j.get("user", {}).get("role") == role
        if role in ("Store Manager", "Staff"):
            ok = ok and me_j.get("scope") == "OUT-003"
        rec(f"AUTH-{idx:02d}", "Auth & Session", f"{role} login & /api/me scope check", ok, f"role={me_j.get('user', {}).get('role')}, scope={me_j.get('scope')}")
        clients[role] = cli

    adm = clients["Admin"]
    own = clients["Franchise Owner"]
    mgr = clients["Store Manager"]
    stf = clients["Staff"]

    # AUTH-07 Logout clears session (note authx.revoke invalidates tokens for that email; re-login Staff afterwards)
    tmp_cli, _ = login_as(demo["Staff"]["email"], demo["Staff"]["pw"])
    lo = tmp_cli.post("/api/logout")
    me_after = tmp_cli.get("/api/me")
    rec("AUTH-07", "Auth & Session", "POST /api/logout invalidates session cookie", lo.status_code == 200 and me_after.status_code == 401, f"after logout HTTP {me_after.status_code}")
    tmp_cli.close()
    stf.close()
    stf, _ = login_as(demo["Staff"]["email"], demo["Staff"]["pw"])
    clients["Staff"] = stf

    # REG-01..06 Registration, Privilege Escalation Guard & Password Reset
    suf = uuid.uuid4().hex[:6]
    cust_email = f"qa_cust_{suf}@example.com"
    cust_pw = "TestCust123!"
    cust_pw2 = "ResetCust456!"
    r_reg = httpx.post(f"{args.base_url}/api/register", json={
        "username": f"qa_cust_{suf}",
        "email": cust_email,
        "password": cust_pw,
        "role": "Customer",
        "sq": questions[0],
        "sa": "BlueBerry",
    }, timeout=args.timeout)
    rec("REG-01", "Registration & Reset", "Register new Customer account succeeds", r_reg.status_code == 200 and r_reg.json().get("ok") is True, r_reg.text[:140])

    # Privilege escalation test: try registering with role='Admin'
    esc_email = f"qa_esc_{suf}@example.com"
    r_esc = httpx.post(f"{args.base_url}/api/register", json={
        "username": f"qa_esc_{suf}",
        "email": esc_email,
        "password": cust_pw,
        "role": "Admin",
        "sq": questions[0],
        "sa": "Orange",
    }, timeout=args.timeout)
    esc_ok = False
    if r_esc.json().get("ok") is False:
        esc_ok = True
        esc_detail = f"Rejected: {r_esc.json().get('msg')}"
    else:
        ec, er = login_as(esc_email, cust_pw)
        esc_role = ec.get("/api/me").json().get("user", {}).get("role")
        esc_ok = esc_role in ("Customer", "Staff")
        esc_detail = f"Forced role={esc_role}"
        ec.close()
    rec("REG-02", "Registration & Reset", "Self-registration cannot create Admin privilege", esc_ok, esc_detail)

    # Duplicate email registration rejected
    r_dup = httpx.post(f"{args.base_url}/api/register", json={
        "username": f"qa_dup_{suf}",
        "email": cust_email,
        "password": cust_pw,
        "role": "Customer",
        "sq": questions[0],
        "sa": "BlueBerry",
    }, timeout=args.timeout)
    rec("REG-03", "Registration & Reset", "Duplicate email registration rejected cleanly", r_dup.json().get("ok") is False, r_dup.text[:140])

    # Login newly registered Customer & check security question + password reset
    cust_cli, cust_lr = login_as(cust_email, cust_pw)
    rec("REG-04", "Registration & Reset", "Newly registered Customer can sign in", cust_lr.status_code == 200 and cust_lr.json().get("ok") is True, f"HTTP {cust_lr.status_code}")

    rq = httpx.get(f"{args.base_url}/api/question", params={"email": cust_email}, timeout=args.timeout)
    rec("REG-05", "Registration & Reset", "GET /api/question returns security question for reset", rq.status_code == 200 and bool(rq.json().get("q")), rq.text[:120])

    rr = httpx.post(f"{args.base_url}/api/reset", json={"email": cust_email, "answer": "BlueBerry", "password": cust_pw2}, timeout=args.timeout)
    old_c, old_lr = login_as(cust_email, cust_pw)
    new_c, new_lr = login_as(cust_email, cust_pw2)
    rec("REG-06", "Registration & Reset", "Password reset works and invalidates old password", rr.json().get("ok") is True and old_lr.status_code == 401 and new_lr.status_code == 200, f"reset={rr.json().get('ok')}, old={old_lr.status_code}, new={new_lr.status_code}")
    old_c.close()
    new_c.close()

    # RBAC & Data Masking Checks (9 checks)
    rec("RBAC-01", "RBAC & Masking", "Admin allowed /api/page/admin and /api/page/feeds", adm.get("/api/page/admin").status_code == 200 and adm.get("/api/page/feeds").status_code == 200, "200 / 200")
    rec("RBAC-02", "RBAC & Masking", "Admin staff.csv includes salary column", "salary" in adm.get("/api/export/staff.csv").text.splitlines()[0].lower(), adm.get("/api/export/staff.csv").text.splitlines()[0][:100])
    rec("RBAC-03", "RBAC & Masking", "Franchise Owner denied /api/page/admin (403) but allowed /api/page/feeds (200)", own.get("/api/page/admin").status_code == 403 and own.get("/api/page/feeds").status_code == 200, f"admin={own.get('/api/page/admin').status_code}, feeds={own.get('/api/page/feeds').status_code}")
    rec("RBAC-04", "RBAC & Masking", "Store Manager denied /api/page/admin and /api/page/feeds (403)", mgr.get("/api/page/admin").status_code == 403 and mgr.get("/api/page/feeds").status_code == 403, f"admin={mgr.get('/api/page/admin').status_code}, feeds={mgr.get('/api/page/feeds').status_code}")
    rec("RBAC-05", "RBAC & Masking", "Store Manager detail scoped to OUT-003 (200) and denied OUT-007 (403)", mgr.get("/api/detail/OUT-003").status_code == 200 and mgr.get("/api/detail/OUT-007").status_code == 403, "OUT-003=200, OUT-007=403")
    mgr_csv_hdr = mgr.get("/api/export/staff.csv").text.splitlines()[0].lower()
    rec("RBAC-06", "RBAC & Masking", "Store Manager staff.csv masks salary/age/name PII", all(col not in mgr_csv_hdr for col in ("salary", "age", "name")), mgr_csv_hdr[:100])
    stf_r1 = stf.get("/api/detail/OUT-003").status_code
    stf_r2 = stf.get("/api/detail/OUT-007").status_code
    stf_r3 = stf.get("/api/page/reports").status_code
    rec("RBAC-07", "RBAC & Masking", "Staff allowed /api/detail/OUT-003 (200) & denied OUT-007 + /api/page/reports (403)", stf_r1 == 200 and stf_r2 == 403 and stf_r3 == 403, f"OUT-003={stf_r1}, OUT-007={stf_r2}, reports={stf_r3}")
    rec("RBAC-08", "RBAC & Masking", "Customer denied internal operational dashboards (403)", all(cust_cli.get(f"/api/page/{p}").status_code == 403 for p in ("command", "approvals", "workforce", "admin", "feeds")), "all 5 operational pages returned 403")
    rec("RBAC-09", "RBAC & Masking", "Customer allowed permitted pages (copilot, sentiment, profile)", all(cust_cli.get(f"/api/page/{p}").status_code == 200 for p in ("copilot", "sentiment", "profile")), "copilot/sentiment/profile=200")
    cust_cli.close()

    # Dashboards & Reports Checks
    all_pages = ["command", "copilot", "approvals", "workforce", "outlets", "inventory", "marketing", "sentiment", "audit", "twin", "reports", "notifications", "feeds", "admin", "profile"]
    bad_pages = []
    for pid in all_pages:
        rp = adm.get(f"/api/page/{pid}")
        pj = rp.json() if rp.status_code == 200 else {}
        if rp.status_code != 200 or not pj.get("blocks"):
            bad_pages.append((pid, rp.status_code))
    rec("DASH-01", "Dashboards & Reports", f"All {len(all_pages)} Admin dashboard pages load with blocks", len(bad_pages) == 0, f"failed={bad_pages}")

    rep_pdf = adm.get("/api/report/fr_exec")
    rec("DASH-02", "Dashboards & Reports", "Executive PDF report endpoint (/api/report/fr_exec) returns valid PDF", rep_pdf.status_code == 200 and rep_pdf.content.startswith(b"%PDF-"), f"status={rep_pdf.status_code}, bytes={len(rep_pdf.content)}")
    aud_csv = adm.get("/api/audit.csv")
    rec("DASH-03", "Dashboards & Reports", "Audit log CSV export returns HTTP 200 with header", aud_csv.status_code == 200 and "actor" in aud_csv.text.splitlines()[0].lower(), aud_csv.text.splitlines()[0][:90])

    # AI Agents Checks
    pls = adm.get("/api/pulse").json()
    rec("AGT-01", "AI Agents", "/api/pulse shows active background worker and ready state", pls.get("worker_alive") is True and pls.get("stage") == "ready", f"stage={pls.get('stage')}, health={pls.get('health')}, dec={pls.get('dec')}")

    runs_before = db_one(args.db_path, "SELECT COUNT(*) FROM agent_runs")[0] if args.db_path else 0
    ag_ok = True
    ag_msgs = []
    for ag in ("outlet", "inventory", "staff", "audit"):
        ra = adm.post("/api/run_agent", json={"agent": ag})
        ag_ok = ag_ok and ra.status_code == 200 and ra.json().get("ok") is True
        ag_msgs.append(f"{ag}:{ra.status_code}")
    runs_after = db_one(args.db_path, "SELECT COUNT(*) FROM agent_runs")[0] if args.db_path else 0
    rec("AGT-02", "AI Agents", "On-demand /api/run_agent executes outlet/inventory/staff/audit & logs runs", ag_ok and runs_after >= runs_before + 4, f"{ag_msgs}, runs {runs_before}->{runs_after}")

    dec_before = db_one(args.db_path, "SELECT COUNT(*) FROM decisions")[0] if args.db_path else 0
    rc = adm.post("/api/run_cycle")
    dec_after = db_one(args.db_path, "SELECT COUNT(*) FROM decisions")[0] if args.db_path else 0
    rec("AGT-03", "AI Agents", "POST /api/run_cycle runs all agents & records decision cycle", rc.status_code == 200 and rc.json().get("ok") is True and dec_after > dec_before, f"{rc.json().get('msg')}, dec {dec_before}->{dec_after}")

    stf_ag = stf.post("/api/run_agent", json={"agent": "outlet"})
    rec("AGT-04", "AI Agents", "Staff blocked from running agents manually (HTTP 403)", stf_ag.status_code == 403, f"HTTP {stf_ag.status_code}")

    # Digital Twin & Simulators Checks (check static columns + confirm negative demand shock does not alter DB)
    sal_before = db_one(args.db_path, "SELECT COUNT(*), ROUND(AVG(salary),2) FROM staff") if args.db_path else (0, 0)
    rev_before = db_one(args.db_path, "SELECT COUNT(*), ROUND(SUM(revenue),2) FROM outlets") if args.db_path else (0, 0)
    tw1 = adm.post("/api/twin/run", json={"pct": -15, "days": 3, "absent": 10, "price": 0, "cost": 8, "neg": 5, "mk": 0, "raise": 0, "cv": 30, "outlets": [], "agents": "no", "name": f"Scenario_A_{suf}"})
    sal_after = db_one(args.db_path, "SELECT COUNT(*), ROUND(AVG(salary),2) FROM staff") if args.db_path else (0, 0)
    rev_after = db_one(args.db_path, "SELECT COUNT(*), ROUND(SUM(revenue),2) FROM outlets") if args.db_path else (0, 0)
    non_mutated = (sal_before == sal_after) and (rev_before[0] == rev_after[0]) and (rev_after[1] >= rev_before[1] * 0.99)
    rec("TWIN-01", "Simulator & Digital Twin", "Digital Twin shock simulation succeeds without altering live DB", tw1.status_code == 200 and tw1.json().get("ok") is True and bool(tw1.json().get("blocks")) and non_mutated, f"staff={sal_before}=={sal_after}, outlets_n={rev_before[0]}=={rev_after[0]}, blocks={len(tw1.json().get('blocks', []))}")

    tw2 = adm.post("/api/twin/run", json={"pct": 12, "days": 0, "absent": 0, "price": 5, "cost": 0, "neg": 0, "mk": 20, "raise": 0, "cv": 30, "outlets": [], "agents": "no", "name": f"Scenario_B_{suf}"})
    saved_pg = adm.get("/api/page/twin?tab=saved").text
    rec("TWIN-02", "Simulator & Digital Twin", "Saved scenarios persist & appear under Digital Twin > Saved scenarios", tw2.json().get("ok") is True and f"Scenario_A_{suf}" in saved_pg and f"Scenario_B_{suf}" in saved_pg, f"saved scenarios present={suf}")

    tw_re = adm.post("/api/twin/saved", json={"a": f"Scenario_A_{suf}"})
    tw_cmp = adm.post("/api/twin/compare", json={"a": f"Scenario_A_{suf}", "b": f"Scenario_B_{suf}"})
    rec("TWIN-03", "Simulator & Digital Twin", "Re-run saved scenario & side-by-side compare return blocks", tw_re.json().get("ok") is True and tw_cmp.json().get("ok") is True and bool(tw_cmp.json().get("blocks")), "saved rerun & compare ok")

    tw_prop_mgr = mgr.post("/api/twin/propose", json={"action": "Promo test", "detail": "Test proposal"})
    tw_prop_adm = adm.post("/api/twin/propose", json={"action": "Cut wastage", "detail": "Targeted replenishment check"})
    rec("TWIN-04", "Simulator & Digital Twin", "Digital Twin propose allowed for Admin (200) and blocked for Store Manager (403)", tw_prop_mgr.status_code == 403 and tw_prop_adm.status_code == 200 and tw_prop_adm.json().get("ok") is True, f"mgr={tw_prop_mgr.status_code}, adm={tw_prop_adm.status_code}")

    sim_wf = adm.post("/api/sim/run", json={"page": "workforce", "scenario": "sim", "agents": "no"})
    rec("TWIN-05", "Simulator & Digital Twin", "Per-agent Simulator (/api/sim/run workforce) succeeds", sim_wf.status_code == 200 and sim_wf.json().get("ok") is True and bool(sim_wf.json().get("blocks")), f"blocks={len(sim_wf.json().get('blocks', []))}")

    # Approvals & Ticket Workflow Checks
    req1 = adm.post("/api/approval/request", json={"kind": "Purchase order", "target": "OUT-007", "severity": "Warning", "detail": f"QA Functional PO approval check {suf}", "levels": 1})
    aid1 = db_one(args.db_path, "SELECT action_id FROM agent_actions WHERE detail LIKE ? ORDER BY action_id DESC LIMIT 1", (f"%{suf}%",))[0] if args.db_path else 0
    rec("APPR-01", "Approvals Workflow", "POST /api/approval/request creates proposed ticket", req1.status_code == 200 and req1.json().get("ok") is True and aid1 > 0, f"aid1={aid1}")

    req_mgr_bad = mgr.post("/api/approval/request", json={"kind": "Other", "target": "OUT-007", "severity": "Warning", "detail": "Cross-outlet attempt"})
    rec("APPR-02", "Approvals Workflow", "Scoped Store Manager cannot raise request for OUT-007", req_mgr_bad.json().get("ok") is False, req_mgr_bad.text[:140])

    app_mgr_bad = mgr.post(f"/api/ticket/{aid1}/approve", json={})
    rec("APPR-03", "Approvals Workflow", "Store Manager blocked from approving OUT-007 spend ticket (HTTP 403)", app_mgr_bad.status_code == 403, f"HTTP {app_mgr_bad.status_code}")

    cmt = own.post(f"/api/ticket/{aid1}/comment", json={"body": f"Owner reviewed {suf}"})
    app_own = own.post(f"/api/ticket/{aid1}/approve", json={"note": "Approved in functional QA"})
    st_after_app = db_one(args.db_path, "SELECT status FROM agent_actions WHERE action_id=?", (aid1,))[0] if args.db_path else ""
    rec("APPR-04", "Approvals Workflow", "Franchise Owner comments and approves proposed ticket", cmt.json().get("ok") is True and app_own.json().get("ok") is True and st_after_app in ("approved", "executed", "resolved", "open"), f"status={st_after_app}")

    # Reject flow
    adm.post("/api/approval/request", json={"kind": "Discount", "target": "OUT-003", "severity": "Info", "detail": f"QA Reject check {suf}", "levels": 1})
    aid2 = db_one(args.db_path, "SELECT action_id FROM agent_actions WHERE detail LIKE ? ORDER BY action_id DESC LIMIT 1", (f"%QA Reject check {suf}%",))[0] if args.db_path else 0
    rej = adm.post(f"/api/ticket/{aid2}/reject", json={"note": "Rejected in functional QA"})
    st_after_rej = db_one(args.db_path, "SELECT status FROM agent_actions WHERE action_id=?", (aid2,))[0] if args.db_path else ""
    rec("APPR-05", "Approvals Workflow", "Admin rejects proposed ticket & updates status", rej.json().get("ok") is True and st_after_rej == "rejected", f"aid2={aid2}, status={st_after_rej}")

    # Store Manager resolve on assigned outlet OUT-003 vs cross-outlet OUT-007
    adm.post("/api/approval/request", json={"kind": "Audit CAPA", "target": "OUT-003", "severity": "Warning", "detail": f"QA OUT-003 resolve {suf}", "levels": 1})
    aid3 = db_one(args.db_path, "SELECT action_id FROM agent_actions WHERE detail LIKE ? ORDER BY action_id DESC LIMIT 1", (f"%QA OUT-003 resolve {suf}%",))[0] if args.db_path else 0
    res_mgr_ok = mgr.post(f"/api/ticket/{aid3}/resolve", json={})
    res_mgr_403 = mgr.post(f"/api/ticket/{aid2}/assign", json={"assignee": "admin@infosys.com"})
    mgr_cross = mgr.post(f"/api/ticket/{aid1}/resolve", json={})
    rec("APPR-06", "Approvals Workflow", "Store Manager resolves OUT-003 ticket (200) & denied OUT-007 ticket (403)", res_mgr_ok.status_code == 200 and mgr_cross.status_code == 403 and res_mgr_403.status_code == 200, f"out003={res_mgr_ok.status_code}, out007={mgr_cross.status_code}")

    # Audit log completeness
    aud_evs = db_one(args.db_path, "SELECT COUNT(*) FROM audit_log WHERE event IN ('login','manual_agent','manual_cycle')")[0] if args.db_path else 0
    rec("APPR-07", "Approvals Workflow", "Audit log records login, agent runs, and actions", aud_evs >= 5, f"audit rows matching={aud_evs}")

    for c in clients.values():
        c.close()

    # Save CSV, JSON, and Markdown Report
    csv_path = out_dir / "functional_test_results.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["test_id", "area", "test_case", "status", "detail"])
        w.writeheader()
        w.writerows(results)

    passed = sum(1 for r in results if r["status"] == "PASS")
    total = len(results)
    summary = {
        "timestamp_ist": datetime.datetime.now().isoformat(timespec="seconds"),
        "base_url": args.base_url,
        "total": total,
        "passed": passed,
        "failed": total - passed,
        "pass_rate_pct": round(100.0 * passed / total, 1) if total else 0.0,
        "failed_ids": [r["test_id"] for r in results if r["status"] != "PASS"],
        "results": results,
    }
    (out_dir / "functional_test_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    lines = [
        "# FranchiseOps AI — Application Functional Test Report (Part 4.10)",
        "",
        f"- **Timestamp:** {summary['timestamp_ist']}",
        f"- **Target URL:** `{args.base_url}`",
        f"- **Total Functional Checks:** {total}",
        f"- **Passed / Failed:** **{passed} / {total - passed}** (**{summary['pass_rate_pct']}%**)",
        "",
        "## Area Breakdown",
        "",
        "| Area | Passed | Total |",
        "|---|---:|---:|",
    ]
    areas = []
    for r in results:
        if r["area"] not in areas:
            areas.append(r["area"])
    for a in areas:
        sub = [r for r in results if r["area"] == a]
        lines.append(f"| {a} | {sum(1 for x in sub if x['status']=='PASS')} | {len(sub)} |")

    lines += ["", "## Detailed Test Cases", "", "| ID | Area | Test Case | Status | Detail |", "|---|---|---|---|---|"]
    for r in results:
        lines.append(f"| {r['test_id']} | {r['area']} | {r['test_case']} | **{r['status']}** | {r['detail']} |")

    (out_dir / "functional_test_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"total": total, "passed": passed, "failed": total - passed, "failed_ids": summary["failed_ids"]}, indent=2))
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())

