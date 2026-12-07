"""Copilot Pro - the SQL-only assistant, upgraded. No LLM, no RAG: every number comes from a read-only query.
Layers (each is plain Python you can read and extend):
  1. small talk      greetings, thanks, goodbye, "who are you", "what can you do"
  2. typo repair     fuzzy-corrects words against the vocabulary of this app's tables, columns, places and names
  3. conversation    follow-ups ("and OUT-010?", "what about Mumbai", "top 10 instead", "its staff") use the previous turn
  4. smart intents   daily briefing, compare two entities, entity profile, export, show SQL
  5. exact engine    analyst.py (explanations) then qa.py (whitelisted NL->SQL)
  6. presentation    auto chart, follow-up suggestions, "interpreted as" note, CSV export, type-ahead, thumbs feedback
Every question that could not be answered is logged (table copilot_unanswered) so you can see what to teach it next."""
import re, io, time, json, difflib, sqlite3, threading, collections, datetime
import pandas as pd
import qa as QA, analyst as AN, blocks as B
from blocks import Q
from config import DB_PATH
ID_RE = re.compile(r"\b((?:OUT|STF|EMP|SHP|QTE|PORT|CAR|CUST|CMP|CAMP|AUD|FB)-[A-Z0-9]*\d[A-Z0-9-]*)\b", re.I)
GREET = re.compile(r"^\W*(hi+|hello+|hey+|hola|namaste|yo|good (morning|afternoon|evening|day)|greetings|howdy|sup)\b[\w\s!.,?]*$", re.I)
THANKS = re.compile(r"^\W*(thanks|thank you|thx|ty|ok thanks|great|cool|nice|awesome|perfect|got it|ok|okay)\b[\w\s!.,]*$", re.I)
BYE = re.compile(r"^\W*(bye|goodbye|see you|good night|cya|later)\b[\w\s!.,]*$", re.I)
HOWARE = re.compile(r"\b(how are you|how r u|how's it going|whats up|what's up)\b", re.I)
WHO = re.compile(r"\b(who are you|what are you|your name|who made you|who built you)\b", re.I)
TIME = re.compile(r"\b(what('?s| is) the (time|date|day)|current time|today'?s date|what day is it|time now|date today|what time is it)\b", re.I)
HELP = re.compile(r"^\W*(help|what can you do|what do you do|how (do|can) i use|commands|capabilities|what can i ask|examples?)\b", re.I)
BRIEF = re.compile(r"\b(briefing|brief me|overview|summary|summari[sz]e|status report|dashboard|health check|what needs (my )?attention|what'?s happening|big picture|key numbers|kpis?|situation)\b", re.I)
COMPARE = re.compile(r"\b(compare|versus|vs\.?|difference between)\b", re.I)
SHOWSQL = re.compile(r"\b(show|give|what'?s?) (me )?(the )?(sql|query)\b|how did you (get|calculate|work out)", re.I)
FOLLOW = re.compile(r"^\W*(and|what about|how about|same for|now|also|then|what of)\b\s*", re.I)
MORE = re.compile(r"^\W*(more|show more|next|go on|continue|another|show all|expand)\W*$", re.I)
TOPN = re.compile(r"\b(?:top|bottom|first|last)\s+(\d+)\b", re.I)
PRON = re.compile(r"\b(its|their|it|them|this (?:outlet|store|branch|shipment|quote|carrier|port|customer|campaign|employee|member)|that (?:outlet|store|branch|shipment|quote|carrier|port|customer|campaign|employee|member)|the same (?:outlet|store|shipment|quote|carrier|port))\b", re.I)
STOP = set("""about above after again against also always among another answer any are around ask asked asking available because been before being below between both brief but can cannot could current currently data database did does doing done down during each either else enough ever every explain find first following for from further get give given going good great had has have having here highest how however into its itself just keep know last least less let like list little look made make many may maybe might more most much must need never next none nor not now number off often once only other ought our out over own per please put rather really same say see seems shall she should show since some still such take tell than that the their them then there these they thing think this those though three through thus tight time today together too top toward under until upon use used using very want was way well were what when where whether which while who whom whose why will with within without would write year years yes you your yours""".split())
EXTRA_WORDS = """highest lowest average total number count revenue profit margin satisfaction customer inventory staff employees employee outlets stores campaigns marketing sentiment feedback reviews audit audits compliance violations stockout reorder threshold attrition overtime salary headcount tickets shipments quotes carriers ports customers weather congestion congested delay delayed margin price customs duty vessels route routes delivery rating ratings largest smallest biggest cheapest riskiest weakest strongest compare location locations region regions country tier category channel status severity critical briefing overview summary turnover safety""".split()
TYPO_MAP = {
    "outltes": "outlets", "outlte": "outlet", "outelts": "outlets",
    "highst": "highest", "higest": "highest", "heighest": "highest",
    "lowst": "lowest", "lowset": "lowest",
    "attrtion": "attrition", "atrition": "attrition", "attriton": "attrition",
    "invntory": "inventory", "inventry": "inventory", "inventroy": "inventory",
    "reordr": "reorder", "reoder": "reorder", "reordring": "reordering",
    "turnovr": "turnover", "trunover": "turnover",
    "empoyee": "employee", "empoyees": "employees", "employe": "employee", "employes": "employees",
    "staf": "staff", "stafs": "staff", "stff": "staff",
    "salry": "salary", "salarie": "salary", "sallary": "salary",
    "revenu": "revenue", "revene": "revenue", "revnue": "revenue",
    "custmer": "customer", "customr": "customer", "satisfction": "satisfaction",
    "audts": "audits", "audti": "audit", "hygeine": "hygiene", "hygine": "hygiene",
    "temprature": "temperature", "temperatre": "temperature", "franchse": "franchise",
    "safty": "safety", "sentimnt": "sentiment", "thresold": "threshold", "threshld": "threshold",
}
PROTECTED_SHORT = {"sop", "roi", "sku", "skus", "kpi", "kpis", "pos", "posh", "gst", "cgst", "sgst", "fssai", "haccp", "fefo", "fifo", "nps", "eoq", "abc", "tpc", "pf", "esi", "ipl", "nse", "bse", "ai", "ml", "rag", "llm", "sql", "csat"}
# ------------------------------------------------------------------ vocabulary / typo repair
_V = {"t": 0, "words": set(), "schema_words": set(), "list": [], "corpus": [], "places": [], "place_words": set()}
def _vocab():
    if time.time() - _V["t"] < 600 and _V["words"]: return _V
    kind = _kind(); sw = set(EXTRA_WORDS)
    for t, (syn, idc, cols, _m) in QA.TABLES[kind].items():
        sw.add(t); sw.update(re.findall(r"[a-z]{3,}", " ".join(syn + cols).lower()))
    for c, syns in QA.CSYN.items(): sw.update(re.findall(r"[a-z]{3,}", " ".join(syns + [c.replace("_", " ")]).lower()))
    w = set(sw); vals = []; places = set()
    for t, (syn, idc, cols, _m) in QA.TABLES[kind].items():
        for c in cols:
            if c in ("location", "tier", "role", "category", "channel", "region", "country", "origin_port", "dest_port", "carrier", "port_name", "industry", "name", "outlet_name", "sku_name", "campaign_name", "risk_level", "priority_tier", "status"):
                try:
                    got = Q(f"SELECT DISTINCT {c} v FROM {t} WHERE {c} IS NOT NULL LIMIT 400").v.astype(str).tolist(); vals += got
                    if c in ("location", "port_name", "country", "region", "origin_port", "dest_port"): places.update(got)
                except Exception: pass
    for v in vals: w.update(re.findall(r"[a-z]{3,}", v.lower()))
    pv = set(places); place_words = set()
    for p0 in places:
        pv.add(re.sub(r"\s*\(.*?\)", "", p0).strip()); pv.update(re.findall(r"\(([^)]+)\)", p0)); pv.add(re.sub(r"\s+(Port|Terminal|Harbou?r)$", "", p0).strip())
    for p1 in pv: place_words.update(re.findall(r"[a-z]{3,}", p1.lower()))
    _V.update(t=time.time(), words=w, schema_words=sw, list=sorted(sw | place_words | w), corpus=sorted(set(vals)), places=sorted({x for x in pv if len(x) >= 4}, key=len, reverse=True), place_words=place_words)
    return _V
def _kind():
    import config; return config.KIND
def correct(q):
    V = _vocab(); changed = []
    def fix(m):
        tok = m.group(0); low = tok.lower()
        if tok.isupper() and len(tok) <= 6: return tok
        if low in PROTECTED_SHORT or low in V["place_words"]: return tok
        if low in TYPO_MAP:
            rep = TYPO_MAP[low]
            changed.append((tok, rep))
            return rep.capitalize() if tok[0].isupper() else rep
        if len(low) < 5 or low in V["words"] or low in STOP or any(len(low) - k >= 4 and low[:-k] in V["words"] for k in (1, 2, 3)): return tok
        cand = [c for c in difflib.get_close_matches(low, sorted(V["schema_words"] | V["place_words"]), n=3, cutoff=0.82) if c[0] == low[0] and abs(len(c) - len(low)) <= 2]
        if not cand:
            cand = [c for c in difflib.get_close_matches(low, V["list"], n=3, cutoff=0.84) if c[0] == low[0] and abs(len(c) - len(low)) <= 2]
        if not cand: return tok
        changed.append((tok, cand[0])); return cand[0].capitalize() if tok[0].isupper() else cand[0]
    new = re.sub(r"(?<![A-Za-z0-9-])[A-Za-z]{4,}(?![A-Za-z0-9-])", fix, q)
    return new, changed
# ------------------------------------------------------------------ conversation memory
_S = collections.OrderedDict(); _L = threading.Lock()
def session(sid):
    with _L:
        s = _S.get(sid)
        if s is None:
            s = _S[sid] = {"q": "", "ids": [], "ambiguous_ids": [], "df": None, "sql": "", "turns": 0}
            while len(_S) > 300: _S.popitem(last=False)
        _S.move_to_end(sid); return s
def is_followup_q(q):
    ql = (q or "").strip()
    return bool(MORE.match(ql) or FOLLOW.match(ql) or PRON.search(ql) or (TOPN.search(ql) and (len(ql.split()) <= 5 or "instead" in ql.lower())))
def last_csv(sid):
    s = _S.get(sid); df = s and s.get("df")
    return df.to_csv(index=False) if df is not None and len(df) else None
def _places_in(t):
    hits = []
    for p in _vocab()["places"]:
        for m in re.finditer(r"(?<![A-Za-z])" + re.escape(p) + r"(?![A-Za-z])", t, re.I):
            if not any(m.start() < e and m.end() > b for b, e, _ in hits): hits.append((m.start(), m.end(), p))
    return sorted(hits)
def _place_in(t):
    h = _places_in(t); return h[-1][2] if h else None
def _swap_place(old_q, new_place):
    h = _places_in(old_q)
    if not h: return None
    b, e, _ = h[-1]; return old_q[:b] + new_place + old_q[e:]
def contextualize(q, s):
    """Rewrite a follow-up into a self-contained question, using the previous turn."""
    ql = q.strip(); ids = [i.upper() for i in ID_RE.findall(q)]
    if MORE.match(ql) and s["q"]:
        m = TOPN.search(s["q"]); n = min(50, (int(m.group(1)) * 2) if m else 20)
        base = TOPN.sub(f"top {n}", s["q"]) if m else s["q"] + f" top {n}"; return base, f"showing more: {base}"
    m = TOPN.search(ql)
    if m and s["q"] and (len(ql.split()) <= 4 or re.search(r"\binstead\b", ql, re.I)) and not re.search(r"\b(outlet|store|staff|shipment|quote|carrier|port|campaign|customer|audit|item|sku)\b", ql, re.I):
        base = TOPN.sub(m.group(0), s["q"]) if TOPN.search(s["q"]) else m.group(0) + " " + s["q"]
        return base, base
    if FOLLOW.match(ql) and s["q"]:
        rest = FOLLOW.sub("", ql).strip(" ?.!")
        if ids and s["ids"] and ID_RE.search(s["q"]): new = ID_RE.sub(ids[0], s["q"], count=1)
        elif ids and re.search(r"\b(staff|inventory|revenue|risk|why|quote|customs|weather|margin|campaign|audit|sentiment|feedback)\b", rest, re.I) is None: new = s["q"] + " " + rest
        elif ids: new = (rest if len(rest.split()) > 2 else rest + " " + s["q"])
        elif _place_in(rest) and _place_in(s["q"]): new = _swap_place(s["q"], _place_in(rest))
        elif re.match(r"^(in|at|for|from|to)\b", rest, re.I): new = s["q"] + " " + rest
        elif len(rest.split()) <= 3: new = s["q"] + " in " + rest
        else: new = rest
        return new, new
    if not ids and PRON.search(ql):
        if len(s.get("ids") or []) == 1:
            new = PRON.sub(s["ids"][0], ql, count=1); return new, new
        if len(s.get("ambiguous_ids") or []) >= 2:
            opts = ", ".join(s["ambiguous_ids"][:4])
            return q, f"__AMBIGUOUS__:{opts}"
        if not s.get("ids"):
            return q, "__MISSING_ENTITY__"
    return q, None
# ------------------------------------------------------------------ smart intents
def _num(sql, p=()):
    try:
        r = Q(sql, p); return None if not len(r) else r.iloc[0, 0]
    except Exception: return None
def _f(v, d=1): return "n/a" if v is None or v != v else (f"{v:,.{d}f}" if isinstance(v, float) else f"{int(v):,}")
def briefing(kind, dec, dom):
    rows, sqls = [], []
    def add(label, sql, d=1, suffix=""):
        v = _num(sql); rows.append((label, _f(v, d) + suffix)); sqls.append(sql)
    if kind == "Franchise":
        add("Outlets", "SELECT COUNT(*) FROM outlets", 0); add("Total revenue", "SELECT SUM(revenue) FROM outlets", 0)
        add("Avg customer satisfaction", "SELECT AVG(customer_satisfaction) FROM outlets", 2); add("Staff", "SELECT COUNT(*) FROM staff", 0)
        add("Staff with attrition risk > 60%", "SELECT COUNT(*) FROM staff WHERE predicted_attrition_prob>0.6", 0)
        add("Items below reorder level", "SELECT COUNT(*) FROM inventory WHERE current_stock<reorder_threshold", 0)
        add("Avg audit score", "SELECT AVG(score) FROM audits", 1); add("Avg review rating", "SELECT AVG(rating) FROM feedback", 2)
        add("Open agent tickets", "SELECT COUNT(*) FROM agent_actions WHERE status IN ('open','proposed')", 0)
        focus_q = "Which outlets are at highest risk?"
    else:
        add("Shipments", "SELECT COUNT(*) FROM shipments", 0); add("Avg delay risk", "SELECT AVG(predicted_delay_risk) FROM shipments", 2)
        add("Quotes", "SELECT COUNT(*) FROM freight_quotes", 0); add("Avg margin %", "SELECT AVG(margin_pct) FROM freight_quotes", 1)
        add("Avg port congestion", "SELECT AVG(congestion_index) FROM ports", 2); add("Avg carrier on-time %", "SELECT AVG(on_time_pct) FROM carriers", 1)
        add("Weather points above 0.5 severity", "SELECT COUNT(*) FROM weather_risks WHERE current_severity>0.5", 0)
        add("Open agent tickets", "SELECT COUNT(*) FROM agent_actions WHERE status IN ('open','proposed')", 0)
        focus_q = "Which ports are most congested?"
    text = "**Briefing: the numbers right now**\n\n" + "\n".join(f"- {a}: **{b}**" for a, b in rows)
    ex = None
    try: ex = AN.answer(kind, focus_q, None, dec, dom) or QA.answer(kind, focus_q, None, None)
    except Exception: pass
    out = {"answer": text, "df": None, "sql": ";\n".join(sqls), "sugg": [focus_q]}
    if ex and ex.get("answer"): out["answer"] += "\n\n**Needs attention:** " + ex["answer"]; out["df"] = ex.get("df"); out["extra"] = ex.get("extra")
    return out
def _entity_row(e):
    for t, (_, idc, cols, _m) in QA.TABLES[_kind()].items():
        if t == "agent_actions": continue
        try: df = Q(f"SELECT * FROM {t} WHERE {idc}=?", (e,))
        except Exception: continue
        if len(df): return t, df.iloc[0]
    return None, None
def compare(ids, scope=None, mask=False):
    if scope == "__UNASSIGNED__":
        return {"answer": "Access denied: no outlet is assigned to your account yet.", "df": None, "sql": ""}
    if scope:
        return {"answer": f"Cross-outlet comparisons are outside your outlet scope ({scope}).", "df": None, "sql": ""}
    cols, t0 = {}, None; sqls = []
    for e in ids[:3]:
        t, r = _entity_row(e)
        if r is None: return {"answer": f"I could not find {e} in the data.", "df": None, "sql": ""}
        if t0 and t != t0: return {"answer": f"{ids[0]} and {e} are different kinds of records ({t0} vs {t}), so I cannot compare them side by side.", "df": None, "sql": ""}
        t0 = t; cols[e] = r; sqls.append(f"SELECT * FROM {t} WHERE id='{e}'")
    hide = {"salary", "age", "name"} if (mask and t0 == "staff") else set()
    df = pd.DataFrame({e: {k: QA._fmt(v) for k, v in r.items() if k not in hide and str(v) not in ("None", "nan")} for e, r in cols.items()}).reset_index().rename(columns={"index": "field"})
    return {"answer": f"Side-by-side: **{' vs '.join(ids[:3])}** ({t0}).", "df": df, "sql": "; ".join(sqls), "nochart": True}
def profile(kind, e, scope=None, mask=False):
    if scope == "__UNASSIGNED__":
        return {"answer": "Access denied: no outlet is assigned to your account yet.", "df": None, "sql": ""}
    if scope and e.startswith("OUT-") and e != scope:
        return {"answer": f"{e} is outside your outlet scope ({scope}).", "df": None, "sql": ""}
    t, r = _entity_row(e)
    if r is None: return None
    if scope and "outlet_id" in r and str(r["outlet_id"]) != str(scope):
        return {"answer": f"{e} is outside your outlet scope ({scope}).", "df": None, "sql": ""}
    base = QA.lookup(kind, e, scope=scope, mask=mask)
    extra, sqls = [], []
    def m(label, sql, p=(), d=1):
        v = _num(sql, p); sqls.append(sql)
        if v is not None and v == v: extra.append(f"- {label}: **{_f(v, d)}**")
    if kind == "Franchise" and e.startswith("OUT-"):
        m("Staff on record", "SELECT COUNT(*) FROM staff WHERE outlet_id=?", (e,), 0); m("Avg attrition risk", "SELECT AVG(predicted_attrition_prob) FROM staff WHERE outlet_id=?", (e,), 2)
        m("Items below reorder level", "SELECT COUNT(*) FROM inventory WHERE outlet_id=? AND current_stock<reorder_threshold", (e,), 0)
        m("Avg review rating", "SELECT AVG(rating) FROM feedback WHERE outlet_id=?", (e,), 2); m("Avg audit score", "SELECT AVG(score) FROM audits WHERE outlet_id=?", (e,), 1)
        m("Active campaigns", "SELECT COUNT(*) FROM marketing WHERE outlet_id=?", (e,), 0)
    if kind == "Freight" and e.startswith("SHP-"):
        m("Quotes on this shipment", "SELECT COUNT(*) FROM freight_quotes WHERE shipment_id=?", (e,), 0)
    if not base: return None
    out = dict(base); out["answer"] = base["answer"] + (("\n\n**Context**\n" + "\n".join(extra)) if extra else ""); out["sql"] = (base.get("sql") or "") + ("; " + "; ".join(sqls) if sqls else "")
    return out
FKEY = {"OUT": "outlet_id", "SHP": "shipment_id", "CUST": "customer_id", "STF": "staff_id", "QTE": "quote_id", "EMP": "staff_id"}
def scoped(kind, e, q, scope=None, mask=False):
    """'staff in OUT-010', 'its inventory', 'quotes for CUST-001': the rows of one table that belong to one entity."""
    if scope == "__UNASSIGNED__":
        return {"answer": "Access denied: no outlet is assigned to your account yet.", "df": None, "sql": ""}
    if scope and e.startswith("OUT-") and e != scope:
        return {"answer": f"{e} is outside your outlet scope ({scope}).", "df": None, "sql": ""}
    col = FKEY.get(e.split("-")[0]); ql = q.lower()
    if not col: return None
    own = {"OUT": "outlets", "SHP": "shipments", "CUST": "customers", "STF": "staff", "QTE": "freight_quotes"}.get(e.split("-")[0])
    best = None
    for t, (syn, idc, show, met) in QA.TABLES[kind].items():
        if t == own or t == "agent_actions" and not re.search(r"\b(ticket|action|task|alert)", ql): continue
        if not any(QA._w(ql, x.strip()) for x in syn): continue
        try: cols = QA._cols(t)
        except Exception: continue
        if col not in cols: continue
        best = (t, show, met, cols); break
    if not best: return None
    t, show, met, cols = best
    if mask and t == "staff" and re.search(r"\b(salar(?:y|ies)|wages?|payroll|pay|age)\b", ql):
        return {"answer": "Salary and personal compensation details are restricted to Admin, Franchise Owner, and Operations Manager roles.", "df": None, "sql": ""}
    show = [c for c in show if c in cols] or cols[:8]
    if mask and t == "staff":
        show = [c for c in show if c not in ("name", "salary", "age")]
    n = _num(f"SELECT COUNT(*) FROM {t} WHERE {col}=?", (e,))
    order = f" ORDER BY {met} DESC" if met and met in cols else ""
    sql = f"SELECT {', '.join(show)} FROM {t} WHERE {col}='{e}'{order} LIMIT 15"
    df = Q(f"SELECT {', '.join(show)} FROM {t} WHERE {col}=?{order} LIMIT 15", (e,))
    label = t.replace("_", " ")
    return {"answer": f"**{e}** has **{_f(n, 0)}** {label} records" + (f" (showing the top 15 by {met.replace('_', ' ')})." if met and met in cols and (n or 0) > 15 else "."), "df": df, "sql": sql + f"; SELECT COUNT(*) FROM {t} WHERE {col}='{e}'", "sugg": [f"Tell me about {e}"]}
# ------------------------------------------------------------------ teach me: plain intents (pattern -> SQL). Add yours here.
# (regex on the lower-cased question, answer title, SQL with an optional {id} placeholder bound as a parameter, needs_id)
TICKETS = ("Open agent tickets, critical first.", "SELECT action_id, type, target, severity, status, detail FROM agent_actions WHERE status IN ('open','proposed') ORDER BY CASE severity WHEN 'Critical' THEN 0 WHEN 'Warning' THEN 1 ELSE 2 END, action_id DESC LIMIT 10")
UNSUPPORTED = {
 "Franchise": [(r"\b(expired|expiry|expiring|shelf[- ]?life|best before)\b", "The inventory data has no expiry dates, so I cannot answer that. I can show items at or below reorder level, or with less than 7 days of stock cover.")],
 "Freight": [],
}
INTENTS = {
 "Franchise": [
  (r"(?:which|what|top|list|show|all)?.*(?:outlets?|stores?|branch\w*).*(?:tickets?|issues?|alerts?|actions?|approvals?)|(?:most|highest|largest|top|open|pending).*(?:tickets?|issues?|alerts?|approvals?)", "Outlets with the most open tickets.", "SELECT target AS outlet_id, COUNT(*) AS open_tickets, SUM(severity = 'Critical') AS critical FROM agent_actions WHERE status IN ('open', 'proposed') AND target LIKE 'OUT-%' GROUP BY target ORDER BY open_tickets DESC, critical DESC LIMIT 10", False),
  (r"(?:which|what|top|list|show)?.*(?:outlets?|stores?|branch\w*).*(?:attrition|turnover|churn).*(?:risk)?|(?:attrition|staff turnover|employee turnover).*(?:by|per|across)?.*(?:outlets?|stores?)", "Outlets with the highest staff attrition risk.", "SELECT s.outlet_id, o.outlet_name, o.location, ROUND(AVG(s.predicted_attrition_prob)*100, 1) AS avg_attrition_risk_pct, SUM(CASE WHEN s.predicted_attrition_prob >= 0.6 THEN 1 ELSE 0 END) AS high_risk_staff, COUNT(*) AS staff_count FROM staff s JOIN outlets o USING(outlet_id) GROUP BY s.outlet_id ORDER BY avg_attrition_risk_pct DESC LIMIT 10", False),
  (r"(?:likely|expected|predicted|going|about) to (?:leave|quit|resign)|attrition|churn|resign", "Staff most likely to leave (highest predicted attrition risk).", "SELECT staff_id, name, role, outlet_id, predicted_attrition_prob, overtime_hrs, salary FROM staff ORDER BY predicted_attrition_prob DESC LIMIT 10", False),
  (r"(?:revenue|sales|csat|satisfaction|outlets?|performance|stores?).*\bby tier\b|\btier[- ]?wise\b|\bper tier\b|\beach tier\b|\boutlets? by tier\b", "Outlets by tier.", "SELECT tier, COUNT(*) AS outlets, ROUND(SUM(revenue), 0) AS revenue, ROUND(AVG(customer_satisfaction), 2) AS avg_csat, SUM(staff_headcount) AS staff FROM outlets GROUP BY tier ORDER BY revenue DESC", False),
  (r"(?:revenue|sales|csat|satisfaction|outlets?|stores?|branches?).*\b(?:by|per|each) (?:city|location|town)\b|\bcity[- ]?wise\b|\boutlets? by city\b", "Outlets by city.", "SELECT location AS city, COUNT(*) AS outlets, ROUND(SUM(revenue), 0) AS revenue, ROUND(AVG(customer_satisfaction), 2) AS avg_csat FROM outlets GROUP BY location ORDER BY revenue DESC LIMIT 12", False),
  (r"overtime.*(?:outlets?|stores?|branch\w*)|(?:outlets?|stores?|branch\w*).*overtime", "Overtime hours by outlet.", "SELECT outlet_id, ROUND(SUM(overtime_hrs), 0) AS overtime_hours, ROUND(AVG(overtime_hrs), 1) AS avg_per_staff, COUNT(*) AS staff FROM staff GROUP BY outlet_id ORDER BY overtime_hours DESC LIMIT 10", False),
  (r"(?:stock|inventory).*(?:value|worth|units|quantity|total|summary)|total (?:stock|inventory)|(?:stock|inventory) by category", "Units in stock by category (the inventory table holds no prices, so a money value cannot be computed).", "SELECT category, COUNT(*) AS sku_records, SUM(current_stock) AS units_in_stock, SUM(CASE WHEN current_stock <= reorder_threshold THEN 1 ELSE 0 END) AS at_or_below_reorder FROM inventory GROUP BY category ORDER BY units_in_stock DESC", False),
  (r"\b(?:absent|absence|absentees?|on leave|leave|attendance|late arrivals?|punctuality)\b.*(?:by|per)?.*(?:outlet|store)?|(?:absent|attendance).*(?:by|per) outlet", "Absences and late arrivals by outlet (the data records Present, Late and Absent; there is no separate leave type).", "SELECT outlet_id, SUM(status = 'Absent') AS absent, SUM(status = 'Late') AS late, COUNT(*) AS records, ROUND(100.0 * SUM(status = 'Absent') / COUNT(*), 1) AS absent_pct FROM attendance GROUP BY outlet_id ORDER BY absent DESC LIMIT 10", False),
  (r"(?:sales|revenue|takings|turnover).*\btoday\b|\btoday'?s (?:sales|revenue|takings)", "Sales so far today (IST), by outlet.", "SELECT outlet_id, ROUND(SUM(amount), 0) AS sales_today, SUM(tx_count) AS transactions FROM sales WHERE substr(ts, 1, 10) = date('now', 'localtime') GROUP BY outlet_id ORDER BY sales_today DESC LIMIT 10", False),
  (r"(?:sales|revenue|takings|turnover).*\byesterday\b|\byesterday'?s (?:sales|revenue|takings)", "Sales yesterday (IST), by outlet.", "SELECT outlet_id, ROUND(SUM(amount), 0) AS sales_yesterday, SUM(tx_count) AS transactions FROM sales WHERE substr(ts, 1, 10) = date('now', 'localtime', '-1 day') GROUP BY outlet_id ORDER BY sales_yesterday DESC LIMIT 10", False),
  (r"(?:sales|revenue|takings|turnover).*(?:this week|past week|last week|last 7 days|past 7 days)", "Sales in the last 7 days (IST), by outlet.", "SELECT outlet_id, ROUND(SUM(amount), 0) AS sales_7d, SUM(tx_count) AS transactions FROM sales WHERE substr(ts, 1, 10) >= date('now', 'localtime', '-6 day') GROUP BY outlet_id ORDER BY sales_7d DESC LIMIT 10", False),
  (r"(?:review|feedback|comment|complaint)s?.*(?:negative|bad|poor|worst|low|critical|sentiment)|(?:negative|bad|poor|worst|unhappy|angry|low|critical).*(?:review|feedback|comment|complaint)|(?:recent |latest )?(?:customer )?complaints?", "The most negative customer feedback.", "SELECT feedback_id, outlet_id, rating, sentiment_score, date, comment FROM feedback ORDER BY sentiment_score ASC, rating ASC LIMIT 10", False),
  (r"(?:positive|best|good|happy|great|highest).*(?:review|feedback|comment)", "The most positive customer feedback.", "SELECT feedback_id, outlet_id, rating, sentiment_score, date, comment FROM feedback ORDER BY sentiment_score DESC, rating DESC LIMIT 10", False),
  (r"(?:average|avg|mean) (?:review |customer )?rating.*", "Average review rating for {id}.", "SELECT ROUND(AVG(rating), 2) FROM feedback WHERE outlet_id=?", True),
  (r"overtime.*(?:most|highest|top|worst)|(?:most|highest|top|worst).*overtime", "Staff with the most overtime hours.", "SELECT staff_id, name, role, outlet_id, overtime_hrs, salary FROM staff ORDER BY overtime_hrs DESC LIMIT 10", False),
  (r"(?:losing money|negative roi|worst campaign|lowest roi|poor(?:ly)? performing campaign)", "Campaigns with the lowest return on investment.", "SELECT campaign_id, campaign_name, outlet_id, channel, budget, actual_roi, conversions FROM marketing ORDER BY actual_roi ASC LIMIT 10", False),
  (r"(?:stockout|stock-out|shortage|run out).*(?:category|categories)|category.*(?:stockout|stock-out|shortage)", "Stockout risk breakdown by inventory category.", "SELECT category, COUNT(*) AS skus, SUM(CASE WHEN stockout_risk_prob >= 0.5 THEN 1 ELSE 0 END) AS high_risk_skus, ROUND(AVG(stockout_risk_prob)*100, 1) AS avg_stockout_risk_pct FROM inventory GROUP BY category ORDER BY avg_stockout_risk_pct DESC", False),
  (r"(?:purchase order|reorder order|po)s?.*(?:pending|awaiting|open|due|delivery)|(?:pending|open|awaiting).*(?:purchase order|reorder order|po)s?", "Pending purchase orders awaiting delivery.", "SELECT po_id, outlet_id, sku_name, qty, eta_ts, status FROM purchase_orders WHERE status NOT IN ('delivered', 'received', 'closed') ORDER BY po_id DESC LIMIT 15", False),
  (r"(?:campaigns?|marketing).*(?:by|per) channel|channel[- ]?wise (?:campaigns?|marketing)", "Marketing campaigns by channel.", "SELECT channel, COUNT(*) AS campaigns, ROUND(SUM(budget), 0) AS total_budget, ROUND(AVG(actual_roi), 2) AS avg_roi, SUM(conversions) AS conversions FROM marketing GROUP BY channel ORDER BY total_budget DESC", False),
  (r"(?:marketing|campaign).*(?:roi|performance).*(?:by|per) (?:outlet|store)|(?:outlet|store).*(?:marketing|campaign) roi", "Marketing ROI and conversions by outlet.", "SELECT outlet_id, COUNT(*) AS campaigns, ROUND(SUM(budget), 0) AS budget, ROUND(AVG(actual_roi), 2) AS avg_roi, SUM(conversions) AS conversions FROM marketing GROUP BY outlet_id ORDER BY avg_roi DESC LIMIT 10", False),
  (r"(?:feedback|rating|reviews?|csat).*(?:by|per) (?:outlet|store)|(?:outlet|store).*(?:feedback|rating|reviews?|csat)", "Customer satisfaction and review ratings by outlet.", "SELECT outlet_id, COUNT(*) AS review_count, ROUND(AVG(rating), 2) AS avg_rating, ROUND(AVG(sentiment_score), 2) AS avg_sentiment FROM feedback GROUP BY outlet_id ORDER BY avg_rating ASC LIMIT 10", False),
  (r"audits?\s+(?:by|per)\s+status", "Audit count and average score by status.", "SELECT status, COUNT(*) AS audits, ROUND(AVG(score), 1) AS avg_score, SUM(violations) AS violations FROM audits GROUP BY status ORDER BY audits DESC", False),
  (r"(?:failed|failing)\s+audits?.*violations?|audits?.*(?:failed|failing).*violations?", "Audit compliance summary: failed audits and violations.", "SELECT audit_id, outlet_id, audit_date, score, violations, category, status FROM audits WHERE status IN ('Fail', 'Action Required') OR violations > 0 ORDER BY violations DESC, score ASC LIMIT 10", False),
  (r"(?:audits?|inspections?).*\bwarnings?\b|\bwarnings?\b.*\baudits?", "Audits with Fail, Action Required, or Warning status.", "SELECT audit_id, outlet_id, audit_date, score, violations, category, status FROM audits WHERE status IN ('Fail', 'Action Required', 'Warning') ORDER BY score ASC LIMIT 10", False),
  (r"(?:failed|failing)\s+audits?|audits?.*\b(?:fail|failed)\b", "Failed audits (Fail or Action Required; Warning is excluded).", "SELECT audit_id, outlet_id, audit_date, score, violations, category, status FROM audits WHERE status IN ('Fail', 'Action Required') ORDER BY score ASC, violations DESC LIMIT 10", False),
  (r"audits?.*(?:violations?|findings?)|(?:poor|worst)\s+audits?", "Audits with the lowest compliance scores and violations.", "SELECT audit_id, outlet_id, audit_date, score, violations, category, status FROM audits WHERE status IN ('Fail', 'Action Required') OR violations > 0 ORDER BY violations DESC, score ASC LIMIT 10", False),
  (r"(?:average|avg|mean) salary.*role|salary.*(?:by|per) role", "Average staff salary and headcount by role.", "SELECT role, COUNT(*) AS staff_count, ROUND(AVG(salary), 0) AS avg_salary, ROUND(MIN(salary), 0) AS min_salary, ROUND(MAX(salary), 0) AS max_salary FROM staff GROUP BY role ORDER BY avg_salary DESC", False),
  (r"(?:which |what |top )?(?:outlets?|stores?).*(?:below|under)\s+safety\s+stock", "Outlets and SKUs below 3-day safety stock.", "SELECT i.outlet_id, o.outlet_name, o.location, i.sku_name, i.current_stock, ROUND(i.weekly_demand/7.0, 1) AS daily_demand, ROUND(i.current_stock / NULLIF(i.weekly_demand/7.0, 0), 1) AS days_of_cover FROM inventory i JOIN outlets o USING(outlet_id) WHERE i.weekly_demand > 0 AND (i.current_stock / (i.weekly_demand/7.0)) < 3 ORDER BY days_of_cover ASC LIMIT 15", False),
  (r"(?:which |what |top )?(?:outlets?|stores?).*(?:need|needs|requir\w*).*(?:refill|reorder|stock|restock)|(?:refill|reorder|restock).*(?:outlets?|stores?)", "Outlets with the highest number of SKUs needing reorder.", "SELECT outlet_id, COUNT(*) AS items_below_reorder, SUM(current_stock) AS current_units, SUM(reorder_threshold) AS threshold_units FROM inventory WHERE current_stock <= reorder_threshold GROUP BY outlet_id ORDER BY items_below_reorder DESC LIMIT 10", False),
  (r"total (?:revenue|sales|takings|turnover).*(?:outlets?|company|all|across)|(?:revenue|sales) across all", "Total company revenue and overview across all outlets.", "SELECT COUNT(*) AS total_outlets, ROUND(SUM(revenue), 0) AS total_revenue, ROUND(AVG(revenue), 0) AS avg_revenue, ROUND(AVG(customer_satisfaction), 2) AS avg_csat FROM outlets", False),
  (r"^(?:what is the )?(?:total (?:staff|employees?|workers?|workforce|people)|how many (?:staff|employees?|workers?|people)(?: are there| in total| overall| company[- ]wide)?)\W*$", "Total workforce headcount and summary across all outlets.", "SELECT COUNT(*) AS total_employees, COUNT(DISTINCT outlet_id) AS outlets_staffed, ROUND(AVG(salary), 0) AS avg_salary, ROUND(AVG(predicted_attrition_prob)*100, 1) AS avg_attrition_risk_pct FROM staff", False),
  (r"^(?:show |list |what are |which are )?(?:the )?(?:open |pending |critical |latest )+(?:tickets?|actions?|alerts?|approvals?)\W*$", *TICKETS, False),
 ],
 "Freight": [
  (r"(quotes?|pricing).*(need|needs|needing|awaiting|pending|waiting|require|requiring).*(approval|review|sign[- ]?off|attention)|(approval|review).*quotes?|quotes? (to|for) (approve|review)|quotes? pending", "Quotes that need a decision: drafts, submitted quotes and quotes with an open anomaly, hold or approval ticket.", "SELECT q.quote_id, q.shipment_id, q.customer_id, q.carrier, q.final_price, q.margin_pct, q.status FROM freight_quotes q WHERE q.status IN ('Draft', 'Submitted', 'On Hold') OR q.quote_id IN (SELECT target FROM agent_actions WHERE status IN ('open', 'proposed') AND type IN ('quote_approval', 'quote_anomaly', 'quote_hold')) ORDER BY q.margin_pct LIMIT 15", False),
  (r"(arriv|eta|due|deliver|reach|land).*\btoday\b", "Shipments due today (IST).", "SELECT shipment_id, origin_port, dest_port, carrier, status, eta, predicted_delay_risk FROM shipments WHERE substr(eta, 1, 10) = date('now', 'localtime') ORDER BY predicted_delay_risk DESC LIMIT 15", False),
  (r"(arriv|eta|due|deliver|reach|land).*\btomorrow\b", "Shipments due tomorrow (IST).", "SELECT shipment_id, origin_port, dest_port, carrier, status, eta, predicted_delay_risk FROM shipments WHERE substr(eta, 1, 10) = date('now', 'localtime', '+1 day') ORDER BY predicted_delay_risk DESC LIMIT 15", False),
  (r"(arriv|eta|due|deliver|reach|land).*(this week|next 7 days|coming week|next week)", "Shipments due in the next 7 days (IST).", "SELECT shipment_id, origin_port, dest_port, carrier, status, eta, predicted_delay_risk FROM shipments WHERE substr(eta, 1, 10) BETWEEN date('now', 'localtime') AND date('now', 'localtime', '+6 day') ORDER BY eta, predicted_delay_risk DESC LIMIT 15", False),
  (r"(?:customs|duty|tariff|duties).*(?:rules?|tariffs?|highest|all|list|show|electronics)|(?:customs duty|duty pct)", "Customs rules, highest duty first.", "SELECT chapter, goods, duty_pct, docs, restricted FROM customs_rules ORDER BY duty_pct DESC LIMIT 15", False),
  (r"^(which|list|show|what).*(delayed|late|behind schedule)|shipments? with (high )?delay risk", "Shipments with the highest delay risk.", "SELECT shipment_id, origin_port, dest_port, carrier, status, eta, predicted_delay_risk FROM shipments WHERE status LIKE '%elay%' OR predicted_delay_risk>=0.5 ORDER BY predicted_delay_risk DESC LIMIT 10", False),
  (r"(unreliable|least reliable|worst carrier|late carrier|poor carrier|carriers with (the )?lowest on-time)", "Carriers with the lowest on-time performance.", "SELECT name, rating, on_time_pct, avg_cost_index, risk_level FROM carriers ORDER BY on_time_pct ASC LIMIT 10", False),
  (r"(risky|risk|bad credit|poor credit).*(customer|client)|(customer|client).*(risk|credit)|customers with (highest )?credit risk", "Customers with the highest credit risk.", "SELECT customer_id, name, industry, priority_tier, credit_risk FROM customers ORDER BY credit_risk DESC LIMIT 10", False),
  (r"(storm|rough|dangerous|bad weather|severe|where is the weather worst)", "Ports with the roughest conditions.", "SELECT port_name, current_severity, forecast, wind_speed, wave_height FROM weather_risks ORDER BY wave_height DESC LIMIT 10", False),
  (r"(?:ports?|terminals?).*(?:dwell|waiting|delay)|(?:dwell|waiting).*(?:ports?|terminals?)|ports by dwell", "Ports with highest average dwell days.", "SELECT port_name, country, avg_dwell_days, congestion_index FROM ports ORDER BY avg_dwell_days DESC LIMIT 10", False),
  (r"quotes?.*(?:margin|low margin|margin below|unprofitable)", "Quotes with margin below 10%.", "SELECT quote_id, shipment_id, customer_id, carrier, final_price, margin_pct, status FROM freight_quotes WHERE margin_pct < 0.10 ORDER BY margin_pct ASC LIMIT 15", False),
  (r"(?:vessels?|ships?|voyages?).*(?:transit|moving|active|sea|tracking)", "Active vessels in transit.", "SELECT shipment_id, route_name, lat, lon, progress, speed_kn FROM vessels ORDER BY progress ASC LIMIT 15", False),
  (r"(?:shipments?|cargo).*(?:by|per) carrier|active shipments", "Active shipments by carrier.", "SELECT carrier, COUNT(*) AS active_shipments, ROUND(AVG(predicted_delay_risk), 2) AS avg_delay_risk FROM shipments GROUP BY carrier ORDER BY active_shipments DESC", False),
  (r"(?:congestion|dwell).*(?:by|per) country|country.*(?:congestion|dwell)", "Port congestion by country.", "SELECT country, COUNT(*) AS ports_count, ROUND(AVG(congestion_index), 2) AS avg_congestion, ROUND(AVG(avg_dwell_days), 1) AS avg_dwell FROM ports GROUP BY country ORDER BY avg_congestion DESC", False),
  (r"^(show |list |what are |which are )?(the )?(open |pending |critical |latest )+(tickets?|actions?|alerts?)\W*$", *TICKETS, False),
 ]}
def intent(kind, q, ids, scope=None, mask=False):
    if scope == "__UNASSIGNED__":
        return {"answer": "Access denied: no outlet is assigned to your account yet. Contact an Administrator.", "df": None, "sql": "", "complete": True}
    ql = q.lower().strip()
    if mask and kind == "Franchise" and re.search(r"\b(salar(?:y|ies)|wages?|payroll|compensation|pay\s*band|monthly\s*income)\b", ql):
        return {"answer": "Salary and personal compensation details are restricted to Admin, Franchise Owner, and Operations Manager roles.", "df": None, "sql": "", "complete": True}
    for pat, msg in UNSUPPORTED.get(kind, []):
        if re.search(pat, ql): return {"answer": msg, "df": None, "sql": "", "complete": True}
    for item in INTENTS.get(kind, []):
        if len(item) == 4: pat, title, sql, needs_id = item
        else: pat, title, sql = item; needs_id = False
        if not re.search(pat, ql): continue
        if needs_id and not ids: continue
        # Avoid letting generic place-less intents swallow city/state filtered questions
        if _places_in(q) and not needs_id and ("FROM staff" in sql or "FROM outlets" in sql) and "GROUP BY location" not in sql and "JOIN outlets o" not in sql:
            continue
        # Remove sensitive staff columns BEFORE querying when mask=True
        if mask and "FROM staff" in sql:
            if "AVG(salary)" in sql and "staff_count" in sql:
                return {"answer": "Salary and personal compensation details are restricted to Admin, Franchise Owner, and Operations Manager roles.", "df": None, "sql": "", "complete": True}
            sql = sql.replace("ROUND(AVG(salary), 0) AS avg_salary, ", "").replace(", salary", "").replace("name, ", "")
        params = (ids[0],) if needs_id else ()
        if scope:                                   # a scoped user (one outlet) only sees their own rows
            if needs_id:
                if ids[0] != scope: continue
            elif "FROM staff s JOIN outlets o" in sql and "GROUP BY s.outlet_id" in sql:
                sql = sql.replace("GROUP BY s.outlet_id", "WHERE s.outlet_id=? GROUP BY s.outlet_id", 1); params = (scope,)
            elif "outlet_id" in sql and " WHERE " not in sql and " GROUP BY" in sql and "FROM outlets" not in sql:
                sql = sql.replace(" GROUP BY", " WHERE outlet_id=? GROUP BY", 1); params = (scope,)
            elif "outlet_id" in sql and " WHERE " not in sql and " ORDER BY" in sql and "FROM outlets" not in sql:
                sql = sql.replace(" ORDER BY", " WHERE outlet_id=? ORDER BY", 1); params = (scope,)
            else: continue
        try: df = Q(sql, params)
        except Exception: continue
        if df is None or not len(df):
            return {"answer": f"No records found for: {title.rstrip('.')}.", "df": df if df is not None else None, "sql": sql, "complete": True}
        if needs_id: return {"answer": title.format(id=ids[0]) + f" **{df.iloc[0, 0]}**", "df": None, "sql": sql.replace("?", f"'{ids[0]}'")}
        return {"answer": title, "df": df, "sql": sql.replace("?", f"'{params[0]}'") if params else sql}
    return None
def goods_duty(kind, q):
    """Freight: 'customs duty on pharmaceuticals' -> the matching customs rule rows."""
    if kind != "Freight": return None
    m = re.search(r"\b(?:duty|duties|tariff|customs|restricted|documents?|docs)\b.*?\b(?:on|for|of|about)\s+([a-z][a-z ]{3,40})", q.lower())
    if not m: return None
    term = re.sub(r"\b(the|a|an|my|our|goods|cargo|shipments?|items?)\b", "", m.group(1)).strip(" ?.!")
    if len(term) < 4: return None
    like = "%" + term[:7] + "%"
    try: df = Q("SELECT chapter, goods, duty_pct, docs, restricted FROM customs_rules WHERE LOWER(goods) LIKE ? LIMIT 10", (like,))
    except Exception: return None
    if df is None or not len(df): return None
    return {"answer": f"Customs rules matching **{term}**: {len(df)} found.", "df": df, "sql": f"SELECT chapter, goods, duty_pct, docs, restricted FROM customs_rules WHERE LOWER(goods) LIKE '{like}'"}
SMALL = {
 "greet": "Hello! I'm your data copilot. I answer from live database queries, never from guesses. Ask a question, or say **briefing** for the key numbers.",
 "thanks": "You're welcome. Ask me anything else about your data.",
 "bye": "Goodbye! Come back any time.",
 "how": "I'm running well and ready for questions. What would you like to know about your data?",
 "who": "I'm the data copilot of this platform. I turn your question into a read-only SQL query on the live tables and show you the exact rows and the query. I do not use a language model, so I never invent numbers.",
}
def samples(kind):
    try:
        if kind == "Franchise": o = Q("SELECT outlet_id v FROM outlets ORDER BY outlet_id LIMIT 3").v.tolist(); return {"a": o[0], "b": o[1], "c": o[2]}
        sh = Q("SELECT shipment_id v FROM shipments ORDER BY shipment_id LIMIT 1").v.tolist(); q = Q("SELECT quote_id v FROM freight_quotes ORDER BY quote_id LIMIT 2").v.tolist()
        return {"a": sh[0], "b": q[0], "c": q[1]}
    except Exception: return {"a": "OUT-007", "b": "OUT-010", "c": "OUT-020"}
def help_text(kind):
    sm = samples(kind)
    if kind == "Franchise":
        g = {"Rank": ["Top 5 outlets by revenue", "Which stores have the lowest customer satisfaction?", "Worst audit scores"], "Count and average": ["How many staff work in Hyderabad?", "Average salary by role", "Total budget of social media campaigns"],
             "Explain": [f"Why is {sm['a']} flagged?", f"Tell me about {sm['b']}", f"Compare {sm['a']} and {sm['b']}"], "Operations": ["Which items are below reorder level?", "Which staff are most likely to leave?", "Open tickets by severity"], "Overview": ["Briefing", "How is inventory holding up?"]}
    else:
        g = {"Rank": ["Top 5 carriers by on-time", "Which ports are most congested?", "Cheapest carriers"], "Count and average": ["How many shipments are delayed?", "Average margin by carrier", "Total quote value"],
             "Explain": [f"Tell me about {sm['a']}", f"Compare {sm['b']} and {sm['c']}", "Mumbai to Singapore 50 t electronics: days, cost and best route"], "Operations": ["Quotes with margin below 10%", "Where is the weather worst?", "Customs duty for electronics"], "Overview": ["Briefing", "Which shipments are at highest delay risk?"]}
    return "**What I can do**\n\n" + "\n".join(f"- **{k}:** " + " · ".join(f"*{x}*" for x in v) for k, v in g.items()) + "\n\nI understand typos, follow-ups (*and OUT-010?*, *top 10 instead*, *what about Mumbai*), and I can show the SQL behind any answer."
# ------------------------------------------------------------------ presentation
def chart_block(df):
    if df is None or len(df) < 2 or len(df) > 40: return None
    lab = next((c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c])), None)
    num = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c]) and not re.search(r"(^id$|_id$|lat|lon|^rank$)", c)]
    if not lab or not num: return None
    c = num[0]; d = df[[lab, c]].dropna().head(15)
    if len(d) < 2: return None
    d = d.iloc[::-1]
    opt = B.bar(d[lab].astype(str).tolist(), {c.replace("_", " "): d[c].astype(float).round(3).tolist()}, horizontal=True)
    return B.chart(opt, title=c.replace("_", " ").title() + " by " + lab.replace("_", " "), h=max(180, 34 * len(d) + 60), open={"bar": True} if "id" in lab else None, key="cp_" + c)
def suggestions(kind, q, res, ids):
    df = res.get("df"); out = list(res.get("sugg") or [])
    first = None
    if df is not None and len(df):
        fcol = None
        for c in df.columns:
            if re.search(r"(^|_)id$", c) and str(df[c].iloc[0]).upper().startswith(("OUT-", "SHP-", "QTE-", "CAR-", "PORT-", "CUST-")): first = str(df[c].iloc[0]); fcol = c; break
        if first and kind == "Franchise" and first.startswith("OUT-"): out += [f"Why is {first} flagged?", f"Tell me about {first}"]
        elif first: out += [f"Tell me about {first}"]
        if len(df) >= 2 and first and len(df) > 1:
            second = str(df[fcol].iloc[1]); out.append(f"Compare {first} and {second}")
        if not TOPN.search(q) and len(df) >= 5: out.append("Top 10 instead")
    elif ids and kind == "Franchise" and ids[0].startswith("OUT-"): out += [f"Why is {ids[0]} flagged?", f"Which items are below reorder level in {ids[0]}?"]
    if not out: out = ["Briefing"]
    seen, r = set(), []
    for x in out:
        if x not in seen and x.lower() != q.lower(): seen.add(x); r.append(x)
    return r[:4]
# ------------------------------------------------------------------ logging / feedback
def _db():
    c = sqlite3.connect(DB_PATH, timeout=30); c.execute("PRAGMA journal_mode=WAL;")
    c.execute("CREATE TABLE IF NOT EXISTS copilot_unanswered(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, q TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS copilot_feedback(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, q TEXT, helpful INT)")
    c.execute("CREATE TABLE IF NOT EXISTS copilot_log(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, q TEXT, route TEXT, ms INT)"); return c
def _log_unanswered(q):
    try:
        with _db() as c: c.execute("INSERT INTO copilot_unanswered(ts,q) VALUES(datetime('now'),?)", (q[:300],))
    except Exception: pass
def log_turn(q, route, ms=0):
    """Every question is logged with the route that answered it: chat, exact (SQL), agents+llm, unanswered. Feeds the Copilot insights page."""
    try:
        with _db() as c: c.execute("INSERT INTO copilot_log(ts,q,route,ms) VALUES(?,?,?,?)", (datetime.datetime.now().isoformat(timespec="seconds"), (q or "")[:300], route, int(ms)))
    except Exception: pass
def insights():
    with _db() as c:
        one = lambda sql: (c.execute(sql).fetchone() or [0])[0] or 0
        out = {"total": one("SELECT COUNT(*) FROM copilot_log"), "avg_ms": one("SELECT AVG(ms) FROM copilot_log WHERE route='exact'"), "up": one("SELECT COUNT(*) FROM copilot_feedback WHERE helpful=1"), "down": one("SELECT COUNT(*) FROM copilot_feedback WHERE helpful=0")}
        out["routes"] = c.execute("SELECT route, COUNT(*) n FROM copilot_log GROUP BY route ORDER BY n DESC").fetchall()
        out["unanswered"] = c.execute("SELECT q, COUNT(*) n, MAX(ts) last FROM copilot_log WHERE route='unanswered' GROUP BY q ORDER BY n DESC, last DESC LIMIT 25").fetchall()
        out["recent"] = c.execute("SELECT ts, q, route, ms FROM copilot_log ORDER BY id DESC LIMIT 40").fetchall()
        out["down_q"] = c.execute("SELECT ts, q FROM copilot_feedback WHERE helpful=0 ORDER BY id DESC LIMIT 20").fetchall()
    return out
def feedback(q, helpful):
    with _db() as c: c.execute("INSERT INTO copilot_feedback(ts,q,helpful) VALUES(datetime('now'),?,?)", (q[:300], 1 if helpful else 0))
def unanswered(n=50):
    with _db() as c: return [{"ts": a, "q": b, "times": k} for a, b, k in c.execute("SELECT max(ts), q, COUNT(*) FROM copilot_unanswered GROUP BY q ORDER BY COUNT(*) DESC, max(ts) DESC LIMIT ?", (n,))]
def suggest(prefix, examples, n=7):
    p = prefix.strip().lower()
    if len(p) < 2: return []
    V = _vocab(); kind = _kind(); pool = list(examples)
    for t, (syn, idc, cols, met) in QA.TABLES[kind].items():
        if t == "agent_actions": continue
        nm = syn[0]; pool += [f"How many {nm}s are there?", f"Top 10 {nm}s"]
        if met: pool += [f"Which {nm} has the highest {met.replace('_', ' ')}?", f"Which {nm} has the lowest {met.replace('_', ' ')}?", f"Average {met.replace('_', ' ')}"]
    pool += ["Briefing", "What can you do?", f"Compare {samples(kind)['b' if kind != 'Franchise' else 'a']} and {samples(kind)['c' if kind != 'Franchise' else 'b']}"]
    words = p.split(); sc = []
    for x in pool:
        xl = x.lower(); s = (3 if xl.startswith(p) else 0) + sum(1 for w in words if w in xl)
        if s >= max(1, len(words) - 1) and (p in xl or s == len(words)): sc.append((-s, len(x), x))
    r = [x for _, _, x in sorted(set(sc))][:n]
    if len(words) == 1 and len(p) >= 3:
        for v in V["corpus"]:
            if v.lower().startswith(p) and len(r) < n: r.append("Tell me about " + v)
    return r
# ------------------------------------------------------------------ main entry (used by the full app)
SENS = ("salary", "age")
def _mask(df, mask):
    if df is None or not mask: return df
    drop = [c for c in df.columns if c in ("salary", "age")] + (["name"] if "staff_id" in df.columns else [])
    return df.drop(columns=drop, errors="ignore")
_SAL_RE = re.compile(r"\b(salar(?:y|ies)|wages?|payroll|compensation|pay\s*band|monthly\s*income)\b", re.I)
_OOD_PAT = re.compile(r"\b(stock\s+price|share\s+price|stock\s+market|sensex|nifty|nasdaq|nyse|bse|nse|ipo|bitcoin|crypto(?:currency)?|ethereum|mutual\s+funds?|exchange\s+rate|forex|ipl|cricket|fifa|world\s+cup|match\s+score|virat|dhoni|bollywood|hollywood|netflix|prime\s+minister|president|election|capital\s+of|who\s+invented|recipe\s+for)\b", re.I)
_INDOMAIN_ANCHOR = re.compile(r"\b(OUT-\d+|STF-\d+|outlet|outlets|franchise|sku|skus|reorder|safety\s+stock|fssai|haccp|audit|audits|attrition|pos\s+feed|inventory|store\s+manager|csat|franchise\s+owner|royalty|freight|shipment|customs|port)\b", re.I)
def is_out_of_domain(q):
    q = (q or "").strip()
    return bool(_OOD_PAT.search(q) and not _INDOMAIN_ANCHOR.search(q))
_POL_CUE = re.compile(r"\b(what is safety stock|safety stock\b.*\brequired|how much safety stock|when\s+(?:do i|should i|should we|is a|does a|must)\b.*\breorder|what happens\s+(?:when|if)\b|rolling sentiment|service recovery|mystery shopper|corrective action plan|cold storage|deep freezer|temperature requirement|royalty percentage|overtime\b.*\bapproval|food\s*safety|fssai|haccp|fefo|fifo|posh|gratuity|maternity|policy|policies|procedure|guidelines?|requirements?|standards?|checklist|explain|define|meaning)\b", re.I)
_LIVE_DATA_CUE = re.compile(r"\b(which\s+(?:outlets?|stores?|items?|products?|skus?|staff|employees?|audits?|campaigns?|reviews?)|list\b|show\s+me\b|show\s+\w+|how\s+many\b|top\s+\d+|bottom\s+\d+|right\s+now|currently|today|yesterday|this\s+week|last\s+\d+\s+days?|below\s+safety\s+stock|OUT-\d+|STF-\d+)\b", re.I)
def is_policy_rule_q(q):
    q = (q or "").strip()
    return bool(_POL_CUE.search(q) and not _LIVE_DATA_CUE.search(q))
def _is_ambiguous_followup(fnote):
    return isinstance(fnote, str) and (fnote.startswith("__AMBIGUOUS__:") or fnote == "__MISSING_ENTITY__")
def prepare(kind, raw, sid, dom, dec_fn, examples, scope=None, mask=False):
    """Everything that happens BEFORE the heavy pipeline.
    Returns (direct, q2, res, notes, ids): direct = an instant reply (small talk, help, show-SQL, refusal) or None;
    q2 = the question after spelling repair and follow-up resolution; res = an exact SQL answer from a smart intent or None."""
    s = session(sid or "default"); raw = (raw or "").strip()[:800]
    def D(text, **k): return {"text": text, "sql": k.pop("sql", ""), **k}
    if not raw: return D("Type a question about your data, or say **briefing**.", sugg=["Briefing", "What can you do?"]), raw, None, [], []
    if GREET.match(raw): return D(SMALL["greet"], sugg=["Briefing", "What can you do?"] + examples[:1]), raw, None, [], []
    if BYE.match(raw): return D(SMALL["bye"]), raw, None, [], []
    if THANKS.match(raw): return D(SMALL["thanks"], sugg=["Briefing"]), raw, None, [], []
    if HOWARE.search(raw) and len(raw.split()) < 7: return D(SMALL["how"], sugg=["Briefing"]), raw, None, [], []
    if WHO.search(raw): return D(SMALL["who"], sugg=["What can you do?", "Briefing"]), raw, None, [], []
    if TIME.search(raw) and len(raw.split()) < 8:
        n = datetime.datetime.now(); return D(f"It is **{n:%A, %d %B %Y}**, **{n:%I:%M %p} IST** (India Standard Time).", sugg=["Briefing"]), raw, None, [], []
    if HELP.match(raw): return D(help_text(kind), sugg=["Briefing"] + examples[:2]), raw, None, [], []
    if scope == "__UNASSIGNED__":
        return D("Access denied: no outlet is assigned to your account yet. Contact an Administrator to assign an outlet scope.", sugg=["What can you do?"], route="denied"), raw, None, [], []
    if SHOWSQL.search(raw) and s["sql"]: return D("This is the exact query behind my last answer:\n\n```sql\n" + s["sql"] + "\n```", sql=s["sql"]), raw, None, [], []
    fixed, changes = correct(raw)
    if is_out_of_domain(raw) or is_out_of_domain(fixed):
        return D("I do not have that information. I can only answer questions using your FranchiseOps data and internal policy documents.", sugg=["Briefing"] + examples[:2], route="unanswered"), fixed, None, [], []
    notes = []
    if changes: notes.append("Spelling: " + ", ".join(f"{a} -> {b}" for a, b in changes))
    if mask and kind == "Franchise" and (_SAL_RE.search(fixed) or (re.search(r"\b(pay|age|earn\w*|paid)\b", fixed, re.I) and re.search(r"\b(staff|employees?|workers?|people|team|role)\b", fixed, re.I))):
        return D("Salary and personal details are visible to the Admin, Franchise Owner and Operations roles only.", sugg=["Briefing"], route="denied"), fixed, None, notes, []
    try: _pre_t = taught_match(raw) or (taught_match(fixed) if fixed != raw else None)
    except Exception: _pre_t = None
    if _pre_t and not (s.get("q") and PRON.search(raw.strip()) and len(raw.split()) <= 6):
        return D(_pre_t["answer"] + "\n\n**Source:** taught answer, added by " + str(_pre_t["by"]) + " on " + str(_pre_t["when"])[:10], sugg=["Briefing"] + examples[:1], route="taught"), raw, None, notes, []
    q2, fnote = contextualize(fixed, s)
    if isinstance(fnote, str) and fnote.startswith("__AMBIGUOUS__:"):
        opts = fnote.split(":", 1)[1]
        return D(f"Multiple entities were referenced in the previous result ({opts}). Please specify which outlet or entity ID you mean.", route="chat"), fixed, None, notes, []
    if fnote == "__MISSING_ENTITY__" and not is_policy_rule_q(fixed):
        return D("Please specify which outlet or entity ID (for example OUT-007) you want me to look up.", route="chat"), fixed, None, notes, []
    if fnote == "__MISSING_ENTITY__":
        q2, fnote = fixed, None
    if fnote and fnote != fixed: notes.append("Follow-up understood as: " + fnote)
    ids = [i.upper() for i in ID_RE.findall(q2)]; res = None
    if mask and kind == "Franchise" and (_SAL_RE.search(q2) or (re.search(r"\b(pay|age|earn\w*|paid)\b", q2, re.I) and re.search(r"\b(staff|employees?|workers?|people|team|role)\b", q2, re.I))):
        return D("Salary and personal details are visible to the Admin, Franchise Owner and Operations roles only.", sugg=["Briefing"], route="denied"), q2, None, notes, ids
    try: _t = taught_match(q2) if q2 != raw else None
    except Exception: _t = None
    if _t: return D(_t["answer"] + "\n\n**Source:** taught answer, added by " + str(_t["by"]) + " on " + str(_t["when"])[:10], sugg=["Briefing"] + examples[:1], route="taught"), raw, None, notes, []
    if is_policy_rule_q(q2):
        return None, q2, None, notes, ids
    if scope:                                              # a scoped user (one outlet): strictly scoped intents/profile/child tables
        try:
            r0 = intent(kind, q2, ids, scope, mask=mask)
            if r0 is None and len(ids) == 1 and scoped(kind, ids[0], q2, scope=scope, mask=mask) is not None and not re.search(r"\b(why|flag|risk|reason|explain)\b", q2, re.I):
                r0 = scoped(kind, ids[0], q2, scope=scope, mask=mask)
            elif r0 is None and len(ids) == 1 and len(q2.split()) <= 6 and not re.search(r"\b(why|flag|risk|reason|explain)\b", q2, re.I):
                r0 = profile(kind, ids[0], scope=scope, mask=mask)
        except Exception: r0 = None
        if r0 is not None:
            r0["df"] = _mask(r0.get("df"), mask); r0["complete"] = True
            if mask and r0.get("answer") and "salary=" in r0["answer"]: r0["answer"] = re.sub(r"salary=[^;\n]*;?\s*", "", r0["answer"])
        return None, q2, r0, notes, ids
    if mask and any(i.startswith(("STF", "EMP")) for i in ids): return None, q2, None, notes, ids
    try:
        if ids: res = intent(kind, q2, ids, mask=mask)
        if res is not None: pass
        elif BRIEF.search(q2) and not ids and len(q2.split()) < 9: res = briefing(kind, dec_fn(), dom)
        elif len(ids) >= 2 and COMPARE.search(q2): res = compare(ids, scope=scope, mask=mask)
        elif len(ids) == 1 and scoped(kind, ids[0], q2, scope=scope, mask=mask) is not None and not re.search(r"\b(why|flag|risk|reason|explain)\b", q2, re.I): res = scoped(kind, ids[0], q2, scope=scope, mask=mask)
        elif len(ids) == 1 and len(q2.split()) <= 6 and not re.search(r"\b(why|flag|risk|reason|explain)\b", q2, re.I): res = profile(kind, ids[0], scope=scope, mask=mask)
        if res is None and not ids: res = intent(kind, q2, ids, mask=mask) or goods_duty(kind, q2)
    except Exception as e:
        import sys; print("copilot_pro failed:", repr(e), file=sys.stderr); res = None
    if res is not None:
        res["df"] = _mask(res.get("df"), mask); res["complete"] = True
        if mask and res.get("answer") and "salary=" in res["answer"]: res["answer"] = re.sub(r"salary=[^;\n]*;?\s*", "", res["answer"])
    return None, q2, res, notes, ids
def decorate(kind, sid, q2, res, ids):
    """After an exact answer exists: remember it (for follow-ups, CSV and show-SQL) and build the chart and the suggestion chips."""
    s = session(sid or "default"); df = res.get("df")
    if isinstance(df, pd.DataFrame):
        df = df.drop(columns=[c for c in ("salary", "age") if c in df.columns], errors="ignore")
    s["q"] = q2; s["sql"] = res.get("sql", ""); s["df"] = df; s["turns"] += 1
    if len(ids) == 1:
        s["ids"] = [ids[0]]; s["ambiguous_ids"] = []
    elif len(ids) >= 2:
        s["ids"] = []; s["ambiguous_ids"] = list(ids[:4])
    elif isinstance(df, pd.DataFrame) and len(df) >= 2 and "outlet_id" in df.columns:
        s["ids"] = []; s["ambiguous_ids"] = df["outlet_id"].head(5).astype(str).tolist()
    elif not ids:
        # Leave single-entity follow-up empty when returning a city/aggregate without a unique entity
        if not (isinstance(df, pd.DataFrame) and len(df) == 1 and "outlet_id" in df.columns):
            s["ids"] = []; s["ambiguous_ids"] = []
        else:
            s["ids"] = [str(df["outlet_id"].iloc[0])]; s["ambiguous_ids"] = []
    cb = None if res.get("nochart") else chart_block(df)
    return (B.clean(cb) if cb else None), suggestions(kind, q2, res, ids), bool(df is not None and len(df))
_KQ = re.compile(r"\b(what is|what are|what's|how do|how to|how should|how can|policy|procedure|rules?|explain|define|meaning|difference|steps|guidelines?|requirements?|process|checklist|standards?|why do|who is responsible)\b", re.I)
_SW = set("what is are the a an of to in on for and or how do does should can i we you my our your with about this that these those why who when which be it its into per".split())
def _sentences(text):
    t = re.sub(r"\s+", " ", text or "").strip()
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", t) if len(x.strip()) > 25]
def _short(x, n=28):
    w = x.split(); return x if len(w) <= n else " ".join(w[:n]).rstrip(",;:") + "..."
def src_label(h):
    s = str(h.get("source") or "").replace("\\", "/"); s = s.rsplit("/", 1)[-1] if "/" in s and not s.startswith("http") else s
    return f"{h.get('title', 'Document')}" + (f" · {s[:60]}" if s and s != h.get("title") else "")
def sources_block(hits, cited=None):
    """Numbered source list that matches the [n] markers in the answer."""
    ids = sorted(cited) if cited else list(range(1, min(len(hits), 3) + 1))
    rows = [f"[{n}] {src_label(hits[n - 1])}" + (f" (match {hits[n - 1]['score']:.2f})" if isinstance(hits[n - 1].get("score"), (int, float)) else "") for n in ids if 1 <= n <= len(hits)]
    return ("**Sources**\n" + "\n".join(rows)) if rows else ""
def finish(ans, hits, max_points=3):
    """Tidy an LLM answer: Answer line, up to 3 numbered points, optional Next step; every cited [n] is listed in a Sources block."""
    ans = (ans or "").strip()
    if not ans: return ans
    lines = [l.rstrip() for l in ans.split("\n") if l.strip()]
    head = [l for l in lines if not re.match(r"\s*(\d{1,2}[.)]|[-*•])\s", l) and not l.lower().lstrip("* ").startswith("next step")][:2]
    pts = [l for l in lines if re.match(r"\s*(\d{1,2}[.)]|[-*•])\s", l)][:max_points]
    nxt = [l for l in lines if l.lower().lstrip("* ").startswith("next step")][:1]
    pts = [re.sub(r"^\s*(\d{1,2}[.)]|[-*•])\s*", f"{i}. ", l) for i, l in enumerate(pts, 1)]
    body = "\n".join(head + pts + nxt)
    cited = {int(x) for x in re.findall(r"\[(\d{1,2})\]", body) if 1 <= int(x) <= len(hits or [])}
    sb = sources_block(hits, cited) if hits and cited else ""
    return body + (("\n\n" + sb) if sb else "")
def kb_answer(q, hits, max_points=3):
    """No GPU model needed: a short, ordered answer built from the best sentences of the best passages, every line cited, then the Sources block. None when the passages do not match."""
    if not hits or not (_KQ.search(q) or is_term_q(q) or is_policy_rule_q(q)): return None
    terms = {w for w in re.findall(r"[a-z]{3,}", q.lower()) if w not in _SW and w not in _S3}
    if not terms: return None
    key0 = {w for w in terms if w not in _GEN and w.rstrip("s") not in _GEN}
    _gen = {"policy", "policies", "customer", "customers", "rule", "rules", "process", "standard", "guide", "tell", "about", "explain", "describe", "limit", "limits", "when", "what", "happens", "need", "required"}
    key = {w.rstrip("s") for w in terms - _gen} or terms
    _how = bool(re.match(r"\s*(how|what (should|do|to|happens)|steps|when)", q.lower()))
    cand = []
    # Prefer authoritative policy/SOP docs; avoid pulling unrelated secondary Taught snippets when doc [1] already fits strongly
    for n, h in enumerate(hits[:4], 1):
        is_taught = str(h.get("title") or "").startswith("Taught: ")
        if n > 1 and is_taught:
            continue
        body = (h.get("title", "") + " " + h.get("text", "")).lower()
        if sum(1 for w in (key0 or terms) if w in body) < min(2, len(key0 or terms)): continue
        for k, sen in enumerate(_sentences(h.get("text", ""))):
            sen_l = sen.lower()
            focus_hits = sum(1 for w in key if w in sen_l)
            if not focus_hits:
                continue
            sc = focus_hits * 2.2 + sum(0.5 for w in terms - set(key) if w in sen_l) + (0.4 if re.search(r"\d", sen) else 0) + (1.5 if _how and re.search(r"\b(must|should|escalat|recover|call-?back|review|within|trigger|approv|follow|enters|raised|stays|below|above)\b", sen_l) else 0) - k * 0.12 - (n - 1) * 0.6
            if sc > 0: cand.append((sc, n, k, sen))
    if not cand: return None
    cand.sort(key=lambda x: -x[0])
    lead = cand[0]
    if lead[0] < 2.2: return None
    min_rel = max(2.2, lead[0] * 0.5)
    rest_cand = [c for c in cand[1:] if c[0] >= min_rel and c[1] == lead[1]][:max_points]
    if not rest_cand:
        rest_cand = [c for c in cand[1:] if c[0] >= max(2.8, lead[0] * 0.65)][:max_points]
    picked_rest = sorted(rest_cand, key=lambda x: (x[1], x[2]))
    out = [f"**Answer:** {_short(lead[3], 48)} [{lead[1]}]"] + [f"{i}. {_short(c[3], 36)} [{c[1]}]" for i, c in enumerate(picked_rest, 1)]
    cited = {lead[1]} | {c[1] for c in picked_rest}
    return "\n".join(out) + "\n\n" + sources_block(hits, cited)
def relevant(q, hits, need=2):
    """Keep only retrieved passages that really share content words with the question (so a plain SQL question does not show unrelated sources)."""
    terms = {w for w in re.findall(r"[a-z]{3,}", q.lower()) if w not in _SW and w not in _S3}
    if not terms: return []
    key = {w for w in terms if w not in _GEN and w.rstrip("s") not in _GEN}
    if _KQ.search(q) and key: terms, need = key, min(2, len(key))      # generic words (policy, process, outlet...) do not count as evidence
    else: need = 2 if _KQ.search(q) else 3
    out = []
    for h in hits:
        txt = (h.get("title", "") + " " + h.get("text", "")).lower()
        if sum(1 for w in terms if w in txt) >= min(need, len(terms)): out.append(h)
    return out
# ------------------------------------------------------------------ teaching: answers added by the admin / interns for questions the Copilot could not answer
def _tdb():
    c = _db(); c.execute("CREATE TABLE IF NOT EXISTS copilot_taught(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, q TEXT, answer TEXT, keywords TEXT, by TEXT)"); return c
def _tk(x):
    return {w[:-1] if len(w) > 4 and w.endswith("s") else w for w in re.findall(r"[a-z0-9]{3,}", (x or "").lower()) if w not in _SW and w not in {"the", "and", "for", "are", "you", "can", "how", "what", "who", "why", "this", "that", "with", "does", "from", "our", "any"}}
_S3 = {"the", "for", "and", "are", "you", "can", "its", "get", "any", "has", "was", "not", "our", "all", "out", "off", "use", "new", "low", "high", "per", "why", "who", "how"}
_GEN = set("outlet outlets franchise franchises staff store stores employee employees shipment shipments freight carrier carriers port ports quote quotes customs route routes company new need needed policy policies process procedure rules steps guidelines guideline requirements requirement checklist standard standards explain define meaning difference tell about give show list which have there their each every between using used make made take work works working please currently current right data highest lowest best worst most least average total count many much more less than want know like also only just over under after before".split())
_FRAMING_WORDS = {"the", "for", "and", "are", "you", "can", "its", "get", "any", "has", "was", "not", "our", "all", "out", "off", "use", "yesterday", "today", "price", "right", "now", "needs", "need", "immediate", "immediately", "product", "products", "item", "items", "below", "under", "above", "over", "safety"}
def weak_match(q, res):
    """True when the question's specific content words are missing or barely matched against an unfiltered generic SELECT dump."""
    ql = (q or "").lower()
    if is_out_of_domain(ql):
        return True
    kt = [w for w in re.findall(r"[a-z]{3,}", ql) if w not in _SW and w not in _GEN and w not in _FRAMING_WORDS]
    if not kt: return False
    df = res.get("df"); sql_str = str(res.get("sql", "")); hay = str(res.get("answer", "")) + " " + sql_str
    try: hay += " " + " ".join(map(str, df.columns)) + " " + df.head(5).to_string()
    except Exception: pass
    toks = set(re.findall(r"[a-z]+", hay.lower()))
    def seen(w): return w in toks or w.rstrip("s") in toks or (w == "csat" and "satisfaction" in toks) or (len(w) >= 6 and any(t.startswith(w[:5]) for t in toks))
    matched = sum(1 for w in kt if seen(w))
    if matched == 0:
        return True
    # Only flag raw unfiltered SELECT ... FROM ... table dumps that leave >= 2 non-framing content words completely unmatched
    is_raw_select = sql_str.strip().upper().startswith("SELECT ")
    if is_raw_select and "WHERE" not in sql_str.upper() and "GROUP BY" not in sql_str.upper() and len(kt) >= 3 and (len(kt) - matched) >= 2:
        return True
    return False
def teach(q, answer, keywords="", by="admin"):
    """Save a question + the answer you want. It is matched (also for rephrased versions) before the other layers, and indexed into the knowledge base."""
    q = (q or "").strip()[:300]; answer = (answer or "").strip()[:3000]
    if len(q) < 4 or len(answer) < 10: return None
    with _tdb() as c:
        old = c.execute("SELECT id FROM copilot_taught WHERE lower(q)=lower(?)", (q,)).fetchone()
        if old: c.execute("UPDATE copilot_taught SET answer=?, keywords=?, by=?, ts=? WHERE id=?", (answer, (keywords or "")[:300], by, datetime.datetime.now().isoformat(timespec="seconds"), old[0])); tid = old[0]
        else: tid = c.execute("INSERT INTO copilot_taught(ts,q,answer,keywords,by) VALUES(?,?,?,?,?)", (datetime.datetime.now().isoformat(timespec="seconds"), q, answer, (keywords or "")[:300], by)).lastrowid
    try:
        import rag as _rg; _rg.delete_doc("Taught: " + q[:80], None); _rg.add("Taught: " + q[:80], "Taught answer (added by " + by + ")", q + "\n" + answer + ("\nKeywords: " + keywords if keywords else ""), None)
    except Exception: pass
    return tid
def taught_rows():
    with _tdb() as c: return [{"id": a, "when": b, "question": q, "answer": an, "keywords": k, "by": by} for a, b, q, an, k, by in c.execute("SELECT id, ts, q, answer, keywords, by FROM copilot_taught ORDER BY id DESC")]
def taught_del(i):
    with _tdb() as c:
        r = c.execute("SELECT q FROM copilot_taught WHERE id=?", (i,)).fetchone(); c.execute("DELETE FROM copilot_taught WHERE id=?", (i,))
    if r:
        try: import rag as _rg; _rg.delete_doc("Taught: " + r[0][:80], None)
        except Exception: pass
    return bool(r)
_LIVE_TAUGHT_GUARD = re.compile(r"\b(OUT-\d+|STF-\d+|EMP-\d+|right now|today|yesterday|this week|last \d+ days?|top \d+|bottom \d+|which outlets|how many .+\bin\b)\b", re.I)
def taught_match(q):
    if _LIVE_TAUGHT_GUARD.search(q or ""):
        return None
    ql = (q or "").strip().lower()
    qt = _tk(q)
    if not qt: return None
    best, bs = None, 0.0
    try: rows = taught_rows()
    except Exception: return None
    for r in rows:
        if r["question"].strip().lower() == ql: return r
        rk = _tk(r["keywords"]); rq = _tk(r["question"]); tt = rq | rk; inter = len(qt & tt)
        if inter < min(2, len(qt)): continue
        sc = inter / len(qt | rq)
        # Support genuine multi-word keyword-phrase lookups (e.g. "bi-weekly pest control kitchen hygiene")
        if inter >= 3 and rk:
            q_cov = inter / len(qt)
            phrases = [p.strip().lower() for p in (r.get("keywords") or "").split(",") if len(p.strip()) >= 8]
            phrase_hit = any(p in ql and len(qt & _tk(p)) >= 2 for p in phrases)
            if phrase_hit and q_cov >= 0.55:
                sc = max(sc, 0.72 + 0.2 * q_cov)
        if sc > bs: best, bs = r, sc
    return best if best and bs >= 0.6 else None
def backlog(n=300):
    """Distinct questions that went unanswered (not yet taught), most asked first."""
    with _db() as c: rows = c.execute("SELECT q, COUNT(*) n, MAX(ts) last FROM (SELECT q, ts FROM copilot_log WHERE route IN ('unanswered','weak') UNION ALL SELECT q, ts FROM copilot_feedback WHERE helpful=0) GROUP BY lower(q) ORDER BY n DESC, last DESC LIMIT ?", (n,)).fetchall()
    return [{"question": q, "times": k, "last_asked": str(l).replace("T", " ")} for q, k, l in rows if not taught_match(q)]
def teach_stats():
    with _db() as c:
        tot = c.execute("SELECT COUNT(DISTINCT lower(q)) FROM (SELECT q FROM copilot_log WHERE route IN ('unanswered','weak') UNION ALL SELECT q FROM copilot_feedback WHERE helpful=0)").fetchone()[0]
    return {"found": tot, "open": len(backlog(500)), "taught": len(taught_rows())}
def sane(t):
    """False for degenerate model output (only quotes/newlines, repeated tokens, foreign-script noise)."""
    t = (t or "").strip()
    if len(t) < 8: return False
    core = re.sub(r"\s", "", t)
    if sum(c.isascii() and c.isalnum() for c in core) < 0.55 * len(core): return False
    ws = re.findall(r"[A-Za-z]{2,}", t)
    if len(ws) < 3 or len(set(w.lower() for w in ws)) < 3: return False
    if re.search(r"(.{1,6})\1{5,}", t): return False
    return True
_DATA_WORDS = re.compile(r"\b(outlets?|stores?|sales|revenue|stock|inventory|staff|attrition|shipments?|ports?|vessels?|quotes?|carriers?|customers?|campaigns?|audits?|tickets?|approvals?|agents?|risk|health|top|bottom|how many|count|average|total|list|show)\b", re.I)
def is_term_q(q):
    """A bare term or very short phrase with no data words (FSSAI, HACCP, demurrage): look it up in the documents, skip the agents."""
    w = re.findall(r"[A-Za-z][A-Za-z0-9\-]*", q or "")
    return 1 <= len(w) <= 4 and not re.search(r"\d", q or "") and not _DATA_WORDS.search(q or "")
def is_knowledge_q(q): return bool(_KQ.search(q) or is_policy_rule_q(q))
def unanswered_note(raw): _log_unanswered(raw)
def respond(kind, q, sid, dom, dec_fn, examples):
    """Standalone version (used by the lite app): prepare, then the exact engine only."""
    t0 = time.time(); ms = lambda: round((time.time() - t0) * 1000)
    direct, q2, res, notes, ids = prepare(kind, q, sid, dom, dec_fn, examples)
    if direct: log_turn(q, "chat", ms()); yield {"ev": "final", "ms": ms(), **direct}; return
    if notes: yield {"ev": "note", "text": " · ".join(notes)}
    try:
        if res is None:
            res = goods_duty(kind, q2) or AN.answer(kind, q2, None, dec_fn(), dom) or QA.answer(kind, q2, None, None)
            if res and res.get("answer") and weak_match(q, res): res = None
    except Exception as e:
        import sys; print("copilot_pro failed:", repr(e), file=sys.stderr); res = None
    if not res or not res.get("answer"):
        _log_unanswered(q); log_turn(q, "unanswered", ms())
        yield {"ev": "final", "text": "I do not know.\n\nI could not compute an exact answer to that from the tables. Every number must come from SQL; when unsure I say I do not know.\n\nYou could try:\n" + "\n".join("- " + e for e in examples[:4]) + "\n\nOr say **what can you do**.", "sql": "", "ms": ms(), "sugg": ["What can you do?", "Briefing"]}; return
    cb, sg, has = decorate(kind, sid, q2, res, ids); df = res.get("df"); log_turn(q, "exact", ms())
    yield {"ev": "exact", "sql": res.get("sql", ""), "rows": 0 if df is None else len(df)}
    if cb: yield {"ev": "chart", "block": cb}
    tbl = (QA.md(df) if df is not None else "") + (("\n\n" + res["extra"]) if res.get("extra") else "")
    ans = res["answer"] + (("\n\n" + tbl) if tbl else "")
    yield {"ev": "final", "text": ans, "sql": res.get("sql", ""), "ms": ms(), "sugg": sg, "rows": 0 if df is None else len(df)}
def reset_teach_data():
    with _db() as c:
        c.execute("DELETE FROM copilot_log WHERE route IN ('unanswered','weak')")
        c.execute("DELETE FROM copilot_unanswered")
        c.execute("DELETE FROM copilot_feedback WHERE helpful=0")
    with _tdb() as c:
        c.execute("DELETE FROM copilot_taught")
    try:
        import rag as _rg
        _rg._db().execute("DELETE FROM kb_chunks WHERE title LIKE 'Taught: %'")
        _rg._VER[0] += 1
    except Exception: pass
    return True