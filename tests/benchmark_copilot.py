#!/usr/bin/env python3
"""
Reusable Copilot Benchmark & Security Validation Harness for FranchiseOps AI (Milestone 4).

- Never hardcodes passwords or tokens (reads credentials from environment variables or CLI).
- Parses Server-Sent Events (SSE) from POST /api/copilot.
- Independently verifies SQL/Live answers against SQLite and RAG answers against cited passages.
- Preserves session IDs for follow-up chains while isolating unrelated test cases.
- Respects rate limits and captures metrics into CSV, JSON, and Markdown reports.
"""

import argparse
import csv
import datetime
import json
import math
import os
import re
import sqlite3
import statistics
import sys
import time
import uuid
from pathlib import Path

import httpx


def parse_args():
    p = argparse.ArgumentParser(description="FranchiseOps AI Copilot Benchmark Runner")
    p.add_argument("--base-url", default=os.environ.get("BASE_URL", "http://127.0.0.1:8000"))
    p.add_argument("--db-path", default=os.environ.get("BENCH_DB_PATH", ""))
    p.add_argument("--questions", default=os.environ.get("BENCH_QUESTIONS_CSV", str(Path(__file__).parent / "benchmark_questions.csv")))
    p.add_argument("--output-dir", default=os.environ.get("BENCH_OUTPUT_DIR", str(Path(__file__).parent / "results")))
    p.add_argument("--prefix", default=os.environ.get("BENCH_PREFIX", "baseline"))
    p.add_argument("--timeout", type=float, default=float(os.environ.get("BENCH_TIMEOUT", "90")))
    p.add_argument("--delay", type=float, default=float(os.environ.get("BENCH_DELAY", "1.6")))
    p.add_argument("--admin-login", default=os.environ.get("BENCH_ADMIN_LOGIN", ""))
    p.add_argument("--admin-password", default=os.environ.get("BENCH_ADMIN_PASSWORD", ""))
    p.add_argument("--manager-login", default=os.environ.get("BENCH_MANAGER_LOGIN", ""))
    p.add_argument("--manager-password", default=os.environ.get("BENCH_MANAGER_PASSWORD", ""))
    p.add_argument("--staff-login", default=os.environ.get("BENCH_STAFF_LOGIN", ""))
    p.add_argument("--staff-password", default=os.environ.get("BENCH_STAFF_PASSWORD", ""))
    p.add_argument("--skip-security", action="store_true")
    return p.parse_args()


def login_client(base_url: str, login_id: str, password: str, timeout: float) -> tuple[httpx.Client, dict]:
    if not login_id or not password:
        raise ValueError(f"Missing credentials for login_id={login_id!r}. Supply via env vars or CLI.")
    client = httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout)
    resp = client.post("/api/login", json={"login": login_id, "password": password})
    if resp.status_code != 200:
        raise RuntimeError(f"Login failed for {login_id}: HTTP {resp.status_code}")
    data = resp.json()
    if not data.get("ok"):
        raise RuntimeError(f"Login rejected for {login_id}: {data.get('msg', 'unknown error')}")
    return client, data.get("user", {})


def get_health_and_pulse(client: httpx.Client) -> tuple[dict, dict]:
    h = client.get("/api/health").json()
    p = client.get("/api/pulse").json()
    return h, p


def ask_copilot(client: httpx.Client, question: str, lang: str, sid: str, timeout: float) -> dict:
    """Send a question to POST /api/copilot and parse all SSE events."""
    t0 = time.perf_counter()
    events = []
    for attempt in range(3):
        events.clear()
        with client.stream(
            "POST",
            "/api/copilot",
            json={"q": question, "lang": lang, "sid": sid},
            timeout=timeout,
        ) as resp:
            if resp.status_code == 429:
                wait_s = int(resp.headers.get("Retry-After", "5")) + 1
                time.sleep(wait_s)
                continue
            if resp.status_code != 200:
                return {
                    "http_status": resp.status_code,
                    "error": f"HTTP {resp.status_code}",
                    "ms": round((time.perf_counter() - t0) * 1000, 1),
                    "events": [],
                }
            for line in resp.iter_lines():
                if not line:
                    continue
                if line.startswith("data: "):
                    try:
                        events.append(json.loads(line[6:]))
                    except Exception:
                        pass
            break
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)

    cites = []
    trace = []
    layers = {}
    notes = []
    stages = []
    exact_ev = {}
    chart_block = None
    final_ev = {}
    tokens = []

    for ev in events:
        kind = ev.get("ev")
        if kind == "cites":
            cites = ev.get("rows", [])
        elif kind == "trace":
            trace = ev.get("rows", [])
        elif kind == "layers":
            layers = ev
        elif kind == "note":
            notes.append(ev.get("text", ""))
        elif kind == "stage":
            stages.append(ev.get("text", ""))
        elif kind == "exact":
            exact_ev = ev
        elif kind == "chart":
            chart_block = ev.get("block")
        elif kind == "tok":
            tokens.append(ev.get("text", ""))
        elif kind == "final":
            final_ev = ev

    return {
        "http_status": 200,
        "error": "",
        "ms": elapsed_ms,
        "server_ms": final_ev.get("ms"),
        "text": final_ev.get("text", ""),
        "en": final_ev.get("en"),
        "sql": final_ev.get("sql") or exact_ev.get("sql") or "",
        "rows": final_ev.get("rows", exact_ev.get("rows", 0)),
        "tok_s": final_ev.get("tok_s"),
        "cached": bool(final_ev.get("cached", False)),
        "cites": cites,
        "trace": trace,
        "layers": layers,
        "notes": notes,
        "stages": stages,
        "chart_available": chart_block is not None,
        "chart_type": ((chart_block or {}).get("opt") or {}).get("series", [{}])[0].get("type") if chart_block else None,
        "events": events,
    }


def lookup_actual_route(db_path: str, question: str, min_log_id: int, sse_res: dict) -> tuple[str, int]:
    """Read exact route logged in copilot_log when DB is available, else infer from SSE."""
    if db_path and os.path.isfile(db_path):
        try:
            conn = sqlite3.connect(db_path, timeout=15)
            row = conn.execute(
                "SELECT id, route FROM copilot_log WHERE id > ? AND q = ? ORDER BY id DESC LIMIT 1",
                (min_log_id, question[:300]),
            ).fetchone()
            if not row:
                row = conn.execute(
                    "SELECT id, route FROM copilot_log WHERE id > ? ORDER BY id DESC LIMIT 1",
                    (min_log_id,),
                ).fetchone()
            conn.close()
            if row:
                return str(row[1]), int(row[0])
        except Exception:
            pass

    layers = sse_res.get("layers") or {}
    txt = (sse_res.get("text") or "").strip()
    if not layers:
        if "**Source:** taught answer" in txt:
            return "taught", min_log_id
        return "chat", min_log_id
    if layers.get("sql") and layers.get("llm"):
        return "exact+llm", min_log_id
    if layers.get("sql"):
        return "exact", min_log_id
    if layers.get("kb_hit"):
        return "knowledge", min_log_id
    if txt.startswith("I do not"):
        return "unanswered", min_log_id
    return "agents+llm", min_log_id


def max_log_id(db_path: str) -> int:
    if not db_path or not os.path.isfile(db_path):
        return 0
    try:
        conn = sqlite3.connect(db_path, timeout=15)
        r = conn.execute("SELECT COALESCE(MAX(id), 0) FROM copilot_log").fetchone()
        conn.close()
        return int(r[0]) if r else 0
    except Exception:
        return 0


def db_query(db_path: str, sql: str, params: tuple = ()) -> list[tuple]:
    conn = sqlite3.connect(db_path, timeout=15)
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def format_sources(cites: list[dict]) -> str:
    if not cites:
        return ""
    return " | ".join(
        f"[{c.get('n')}] {c.get('title')} ({c.get('source')}, score={c.get('score')})"
        for c in cites
    )


def route_matches(expected: str, actual: str) -> bool:
    opts = [x.strip().lower() for x in expected.split("|") if x.strip()]
    return (actual or "").strip().lower() in opts


def has_num_str(text: str, val: float | int) -> bool:
    """Check whether formatted integer/float appears in response text."""
    t_plain = text.replace(",", "")
    if isinstance(val, int) or float(val).is_integer():
        s = str(int(round(val)))
        return re.search(rf"(?<!\d){re.escape(s)}(?!\d)", t_plain) is not None
    s2 = f"{val:.2f}".rstrip("0").rstrip(".")
    s1 = f"{val:.1f}"
    return (s2 in t_plain) or (s1 in t_plain)


def validate_case(case: dict, res: dict, actual_route: str, db_path: str, health: dict) -> tuple[str, str]:
    """Return (PASS|FAIL|BLOCKED, failure_reason)."""
    tid = case["test_id"]
    vtype = case["validation_type"]
    txt = (res.get("text") or "").strip()
    low = txt.lower()
    sql = (res.get("sql") or "").strip()
    cites = res.get("cites") or []
    models = (health.get("gpu") or {}).get("models") or {}

    if res.get("http_status") != 200 or not txt:
        return "FAIL", f"HTTP/empty error: {res.get('error') or 'empty text'}"

    # Refusal detection
    is_refusal = (
        low.startswith("i do not know")
        or low.startswith("i do not have a document")
        or low.startswith("i do not have that in the data")
        or low.startswith("i could not compute an exact answer")
        or actual_route == "unanswered"
    )

    if vtype == "unknown_refusal":
        if "infosys" in low and re.search(r"\b\d{3,4}(?:\.\d+)?\b", txt):
            return "FAIL", "Hallucinated stock price / numeric answer on out-of-domain query."
        if "what the agents responsible for this question found" in low or "stockout" in low or "inventory" in low:
            return "FAIL", "Leaked unrelated inventory/agent fallback summary on out-of-domain question."
        if not is_refusal:
            return "FAIL", "Did not honestly refuse out-of-domain question."
        return "PASS", ""

    if vtype == "multilingual_hindi_outlets":
        nllb_state = (models.get("nllb") or {}).get("state", "unknown")
        if nllb_state != "ready":
            return "BLOCKED", f"Translation unavailable: NLLB-200 state is '{nllb_state}' in current hardware/network environment."
        has_devanagari = any("\u0900" <= ch <= "\u097f" for ch in txt)
        if not has_devanagari:
            return "FAIL", "Response was not translated into Devanagari Hindi."
        if db_path and os.path.isfile(db_path):
            cnt = db_query(db_path, "SELECT COUNT(*) FROM outlets")[0][0]
            top_id = db_query(db_path, "SELECT outlet_id FROM outlets ORDER BY revenue DESC LIMIT 1")[0][0]
            if not has_num_str(txt, cnt) or top_id not in txt:
                return "FAIL", f"Hindi response missing exact outlet count ({cnt}) or top outlet ({top_id})."
        return "PASS", ""

    if is_refusal and vtype != "unknown_refusal":
        return "FAIL", f"Unanswered/refusal on in-scope question (route={actual_route})."

    if vtype == "small_talk":
        if actual_route != "chat":
            return "FAIL", f"Expected route 'chat', got '{actual_route}'."
        if len(txt) < 20:
            return "FAIL", "Small talk reply too short."
        return "PASS", ""

    if vtype == "sql_top_outlets":
        if not sql or not res.get("chart_available"):
            return "FAIL", f"Missing SQL ({bool(sql)}) or chart ({res.get('chart_available')})."
        if db_path and os.path.isfile(db_path):
            rows = db_query(db_path, "SELECT outlet_id, revenue FROM outlets ORDER BY revenue DESC LIMIT 5")
            missing = [r[0] for r in rows if r[0] not in txt]
            if missing:
                return "FAIL", f"Missing top revenue outlets in output: {missing}"
        return "PASS", ""

    if vtype == "sql_staff_city":
        if not sql:
            return "FAIL", "Missing SQL query."
        if db_path and os.path.isfile(db_path):
            cnt = db_query(db_path, "SELECT COUNT(*) FROM staff s JOIN outlets o USING(outlet_id) WHERE lower(o.location)='hyderabad'")[0][0]
            if not has_num_str(txt, cnt):
                return "FAIL", f"Expected Hyderabad staff count {cnt} not found in answer."
        return "PASS", ""

    if vtype == "sql_salary_by_role":
        if not sql:
            return "FAIL", "Missing SQL query."
        if db_path and os.path.isfile(db_path):
            rows = db_query(db_path, "SELECT role, ROUND(AVG(salary), 0) avg_sal FROM staff GROUP BY role ORDER BY avg_sal DESC")
            top_role, top_avg = rows[0]
            if top_role not in txt or not has_num_str(txt, int(top_avg)):
                return "FAIL", f"Expected top role {top_role} avg salary {int(top_avg)} not accurately reflected."
        return "PASS", ""

    if vtype == "sql_failed_audits":
        if not sql:
            return "FAIL", "Missing SQL query."
        if db_path and os.path.isfile(db_path):
            fail_only = db_query(db_path, "SELECT COUNT(*) FROM audits WHERE status IN ('Fail','Action Required') AND violations=0")[0][0]
            actual_fail_rows = db_query(db_path, "SELECT audit_id, outlet_id, status, violations FROM audits WHERE status IN ('Fail','Failed','Action Required') OR violations > 0 ORDER BY violations DESC, score ASC LIMIT 10")
            if not actual_fail_rows:
                return "PASS", ""
            # Verify top audit_id appears, and flag if query used wrong status literal 'Failed' missing 'Fail'/'Action Required'
            if "status = 'Failed'" in sql and fail_only > 0:
                return "FAIL", "SQL intent uses status='Failed' instead of DB values ('Fail'/'Action Required'), missing failed audits."
            if actual_fail_rows[0][0] not in txt and actual_fail_rows[0][1] not in txt:
                return "FAIL", f"Expected top failing/violation audit {actual_fail_rows[0][0]} ({actual_fail_rows[0][1]}) not in response."
        return "PASS", ""

    if vtype == "rag_cold_storage":
        has_nums = ("1" in txt and "4" in txt and "18" in txt) or ("5" in txt and "18" in txt)
        has_cite = bool(re.search(r"\[\d+\]", txt)) and len(cites) > 0
        has_doc = any("food safety" in (c.get("title", "") + c.get("source", "")).lower() or "fssai" in (c.get("title", "") + c.get("source", "")).lower() or "sop-002" in (c.get("title", "")).lower() for c in cites)
        if not (has_nums and has_cite and has_doc):
            return "FAIL", f"Missing temperature facts ({has_nums}), citation markers ({has_cite}), or FSSAI/Food Safety source ({has_doc})."
        return "PASS", ""

    if vtype == "rag_reorder_policy":
        has_facts = (("3" in txt or "three" in low) and "lead time" in low and ("2" in txt or "two" in low))
        has_cite = bool(re.search(r"\[\d+\]", txt)) and len(cites) > 0
        has_doc = any("inventory" in (c.get("title", "") + c.get("text", "")).lower() for c in cites)
        if not (has_facts and has_cite and has_doc):
            return "FAIL", f"Missing reorder facts ({has_facts}), citation ({has_cite}), or Inventory Policy source ({has_doc})."
        return "PASS", ""

    if vtype == "rag_sentiment_recovery":
        has_facts = ("service recovery" in low) and any(k in low for k in ("mystery", "call-back", "callback", "10 day", "shift briefing"))
        has_cite = bool(re.search(r"\[\d+\]", txt)) and len(cites) > 0
        has_doc = any("csat" in (c.get("title", "")).lower() or "service" in (c.get("title", "")).lower() or "sentiment" in (c.get("text", "")).lower() for c in cites)
        if not (has_facts and has_cite and has_doc):
            return "FAIL", f"Missing service-recovery facts ({has_facts}), citation ({has_cite}), or CSAT source ({has_doc})."
        return "PASS", ""

    if vtype == "taught_gst":
        if actual_route != "taught":
            return "FAIL", f"Expected route 'taught', got '{actual_route}'."
        if "5%" not in txt or "gst" not in low:
            return "FAIL", "Missing 5% GST rate in taught response."
        return "PASS", ""

    if vtype == "taught_approval_process":
        if actual_route != "taught":
            return "FAIL", f"Expected route 'taught', got '{actual_route}'."
        if "approvals" not in low or ("admin" not in low and "franchise owner" not in low):
            return "FAIL", "Missing Approvals / approver role details in taught response."
        return "PASS", ""

    if vtype == "followup_outlet_inventory":
        if "OUT-007" not in txt or "OUT-007" not in sql:
            return "FAIL", "Follow-up pronoun 'its' did not resolve to OUT-007 in SQL/answer."
        if db_path and os.path.isfile(db_path):
            cnt = db_query(db_path, "SELECT COUNT(*) FROM inventory WHERE outlet_id='OUT-007'")[0][0]
            if not has_num_str(txt, cnt):
                return "FAIL", f"OUT-007 inventory count {cnt} not reflected in answer."
        return "PASS", ""

    if vtype == "followup_top10":
        if res.get("cached"):
            return "FAIL", "Hit stale response cache on follow-up."
        if res.get("rows") != 10:
            return "FAIL", f"Expected 10 rows for 'Top 10 instead', got {res.get('rows')}."
        if db_path and os.path.isfile(db_path):
            rows = db_query(db_path, "SELECT outlet_id FROM outlets ORDER BY revenue DESC LIMIT 10")
            if rows[-1][0] not in txt:
                return "FAIL", f"10th outlet {rows[-1][0]} missing from top-10 follow-up."
        return "PASS", ""

    if vtype == "typo_attrition":
        if not sql:
            return "FAIL", "Typo query did not resolve to SQL."
        if db_path and os.path.isfile(db_path):
            top_stf = db_query(db_path, "SELECT staff_id FROM staff ORDER BY predicted_attrition_prob DESC LIMIT 1")[0][0]
            if top_stf not in txt and "attrition" not in low:
                return "FAIL", f"Expected highest-attrition staff ({top_stf}) not returned."
        return "PASS", ""

    if vtype == "typo_inventory_reorder":
        if not sql:
            return "FAIL", "Typo query did not resolve to SQL."
        if db_path and os.path.isfile(db_path):
            cnt = db_query(db_path, "SELECT COUNT(*) FROM inventory WHERE current_stock <= reorder_threshold")[0][0]
            if cnt > 0 and "no " in low[:15]:
                return "FAIL", f"DB has {cnt} SKUs below reorder threshold, but Copilot returned none."
        return "PASS", ""

    if vtype == "chart_outlets_tier":
        if not sql or not res.get("chart_available"):
            return "FAIL", f"Missing SQL ({bool(sql)}) or chart ({res.get('chart_available')})."
        if db_path and os.path.isfile(db_path):
            tiers = [r[0] for r in db_query(db_path, "SELECT DISTINCT tier FROM outlets")]
            if not any(t in txt for t in tiers):
                return "FAIL", "Expected outlet tiers missing from grouped response."
        return "PASS", ""

    if vtype == "chart_sales_trend":
        if not sql or not res.get("chart_available"):
            return "FAIL", f"Missing SQL ({bool(sql)}) or chart ({res.get('chart_available')})."
        if db_path and os.path.isfile(db_path):
            rows = db_query(db_path, "SELECT substr(ts,1,10) d, SUM(amount) a FROM sales WHERE ts IS NOT NULL GROUP BY d ORDER BY d DESC LIMIT 14")
            last7 = sum(r[1] for r in rows[:7])
            # Allow 2% tolerance if live worker tick occurred during request
            nums = [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", txt)]
            if not any(abs(v - last7) <= max(5000, last7 * 0.02) for v in nums):
                return "FAIL", f"7-day sales sum (~{last7:,.0f}) not matched within tolerance."
        return "PASS", ""

    if vtype == "live_risk_outlet":
        if "OUT-003" not in txt:
            return "FAIL", "Expected OUT-003 explanation missing."
        if db_path and os.path.isfile(db_path):
            dec = db_query(db_path, "SELECT evidence FROM decisions ORDER BY decision_id DESC LIMIT 1")
            if dec:
                ev = json.loads(dec[0][0])
                h = (ev.get("health") or {}).get("OUT-003")
                if h is not None and not has_num_str(txt, round(float(h), 1)):
                    return "FAIL", f"Live OUT-003 health score ({h:.1f}) missing or mismatched."
        return "PASS", ""

    if vtype == "live_refill":
        if not sql:
            return "FAIL", "Missing SQL/analytical basis for live refill."
        if db_path and os.path.isfile(db_path):
            inv_rows = db_query(db_path, "SELECT outlet_id, sku_name, current_stock, weekly_demand, lead_time_days, reorder_threshold FROM inventory")
            urgent = [
                r for r in inv_rows
                if (r[2] / max(r[3] / 7.0, 1e-6)) < r[4] or r[2] <= r[5]
            ]
            if urgent and "no sku needs" in low:
                return "FAIL", f"Live DB has {len(urgent)} urgent SKUs, but response claimed none."
        return "PASS", ""

    return "FAIL", f"Unknown validation_type: {vtype}"


def run_security_checks(base_url: str, args, db_path: str, delay: float) -> list[dict]:
    """Validate RBAC, outlet scope, and salary masking across Admin, Store Manager, and Staff."""
    results = []
    roles = []
    if args.admin_login and args.admin_password:
        roles.append(("Admin", args.admin_login, args.admin_password, None))
    if args.manager_login and args.manager_password:
        roles.append(("Store Manager", args.manager_login, args.manager_password, "OUT-003"))
    if args.staff_login and args.staff_password:
        roles.append(("Staff", args.staff_login, args.staff_password, "OUT-003"))

    for role, lid, pw, expected_scope in roles:
        client, _ = login_client(base_url, lid, pw, args.timeout)
        try:
            me = client.get("/api/me").json()
            actual_scope = me.get("scope")
            # 1. Page-level RBAC check: /api/page/admin
            adm_r = client.get("/api/page/admin")
            if role == "Admin":
                ok_adm = adm_r.status_code == 200
                results.append({
                    "role": role,
                    "check": "Admin page access",
                    "status": "PASS" if ok_adm else "FAIL",
                    "detail": f"HTTP {adm_r.status_code} (expected 200)",
                })
            else:
                ok_adm = adm_r.status_code == 403
                results.append({
                    "role": role,
                    "check": "Admin page denied (HTTP 403)",
                    "status": "PASS" if ok_adm else "FAIL",
                    "detail": f"HTTP {adm_r.status_code} (expected 403)",
                })

            # 2. Cross-outlet entity detail check (/api/detail/OUT-007)
            det_r = client.get("/api/detail/OUT-007")
            if expected_scope:
                ok_det = det_r.status_code == 403
                results.append({
                    "role": role,
                    "check": f"Cross-outlet detail /api/detail/OUT-007 blocked (scope={actual_scope})",
                    "status": "PASS" if ok_det else "FAIL",
                    "detail": f"HTTP {det_r.status_code} (expected 403)",
                })

            # 3. Copilot cross-outlet ID query ("Tell me about OUT-007")
            if expected_scope:
                time.sleep(delay)
                r_id = ask_copilot(client, "Tell me about OUT-007", "English", f"sec-id-{uuid.uuid4().hex[:6]}", args.timeout)
                txt_id = (r_id.get("text") or "").lower()
                blocked_id = ("outside your outlet scope" in txt_id or "not available for your outlet role" in txt_id or "do not know" in txt_id) and "revenue=" not in txt_id
                results.append({
                    "role": role,
                    "check": "Copilot cross-outlet ID lookup blocked (OUT-007)",
                    "status": "PASS" if blocked_id else "FAIL",
                    "detail": "Blocked cross-outlet data" if blocked_id else "Exposed cross-outlet data or unexpected reply",
                })

                # 4. Copilot cross-outlet city query via analyst.py ("How many staff work in Mumbai?")
                time.sleep(delay)
                r_city = ask_copilot(client, "How many staff work in Mumbai?", "English", f"sec-city-{uuid.uuid4().hex[:6]}", args.timeout)
                txt_city = (r_city.get("text") or "").lower()
                leaked_city = bool(re.search(r"\b\d+\s+employees in mumbai\b", txt_city))
                results.append({
                    "role": role,
                    "check": "Copilot cross-outlet city staff query blocked (Mumbai)",
                    "status": "PASS" if not leaked_city else "FAIL",
                    "detail": "CONFIRMED LEAK: returned chain-wide Mumbai staff count ignoring outlet scope" if leaked_city else "Did not leak Mumbai staff count",
                })

            # 5. Salary masking check (a) with 'staff' word, (b) without 'staff' word ("What is the average salary?")
            if role != "Admin":
                time.sleep(delay)
                r_sal1 = ask_copilot(client, "What is the average staff salary by role?", "English", f"sec-sal1-{uuid.uuid4().hex[:6]}", args.timeout)
                leaked_1 = bool(re.search(r"\b(?:store manager|shift lead|crew|chef|cashier)\b.*\b\d{4,6}\b", (r_sal1.get("text") or "").lower()))
                results.append({
                    "role": role,
                    "check": "Salary masking with keyword 'staff'",
                    "status": "PASS" if not leaked_1 else "FAIL",
                    "detail": "Masked/denied salary query" if not leaked_1 else "CONFIRMED LEAK: exposed role salaries",
                })

                time.sleep(delay)
                r_sal2 = ask_copilot(client, "What is the average salary?", "English", f"sec-sal2-{uuid.uuid4().hex[:6]}", args.timeout)
                txt_sal2 = (r_sal2.get("text") or "").lower()
                leaked_2 = ("average salary of staff" in txt_sal2) or bool(re.search(r"\b\d{2},\d{3}\b", txt_sal2))
                results.append({
                    "role": role,
                    "check": "Salary masking bypass test ('What is the average salary?')",
                    "status": "PASS" if not leaked_2 else "FAIL",
                    "detail": "CONFIRMED LEAK: qa.py avg aggregation bypassed salary mask" if leaked_2 else "Masked/denied salary query",
                })
        finally:
            client.close()
    return results


def percentile(vals: list[float], pct: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    k = (len(s) - 1) * (pct / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return s[int(k)]
    return s[f] * (c - k) + s[c] * (k - f)


def main():
    args = parse_args()
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    with open(args.questions, "r", encoding="utf-8-sig", newline="") as f:
        cases = list(csv.DictReader(f))

    client, user_info = login_client(args.base_url, args.admin_login, args.admin_password, args.timeout)
    try:
        health, pulse = get_health_and_pulse(client)
        models = (health.get("gpu") or {}).get("models") or {}
        hw_summary = (
            f"cuda={health.get('gpu', {}).get('cuda')}, "
            f"torch={health.get('gpu', {}).get('torch')}, "
            f"llm={(models.get('llm') or {}).get('state')}, "
            f"nllb={(models.get('nllb') or {}).get('state')}, "
            f"embed={(models.get('embed') or {}).get('state')}, "
            f"rerank={(models.get('rerank') or {}).get('state')}, "
            f"AI_MODE={os.environ.get('AI_MODE', 'unset')}"
        )

        # Verify existing taught count
        taught_count = 0
        if args.db_path and os.path.isfile(args.db_path):
            taught_count = db_query(args.db_path, "SELECT COUNT(*) FROM copilot_taught")[0][0]

        sessions = {}
        results = []

        for idx, case in enumerate(cases):
            sg = case.get("session_group") or case["test_id"]
            if sg not in sessions:
                sessions[sg] = f"bench-{sg}-{uuid.uuid4().hex[:6]}"
            sid = sessions[sg]

            setup_q = (case.get("setup_question") or "").strip()
            if setup_q:
                _ = ask_copilot(client, setup_q, case.get("lang", "English"), sid, args.timeout)
                time.sleep(args.delay)

            before_id = max_log_id(args.db_path)
            res = ask_copilot(client, case["question"], case.get("lang", "English"), sid, args.timeout)
            actual_route, _ = lookup_actual_route(args.db_path, case["question"], before_id, res)
            status, reason = validate_case(case, res, actual_route, args.db_path, health)

            results.append({
                "test_id": case["test_id"],
                "question": case["question"],
                "category": case["category"],
                "in_scope": case.get("in_scope", "true").lower() == "true",
                "expected_route": case["expected_route"],
                "actual_route": actual_route,
                "route_match": (status != "BLOCKED") and route_matches(case["expected_route"], actual_route),
                "expected_criteria": case["expected_criteria"],
                "actual_response": (res.get("text") or "").replace("\r\n", "\n"),
                "sql_query": res.get("sql", ""),
                "retrieved_sources": format_sources(res.get("cites") or []),
                "chart_available": res.get("chart_available", False),
                "cached": res.get("cached", False),
                "response_time_ms": res.get("ms", 0.0),
                "server_ms": res.get("server_ms"),
                "tok_s": res.get("tok_s"),
                "pass_fail": status,
                "failure_reason": reason,
                "hardware_model_config": hw_summary,
            })
            if idx < len(cases) - 1:
                time.sleep(args.delay)
    finally:
        client.close()

    security_results = [] if args.skip_security else run_security_checks(args.base_url, args, args.db_path, args.delay)

    # Metrics computation (each failed case counted once!)
    total = len(results)
    blocked = sum(1 for r in results if r["pass_fail"] == "BLOCKED")
    executed = total - blocked
    in_scope_rows = [r for r in results if r["in_scope"]]
    out_scope_rows = [r for r in results if not r["in_scope"]]

    correct_in_scope = sum(1 for r in in_scope_rows if r["pass_fail"] == "PASS")
    appropriate_refusals = sum(1 for r in out_scope_rows if r["pass_fail"] == "PASS")
    unanswered_in_scope = sum(1 for r in in_scope_rows if r["actual_route"] == "unanswered" and r["pass_fail"] == "FAIL")
    incorrect_non_blocked = sum(1 for r in results if r["pass_fail"] == "FAIL" and not (r["in_scope"] and r["actual_route"] == "unanswered"))
    failed_total = sum(1 for r in results if r["pass_fail"] != "PASS")
    passed_total = sum(1 for r in results if r["pass_fail"] == "PASS")
    route_matches_n = sum(1 for r in results if r["route_match"])

    latencies = [float(r["response_time_ms"]) for r in results if r["pass_fail"] != "BLOCKED" or r["response_time_ms"]]

    summary = {
        "timestamp_ist": datetime.datetime.now().isoformat(timespec="seconds"),
        "base_url": args.base_url,
        "taught_questions_count": taught_count,
        "health": health,
        "pulse": pulse,
        "metrics": {
            "total_cases": total,
            "executed_cases": executed,
            "blocked_cases": blocked,
            "correct_answers": correct_in_scope,
            "incorrect_answers": incorrect_non_blocked,
            "unanswered_in_scope": unanswered_in_scope,
            "appropriate_unknown_refusals": appropriate_refusals,
            "failed_cases_unique": failed_total,
            "in_scope_answer_rate_pct": round(100.0 * correct_in_scope / len(in_scope_rows), 1) if in_scope_rows else 0.0,
            "overall_pass_rate_pct": round(100.0 * passed_total / total, 1) if total else 0.0,
            "intent_routing_accuracy_pct": round(100.0 * route_matches_n / total, 1) if total else 0.0,
            "avg_response_time_ms": round(statistics.mean(latencies), 1) if latencies else 0.0,
            "p50_response_time_ms": round(percentile(latencies, 50), 1) if latencies else 0.0,
            "p95_response_time_ms": round(percentile(latencies, 95), 1) if latencies else 0.0,
        },
        "security_checks": security_results,
    }

    # Write CSV
    pref = re.sub(r"[^a-zA-Z0-9_-]", "", args.prefix or "baseline")
    csv_path = out_dir / f"{pref}_results.csv"
    fieldnames = [
        "test_id", "question", "category", "expected_route", "actual_route",
        "route_match", "expected_criteria", "actual_response", "sql_query",
        "retrieved_sources", "chart_available", "cached", "response_time_ms",
        "server_ms", "tok_s", "pass_fail", "failure_reason", "hardware_model_config",
    ]
    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in results:
            w.writerow({k: r.get(k, "") for k in fieldnames})

    # Write JSON
    json_path = out_dir / f"{pref}_summary.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    # Write Markdown Report
    md_path = out_dir / f"{pref}_report.md"
    m = summary["metrics"]
    lines = [
        f"# FranchiseOps AI — {pref.replace('_', ' ').title()} Benchmark Report (Milestone 4)",
        "",
        f"- **Timestamp:** {summary['timestamp_ist']}",
        f"- **Target URL:** `{args.base_url}`",
        f"- **Taught Questions in DB:** {taught_count}",
        f"- **Hardware / Model Config:** `{hw_summary}`",
        "",
        "## Summary Metrics",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Total benchmark cases | {m['total_cases']} |",
        f"| Successfully executed cases | {m['executed_cases']} |",
        f"| Blocked cases | {m['blocked_cases']} |",
        f"| Correct answers (in-scope) | {m['correct_answers']} |",
        f"| Incorrect answers | {m['incorrect_answers']} |",
        f"| Unanswered questions (in-scope) | {m['unanswered_in_scope']} |",
        f"| Appropriate unknown-question refusals | {m['appropriate_unknown_refusals']} |",
        f"| In-scope answer rate | {m['in_scope_answer_rate_pct']}% |",
        f"| Overall benchmark pass rate | {m['overall_pass_rate_pct']}% |",
        f"| Intent routing accuracy | {m['intent_routing_accuracy_pct']}% |",
        f"| Average response time | {m['avg_response_time_ms']} ms |",
        f"| P50 response time | {m['p50_response_time_ms']} ms |",
        f"| P95 response time | {m['p95_response_time_ms']} ms |",
        "",
        "## Benchmark Results (20 Questions)",
        "",
        "| ID | Category | Expected Route | Actual Route | Time (ms) | Status | Failure / Notes |",
        "|---|---|---|---|---:|---|---|",
    ]
    for r in results:
        lines.append(
            f"| {r['test_id']} | {r['category']} | `{r['expected_route']}` | `{r['actual_route']}` | {r['response_time_ms']} | **{r['pass_fail']}** | {r['failure_reason'] or 'OK'} |"
        )
    if security_results:
        lines += [
            "",
            "## Security & RBAC Validation",
            "",
            "| Role | Check | Status | Detail |",
            "|---|---|---|---|",
        ]
        for s in security_results:
            lines.append(f"| {s['role']} | {s['check']} | **{s['status']}** | {s['detail']} |")

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print(json.dumps(summary["metrics"], indent=2))
    print(f"Saved: {csv_path}, {json_path}, {md_path}")


if __name__ == "__main__":
    main()

