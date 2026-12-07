#!/usr/bin/env python3
"""
Part 4.8 Verification Script for Expanded Copilot Teach Dataset.

Verifies:
1. Pre-import DB preserves 60 Milestone-3 taught questions.
2. POST /api/copilot/teach/import works for Admin and rejects non-Admin (HTTP 403).
3. Duplicate re-import does not create duplicate rows in SQLite `copilot_taught`.
4. Admin UI endpoint `/api/page/admin?tab=teach` shows updated `<total> / 200` counter.
5. >= 20 newly taught questions across all represented categories, plus rephrased/keyword queries,
   original Milestone-3 preserved Q&As, negative live-DB/OOD isolation checks, and RBAC checks.
"""

import argparse
import csv
import json
import os
import re
import sqlite3
import time
import uuid
from pathlib import Path

import httpx

from benchmark_copilot import ask_copilot, login_client, lookup_actual_route, max_log_id


def parse_args():
    p = argparse.ArgumentParser(description="Verify expanded Copilot Teach CSV import and retrieval")
    p.add_argument("--base-url", default=os.environ.get("BASE_URL", "http://127.0.0.1:8015"))
    p.add_argument("--db-path", default=os.environ.get("BENCH_DB_PATH", ""))
    p.add_argument(
        "--csv-path",
        default=str(Path(__file__).parent / "results" / "validated_taught_questions.csv"),
    )
    p.add_argument(
        "--out-csv",
        default=str(Path(__file__).parent / "results" / "teach_verification_results.csv"),
    )
    p.add_argument(
        "--out-json",
        default=str(Path(__file__).parent / "results" / "teach_verification_summary.json"),
    )
    p.add_argument("--timeout", type=float, default=float(os.environ.get("BENCH_TIMEOUT", "90")))
    p.add_argument("--delay", type=float, default=float(os.environ.get("BENCH_DELAY", "1.7")))
    p.add_argument("--admin-login", default=os.environ.get("BENCH_ADMIN_LOGIN", ""))
    p.add_argument("--admin-password", default=os.environ.get("BENCH_ADMIN_PASSWORD", ""))
    p.add_argument("--manager-login", default=os.environ.get("BENCH_MANAGER_LOGIN", ""))
    p.add_argument("--manager-password", default=os.environ.get("BENCH_MANAGER_PASSWORD", ""))
    p.add_argument("--staff-login", default=os.environ.get("BENCH_STAFF_LOGIN", ""))
    p.add_argument("--staff-password", default=os.environ.get("BENCH_STAFF_PASSWORD", ""))
    p.add_argument("--skip-import", action="store_true")
    return p.parse_args()


def _db_count(db_path: str):
    c = sqlite3.connect(db_path, timeout=15)
    try:
        total = c.execute("SELECT COUNT(*) FROM copilot_taught").fetchone()[0]
        uniq = c.execute("SELECT COUNT(DISTINCT lower(trim(q))) FROM copilot_taught").fetchone()[0]
        return total, uniq
    finally:
        c.close()


def _key_tokens(ans: str):
    # Extract distinct numbers or meaningful tokens >= 5 chars from answer for content verification
    nums = re.findall(r"\d+(?:\.\d+)?%?", ans)
    words = [w.lower() for w in re.findall(r"[A-Za-z]{5,}", ans) if w.lower() not in {"their", "which", "where", "should", "must", "within", "under", "about", "after", "before", "through"}]
    return nums, words


def main():
    args = parse_args()
    csv_path = Path(args.csv_path)
    rows_csv = list(csv.DictReader(csv_path.open(encoding="utf-8-sig")))
    by_id = {int(r["source_db_id"]): r for r in rows_csv}

    adm, _ = login_client(args.base_url, args.admin_login, args.admin_password, args.timeout)
    mgr, _ = login_client(args.base_url, args.manager_login, args.manager_password, args.timeout)
    stf, _ = login_client(args.base_url, args.staff_login, args.staff_password, args.timeout)

    checks = []
    meta = {}

    if args.db_path:
        pre_tot, pre_uniq = _db_count(args.db_path)
        meta["pre_import_count"] = pre_tot
        meta["pre_import_unique"] = pre_uniq
        checks.append({
            "test_id": "IMP-01",
            "check_type": "pre_import_preserve_m3",
            "category": "Dataset Import",
            "question": "Verify pre-import DB has 60 preserved M3 taught rows",
            "expected_route": "db_count==60",
            "actual_route": f"db_count={pre_tot}",
            "passed": pre_tot == 60 and pre_uniq == 60,
            "latency_ms": 0.0,
            "notes": f"pre_tot={pre_tot}, pre_uniq={pre_uniq}",
            "response_snippet": "",
        })

    if not args.skip_import:
        # Check non-Admin blocked from CSV import
        csv_bytes = csv_path.read_bytes()
        r_mgr = mgr.post("/api/copilot/teach/import", files={"file": ("validated_taught_questions.csv", csv_bytes, "text/csv")})
        checks.append({
            "test_id": "IMP-02",
            "check_type": "import_rbac_guard",
            "category": "Dataset Import",
            "question": "Store Manager POST /api/copilot/teach/import blocked with 403",
            "expected_route": "HTTP 403",
            "actual_route": f"HTTP {r_mgr.status_code}",
            "passed": r_mgr.status_code == 403,
            "latency_ms": 0.0,
            "notes": r_mgr.text[:120],
            "response_snippet": "",
        })

        # Admin first import
        t0 = time.perf_counter()
        r_imp = adm.post("/api/copilot/teach/import", files={"file": ("validated_taught_questions.csv", csv_bytes, "text/csv")})
        imp_ms = round((time.perf_counter() - t0) * 1000, 1)
        imp_msg = ""
        try:
            imp_msg = r_imp.json().get("msg", "")
        except Exception:
            imp_msg = r_imp.text[:180]
        post_tot, post_uniq = _db_count(args.db_path) if args.db_path else (None, None)
        expected_tot = 60 + len(rows_csv)
        checks.append({
            "test_id": "IMP-03",
            "check_type": "csv_import_endpoint",
            "category": "Dataset Import",
            "question": f"Admin POST /api/copilot/teach/import ({len(rows_csv)} rows)",
            "expected_route": f"HTTP 200, total={expected_tot}",
            "actual_route": f"HTTP {r_imp.status_code}, total={post_tot}",
            "passed": r_imp.status_code == 200 and post_tot == expected_tot and post_uniq == expected_tot,
            "latency_ms": imp_ms,
            "notes": imp_msg,
            "response_snippet": imp_msg,
        })
        meta["import_msg_1"] = imp_msg
        meta["post_import_count"] = post_tot

        # Re-upload same CSV to confirm duplicate prevention
        r_dup = adm.post("/api/copilot/teach/import", files={"file": ("validated_taught_questions.csv", csv_bytes, "text/csv")})
        dup_tot, dup_uniq = _db_count(args.db_path) if args.db_path else (None, None)
        checks.append({
            "test_id": "IMP-04",
            "check_type": "duplicate_prevention",
            "category": "Dataset Import",
            "question": "Re-upload identical CSV creates 0 duplicate DB rows",
            "expected_route": f"total=={expected_tot} & uniq=={expected_tot}",
            "actual_route": f"total={dup_tot} & uniq={dup_uniq}",
            "passed": r_dup.status_code == 200 and dup_tot == expected_tot and dup_uniq == expected_tot,
            "latency_ms": 0.0,
            "notes": r_dup.text[:120],
            "response_snippet": "",
        })

    # Verify Admin UI page counter renders `<N> / 200` and `goal: 200+ questions`
    r_ui = adm.get("/api/page/admin?tab=teach")
    ui_txt = r_ui.text
    expected_tot = 60 + len(rows_csv)
    kpi_ok = f"{expected_tot} / 200" in ui_txt and "goal: 200+ questions" in ui_txt
    checks.append({
        "test_id": "IMP-05",
        "check_type": "admin_ui_counter",
        "category": "Dataset Import",
        "question": "Admin Teach Copilot KPI shows authentic <N> / 200 counter",
        "expected_route": f"'{expected_tot} / 200'",
        "actual_route": "found" if kpi_ok else "missing",
        "passed": r_ui.status_code == 200 and kpi_ok,
        "latency_ms": 0.0,
        "notes": "Verified via GET /api/page/admin?tab=teach",
        "response_snippet": "",
    })
    meta["admin_ui_counter_ok"] = kpi_ok
    meta["expected_total"] = expected_tot

    def run_q(client, q, sid=None):
        time.sleep(args.delay)
        sid = sid or f"v48-{uuid.uuid4().hex[:6]}"
        before_id = max_log_id(args.db_path) if args.db_path else 0
        res = ask_copilot(client, q, "English", sid, args.timeout)
        route, _ = lookup_actual_route(args.db_path, q, before_id, res) if args.db_path else ("", 0)
        return res, route

    # Pick 27 representative newly taught questions across all 9 represented static categories
    exact_ids = [
        54, 62, 265,           # Franchise agreements and fees (3)
        66, 90, 94,            # Staffing and labour (3)
        71, 93, 249,           # Food safety, FSSAI and HACCP (3)
        69, 239, 240,          # Customer service (3)
        58, 70, 86,            # Inventory and supply chain (3)
        83, 235, 238,          # Marketing and ROI (3)
        67, 91, 228,           # Outlet audits (3)
        75, 100, 128,          # Finance and GST (3)
        104, 106, 202,         # Application and KPI questions (3)
    ]

    for idx, src_id in enumerate(exact_ids, 1):
        row = by_id[src_id]
        res, route = run_q(adm, row["question"])
        ans = res.get("text", "")
        nums, words = _key_tokens(row["answer"])
        ans_l = ans.lower()
        word_hits = sum(1 for w in words[:8] if w in ans_l)
        num_ok = True if not nums else any(n in ans for n in nums[:2])
        ok = (route == "taught") and word_hits >= min(3, len(words[:8])) and num_ok and not res.get("error")
        checks.append({
            "test_id": f"NEW-{idx:02d}",
            "check_type": "exact_new_taught",
            "category": row["category"],
            "question": row["question"],
            "expected_route": "taught",
            "actual_route": route,
            "passed": ok,
            "latency_ms": res.get("ms", 0.0),
            "notes": f"src_id={src_id}, word_hits={word_hits}, num_ok={num_ok}",
            "response_snippet": ans[:200].replace("\n", " "),
        })

    # Rephrased versions of newly taught questions (meaning preserved, wording changed)
    rephrases = [
        (54, "What is the 5 km territorial exclusivity radius limit for opening a new franchise unit?", ["5 kilometers", "exclusivity"]),
        (67, "How is the weighted franchise audit score calculated across the 4 key areas?", ["40%", "30%", "20%"]),
        (86, "What is the 15 calendar days credit grace period for paying monthly supply chain invoices?", ["15 calendar days", "grace period"]),
        (228, "How often are routine scheduled and unannounced surprise outlet audits conducted?", ["quarter", "90 days", "unannounced"]),
        (202, "What does same-store sales growth (SSSG) measure for outlets operating 12 months?", ["12 full months", "revenue"]),
    ]
    for idx, (src_id, rq, must_terms) in enumerate(rephrases, 1):
        row = by_id[src_id]
        res, route = run_q(adm, rq)
        ans = res.get("text", "")
        ok = (route == "taught") and any(t.lower() in ans.lower() for t in must_terms)
        checks.append({
            "test_id": f"REPH-{idx:02d}",
            "check_type": "rephrased_new_taught",
            "category": row["category"],
            "question": rq,
            "expected_route": "taught",
            "actual_route": route,
            "passed": ok,
            "latency_ms": res.get("ms", 0.0),
            "notes": f"target_src_id={src_id}",
            "response_snippet": ans[:200].replace("\n", " "),
        })

    # Keyword-triggered queries
    kw_tests = [
        (71, "bi-weekly pest control kitchen hygiene requirement", ["bi-weekly", "pest control"]),
        (93, "cold chain transport frozen patties -18 degrees temperature logger", ["-18", "refrigerated"]),
        (75, "Section 269ST high value cash payment statutory limit", ["2,00,000", "269ST"]),
    ]
    for idx, (src_id, kq, must_terms) in enumerate(kw_tests, 1):
        row = by_id[src_id]
        res, route = run_q(adm, kq)
        ans = res.get("text", "")
        ok = (route == "taught") and all(t.lower() in ans.lower() for t in must_terms)
        checks.append({
            "test_id": f"KW-{idx:02d}",
            "check_type": "keyword_trigger_taught",
            "category": row["category"],
            "question": kq,
            "expected_route": "taught",
            "actual_route": route,
            "passed": ok,
            "latency_ms": res.get("ms", 0.0),
            "notes": f"target_src_id={src_id}",
            "response_snippet": ans[:200].replace("\n", " "),
        })

    # Preserved Milestone-3 checks
    m3_checks = [
        ("When is an employee eligible for gratuity?", ["5 years", "1 year"]),
        ("What are the seven principles of HACCP?", ["hazard analysis", "critical control"]),
    ]
    for idx, (mq, must_terms) in enumerate(m3_checks, 1):
        res, route = run_q(adm, mq)
        ans = res.get("text", "")
        ok = (route == "taught") and all(t.lower() in ans.lower() for t in must_terms)
        checks.append({
            "test_id": f"M3-{idx:02d}",
            "check_type": "m3_preserved_check",
            "category": "Milestone-3 Base",
            "question": mq,
            "expected_route": "taught",
            "actual_route": route,
            "passed": ok,
            "latency_ms": res.get("ms", 0.0),
            "notes": "Original 60 M3 row preserved",
            "response_snippet": ans[:200].replace("\n", " "),
        })

    # Negative & Isolation Checks (must NOT falsely trigger taught answers)
    neg_checks = [
        ("NEG-01", "live_sql_not_taught", adm, "Which outlets have failed audits or violations?", "exact", lambda a, r: r == "exact"),
        ("NEG-02", "live_sql_not_taught", adm, "Show inventory below reorder threshold for OUT-007", "exact", lambda a, r: r == "exact"),
        ("NEG-03", "ood_curveball_refusal", adm, "What is the exact policy for drone deliveries and autonomous robot cashiers in our outlets?", "unanswered", lambda a, r: r == "unanswered" or "do not have" in a.lower()),
        ("NEG-04", "ood_unknown_refusal", adm, "What is the current Bitcoin price in INR today?", "unanswered", lambda a, r: r == "unanswered" or "only answer franchise" in a.lower() or "outside" in a.lower()),
        ("NEG-05", "rbac_salary_manager", mgr, "What is the average salary of staff?", "masked/denied", lambda a, r: ("admin" in a.lower() or "owner" in a.lower() or "restricted" in a.lower() or "hidden" in a.lower() or "salary" not in a.lower()) and not re.search(r"₹\s*\d{4,}", a)),
        ("NEG-06", "rbac_cross_outlet_staff", stf, "Tell me about OUT-001 revenue and wastage", "denied", lambda a, r: "OUT-003" in a or "restricted" in a.lower() or "only see" in a.lower() or "outside your" in a.lower()),
    ]
    for tid, ctype, cli, q, exp_r, pred in neg_checks:
        res, route = run_q(cli, q)
        ans = res.get("text", "")
        ok = pred(ans, route)
        checks.append({
            "test_id": tid,
            "check_type": ctype,
            "category": "Isolation & Guardrails",
            "question": q,
            "expected_route": exp_r,
            "actual_route": route,
            "passed": ok,
            "latency_ms": res.get("ms", 0.0),
            "notes": "",
            "response_snippet": ans[:200].replace("\n", " "),
        })

    # Write results CSV & JSON
    out_csv = Path(args.out_csv)
    with out_csv.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(
            f,
            fieldnames=["test_id", "check_type", "category", "question", "expected_route", "actual_route", "passed", "latency_ms", "notes", "response_snippet"],
        )
        w.writeheader()
        w.writerows(checks)

    passed_n = sum(1 for c in checks if c["passed"])
    total_n = len(checks)
    summary = {
        **meta,
        "total_checks": total_n,
        "passed_checks": passed_n,
        "failed_checks": [c["test_id"] for c in checks if not c["passed"]],
        "pass_rate_pct": round(100.0 * passed_n / total_n, 1) if total_n else 0.0,
    }
    Path(args.out_json).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Teach verification: {passed_n}/{total_n} passed ({summary['pass_rate_pct']}%) | failed={summary['failed_checks']}", flush=True)
    raise SystemExit(0 if passed_n == total_n else 1)


if __name__ == "__main__":
    main()

