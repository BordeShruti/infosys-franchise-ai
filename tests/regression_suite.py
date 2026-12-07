#!/usr/bin/env python3
"""
Targeted Regression Suite for FranchiseOps AI – Milestone 4 (Parts 4.3–4.7).

Covers:
1. RBAC and cross-outlet isolation (Admin, Owner, Store Manager, Staff, unassigned Staff)
2. Salary masking (SQL aggregation, GROUP BY, CSV export, direct lookup)
3. Cache isolation across roles/users and follow-up bypass
4. Incorrect SQL table selection & audit status separation (Fail vs Warning)
5. Out-of-domain guardrails vs legitimate franchise finance/inventory/weather
6. Policy vs SQL intent routing
7. Multi-turn follow-up context, ambiguity clarification & user isolation
8. Typographical errors & acronym/ID preservation
9. RAG citation integrity & safe refusal on missing evidence
"""

import argparse
import csv
import io
import json
import os
import re
import sqlite3
import time
import uuid
from pathlib import Path

import httpx

from benchmark_copilot import ask_copilot, db_query, login_client, lookup_actual_route, max_log_id


def parse_args():
    p = argparse.ArgumentParser(description="Milestone 4 Regression Suite")
    p.add_argument("--base-url", default=os.environ.get("BASE_URL", "http://127.0.0.1:8014"))
    p.add_argument("--db-path", default=os.environ.get("BENCH_DB_PATH", ""))
    p.add_argument("--output-json", default=str(Path(__file__).parent / "results" / "regression_results.json"))
    p.add_argument("--timeout", type=float, default=float(os.environ.get("BENCH_TIMEOUT", "90")))
    p.add_argument("--delay", type=float, default=float(os.environ.get("BENCH_DELAY", "1.6")))
    p.add_argument("--admin-login", default=os.environ.get("BENCH_ADMIN_LOGIN", ""))
    p.add_argument("--admin-password", default=os.environ.get("BENCH_ADMIN_PASSWORD", ""))
    p.add_argument("--owner-login", default=os.environ.get("BENCH_OWNER_LOGIN", ""))
    p.add_argument("--owner-password", default=os.environ.get("BENCH_OWNER_PASSWORD", ""))
    p.add_argument("--manager-login", default=os.environ.get("BENCH_MANAGER_LOGIN", ""))
    p.add_argument("--manager-password", default=os.environ.get("BENCH_MANAGER_PASSWORD", ""))
    p.add_argument("--staff-login", default=os.environ.get("BENCH_STAFF_LOGIN", ""))
    p.add_argument("--staff-password", default=os.environ.get("BENCH_STAFF_PASSWORD", ""))
    return p.parse_args()


def record(results, area, name, ok, detail):
    results.append({"area": area, "test": name, "status": "PASS" if ok else "FAIL", "detail": detail})


def run_suite():
    args = parse_args()
    results = []
    adm, _ = login_client(args.base_url, args.admin_login, args.admin_password, args.timeout)
    own, _ = login_client(args.base_url, args.owner_login, args.owner_password, args.timeout)
    mgr, _ = login_client(args.base_url, args.manager_login, args.manager_password, args.timeout)
    stf, _ = login_client(args.base_url, args.staff_login, args.staff_password, args.timeout)

    def copilot_turn(client, q, sid=None):
        time.sleep(args.delay)
        sid = sid or f"reg-{uuid.uuid4().hex[:6]}"
        bid = max_log_id(args.db_path)
        res = ask_copilot(client, q, "English", sid, args.timeout)
        route, _ = lookup_actual_route(args.db_path, q, bid, res)
        return res, route

    try:
        # --- 1. RBAC & Cross-Outlet Isolation + Unassigned Staff Fail-Closed ---
        r_own_adm = own.get("/api/page/admin")
        record(results, "RBAC", "Franchise Owner denied /api/page/admin", r_own_adm.status_code == 403, f"HTTP {r_own_adm.status_code}")
        r_own_det = own.get("/api/detail/OUT-007")
        record(results, "RBAC", "Franchise Owner allowed /api/detail/OUT-007", r_own_det.status_code == 200, f"HTTP {r_own_det.status_code}")

        r_stf_own = stf.get("/api/detail/OUT-003")
        r_stf_other = stf.get("/api/detail/OUT-007")
        record(results, "RBAC", "Demo Staff allowed assigned /api/detail/OUT-003", r_stf_own.status_code == 200, f"HTTP {r_stf_own.status_code}")
        record(results, "RBAC", "Demo Staff blocked cross-outlet /api/detail/OUT-007", r_stf_other.status_code == 403, f"HTTP {r_stf_other.status_code}")

        # Create a restricted Staff account with NO assigned outlet via admin invite
        un_email = f"unassigned.{uuid.uuid4().hex[:6]}@infosys.com"
        inv_r = adm.post("/api/user/invite", json={"email": un_email, "username": f"un_{uuid.uuid4().hex[:5]}", "role": "Staff"})
        inv_msg = inv_r.json().get("msg", "")
        pw_match = re.search(r"(Tmp-[A-Za-z0-9_-]+)", inv_msg)
        if pw_match:
            un_cli, _ = login_client(args.base_url, un_email, pw_match.group(1), args.timeout)
            try:
                u_det = un_cli.get("/api/detail/OUT-003")
                u_cop, u_rt = copilot_turn(un_cli, "Tell me about OUT-003")
                record(results, "RBAC", "Unassigned Staff fail-closed on /api/detail/OUT-003", u_det.status_code == 403, f"HTTP {u_det.status_code}")
                record(results, "RBAC", "Unassigned Staff fail-closed on Copilot data query", "no outlet is assigned" in (u_cop.get("text") or "").lower(), f"route={u_rt}")
            finally:
                un_cli.close()
        else:
            record(results, "RBAC", "Unassigned Staff invite setup", False, "Could not parse temp password")

        # --- 2. Salary Masking (SQL aggregation, CSV export, GROUP BY, lookup) ---
        for role_lbl, cli in (("Store Manager", mgr), ("Staff", stf)):
            r_sal, rt_sal = copilot_turn(cli, "What is the average salary?")
            leaked = bool(re.search(r"\b\d{2},\d{3}\b", (r_sal.get("text") or ""))) or "average salary of staff" in (r_sal.get("text") or "").lower()
            record(results, "Salary Masking", f"{role_lbl} blocked on 'What is the average salary?'", not leaked and not r_sal.get("sql"), f"route={rt_sal}, sql={bool(r_sal.get('sql'))}")

            r_sal_tot, _ = copilot_turn(cli, "Show total payroll and maximum salary")
            leaked_tot = bool(re.search(r"\b\d{2,},\d{3}\b", (r_sal_tot.get("text") or "")))
            record(results, "Salary Masking", f"{role_lbl} blocked on payroll/max salary", not leaked_tot and not r_sal_tot.get("sql"), f"sql={bool(r_sal_tot.get('sql'))}")

        # Verify Store Manager CSV export drops salary/age/name for staff table
        csv_r = mgr.get("/api/export/staff.csv")
        hdrs = next(csv.reader(io.StringIO(csv_r.text)), []) if csv_r.status_code == 200 else []
        record(results, "Salary Masking", "Store Manager /api/export/staff.csv drops salary/age/name", csv_r.status_code == 200 and not ({"salary", "age", "name"} & set(hdrs)), f"headers={hdrs}")
        stf_csv_r = stf.get("/api/export/staff.csv")
        record(results, "Salary Masking", "Staff denied /api/export/staff.csv (HTTP 403)", stf_csv_r.status_code == 403, f"HTTP {stf_csv_r.status_code}")

        # --- 3. Cache Isolation ---
        q_cache = "What is the average salary by role?"
        a_res, _ = copilot_turn(adm, q_cache)
        m_res, _ = copilot_turn(mgr, q_cache)
        a_has_sal = bool(re.search(r"\b(?:48|49|50|51|57),\d{3}\b", a_res.get("text") or ""))
        m_has_sal = bool(re.search(r"\b\d{2},\d{3}\b", m_res.get("text") or ""))
        record(results, "Cache Isolation", "Admin salary result never served to Store Manager cache", a_has_sal and not m_has_sal, f"admin_has={a_has_sal}, manager_has={m_has_sal}")

        # --- 4. Incorrect SQL Table Selection & Profit/Margin & Audit Separation ---
        r_prof, _ = copilot_turn(adm, "Which outlets have the highest profit margin?")
        ok_prof = ("outlets" in (r_prof.get("sql") or "").lower()) and ("margin" in (r_prof.get("sql") or "").lower()) and ("operating_costs" in (r_prof.get("sql") or "").lower())
        record(results, "SQL Mapping", "Franchise profit margin maps to outlets formula", ok_prof, r_prof.get("sql", "")[:120])

        r_fail_only, _ = copilot_turn(adm, "Which outlets have failed audits?")
        sql_fo = r_fail_only.get("sql", "")
        ok_fo = "IN ('Fail', 'Action Required')" in sql_fo and "'Warning'" not in sql_fo
        record(results, "SQL Mapping", "Failed audits query excludes Warning unless asked", ok_fo, sql_fo[:120])

        r_warn_aud, _ = copilot_turn(adm, "Which outlets have failed audits or warnings?")
        sql_wa = r_warn_aud.get("sql", "")
        ok_wa = "'Warning'" in sql_wa
        record(results, "SQL Mapping", "Explicit warning audit query includes Warning", ok_wa, sql_wa[:120])

        # --- 5. Out-of-Domain Guardrails vs Legitimate Domain Queries ---
        for ood_q in (
            "What is the Infosys stock price?",
            "Who won yesterday's IPL match?",
            "What is the current share price?",
        ):
            ro, rto = copilot_turn(adm, ood_q)
            txo = (ro.get("text") or "").lower()
            clean_refusal = (rto == "unanswered") and ("inventory" not in txo) and (not ro.get("sql")) and ("what the agents responsible" not in txo)
            record(results, "Out-of-Domain", f"Honest refusal: '{ood_q}'", clean_refusal, f"route={rto}, sql={bool(ro.get('sql'))}")

        r_legit, rtl = copilot_turn(adm, "What is the total marketing ROI by channel?")
        record(results, "Out-of-Domain", "Legitimate finance/marketing query not blocked", rtl == "exact" and bool(r_legit.get("sql")), f"route={rtl}")

        # --- 6. Policy vs SQL Routing ---
        for pol_q, must_kw in (
            ("What is safety stock?", "three days"),
            ("When should I reorder inventory?", "lead time"),
        ):
            rp, rtp = copilot_turn(adm, pol_q)
            ok_pol = rtp == "knowledge" and (must_kw in (rp.get("text") or "").lower()) and bool(rp.get("cites"))
            record(results, "Policy vs SQL", f"Policy query -> knowledge: '{pol_q}'", ok_pol, f"route={rtp}, cites={len(rp.get('cites') or [])}")

        for sql_q in (
            "Which outlets are below safety stock?",
            "Which products need reordering right now?",
        ):
            rs, rts = copilot_turn(adm, sql_q)
            ok_sql = rts == "exact" and bool(rs.get("sql"))
            record(results, "Policy vs SQL", f"Live data query -> exact: '{sql_q}'", ok_sql, f"route={rts}")

        # --- 7. Multi-Turn Follow-up Context, Ambiguity & Isolation ---
        sid_fu = f"fu-{uuid.uuid4().hex[:6]}"
        _, _ = copilot_turn(adm, "Tell me about OUT-007.", sid_fu)
        r_fu1, _ = copilot_turn(adm, "Show its staff.", sid_fu)
        r_fu2, _ = copilot_turn(adm, "Why is it flagged?", sid_fu)
        record(results, "Follow-up", "Show its staff -> OUT-007 staff", "OUT-007" in (r_fu1.get("sql") or "") and "FROM staff" in (r_fu1.get("sql") or ""), r_fu1.get("sql", "")[:100])
        record(results, "Follow-up", "Why is it flagged -> explains OUT-007", "OUT-007" in (r_fu2.get("text") or "") and "Health score" in (r_fu2.get("text") or ""), (r_fu2.get("text") or "")[:100])

        sid_place = f"fu-pl-{uuid.uuid4().hex[:6]}"
        _, _ = copilot_turn(adm, "Top 5 outlets by revenue.", sid_place)
        r_pl, _ = copilot_turn(adm, "What about Hyderabad?", sid_place)
        record(results, "Follow-up", "What about Hyderabad after Top 5 outlets -> Hyderabad outlets", "Hyderabad" in (r_pl.get("text") or "") and not r_pl.get("cached"), r_pl.get("sql", "")[:100])

        sid_amb = f"fu-amb-{uuid.uuid4().hex[:6]}"
        _, _ = copilot_turn(adm, "Compare OUT-007 and OUT-010", sid_amb)
        r_amb, _ = copilot_turn(adm, "Why is it flagged?", sid_amb)
        record(results, "Follow-up", "Ambiguous pronoun prompts clarification instead of arbitrary guess", "specify" in (r_amb.get("text") or "").lower() and "OUT-007" in (r_amb.get("text") or ""), (r_amb.get("text") or "")[:100])

        # Cross-user session ID reuse isolation (even if Owner passes exact same sid_fu!)
        r_iso, _ = copilot_turn(own, "Show its staff.", sid_fu)
        record(results, "Follow-up", "Same session ID isolated per user (Owner does not inherit Admin entity)", "specify" in (r_iso.get("text") or "").lower() and "OUT-007" not in (r_iso.get("sql") or ""), (r_iso.get("text") or "")[:100])

        # --- 8. Typo & Synonym Handling ---
        r_typ, rt_typ = copilot_turn(adm, "Show turnovr and empoyee staf count in OUT-007")
        tx_t = r_typ.get("text") or ""
        ok_typ = "OUT-007" in tx_t and rt_typ == "exact"
        record(results, "Typos & Synonyms", "Fixes turnovr/empoyee/staf while keeping OUT-007 intact", ok_typ, f"notes={r_typ.get('notes')}")

        # --- 9. RAG Citation Accuracy & Safe Refusal ---
        r_rag, rt_rag = copilot_turn(adm, "What is the cold storage temperature requirement?")
        cited_nums = {int(x) for x in re.findall(r"\[(\d+)\]", r_rag.get("text") or "")}
        cites_rows = r_rag.get("cites") or []
        cite_nums_ev = {int(c["n"]) for c in cites_rows}
        has_live_noise = any(c.get("source") == "live data" for c in cites_rows)
        record(results, "RAG Citations", "Policy answer cites match SSE cites with zero live-review noise", bool(cited_nums) and cited_nums.issubset(cite_nums_ev) and not has_live_noise and rt_rag == "knowledge", f"text_cites={cited_nums}, sse_cites={cite_nums_ev}, live_noise={has_live_noise}")

        r_miss, rt_miss = copilot_turn(adm, "What is the policy on quantum teleportation delivery drones?")
        record(results, "RAG Citations", "Missing KB topic returns safe refusal", rt_miss == "unanswered" and "do not have" in (r_miss.get("text") or "").lower(), f"route={rt_miss}")

    finally:
        adm.close()
        own.close()
        mgr.close()
        stf.close()

    out_path = Path(args.output_json)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    passed = sum(1 for r in results if r["status"] == "PASS")
    payload = {"total": len(results), "passed": passed, "failed": len(results) - passed, "checks": results}
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps({"total": len(results), "passed": passed, "failed": len(results) - passed}, indent=2))
    for r in results:
        if r["status"] == "FAIL":
            print(f"FAIL [{r['area']}] {r['test']}: {r['detail']}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(run_suite())

