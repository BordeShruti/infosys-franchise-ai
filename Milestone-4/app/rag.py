"""Hybrid RAG: BM25 (own implementation) + dense embeddings (GPU) fused with Reciprocal Rank Fusion, then a cross-encoder reranker. Persistent chunk store in SQLite,\nsample policy pack per app (kb_pack.py), live-data retrieval over tickets and feedback, import/export and a recall@k evaluator."""
import re, io, os, json, math, base64, sqlite3, threading, time, collections, hashlib
import numpy as np
import gpu
BUILTIN_KB = [
    {
        "title": "FSSAI Food Safety Compliance & Licensing Guidelines 2024",
        "source": "FSSAI Guidelines 2024",
        "text": "FSSAI (Food Safety and Standards Authority of India) is the statutory body under the Ministry of Health & Family Welfare, Government of India. All food business operators (FBOs), franchise outlets, and commercial kitchens must hold a valid FSSAI license/registration. Outlets must maintain strict hygiene ratings, display FSSAI license numbers on billing receipts, conduct biannual food sample testing, adhere to temperature controls (cold storage <= 5°C, hot display >= 60°C), and maintain staff hygiene records and FOSTAC certified safety supervisors."
    },
    {
        "title": "SOP-001: Customer Service & CSAT Standards",
        "source": "Franchise SOP Manual",
        "text": "All franchise outlets must maintain a minimum CSAT score of 4.0/5.0. Staff must greet customers within 30 seconds of entry. Customer complaints must be resolved within 24 hours. Mystery shopping audits are conducted monthly."
    },
    {
        "title": "SOP-002: Store Operations & Temperature Hygiene",
        "source": "Franchise SOP Manual",
        "text": "Food items must strictly follow FEFO (First-Expired, First-Out) rotation. Cold storage units must maintain temperature between 1°C and 4°C. Deep freezers must stay below -18°C. Oil TPC (Total Polar Compounds) must not exceed 25%."
    },
    {
        "title": "Maritime Shipping Industry & Port Congestion Guide 2024",
        "source": "Global Maritime Logistics Report",
        "text": "Compounding challenges in the Indian shipping industry include port infrastructure bottlenecks, high dwell times at JNPT/Mumbai ports, monsoon storm surges, and tariff adjustments. Shipping lines must optimize vessel speeds and leverage real-time AIS telemetry for route planning."
    }
]

import config
_LOCK = threading.RLock(); _C = {"ver": -1, "rows": [], "bm25": None, "emb": None, "emb_n": -1}; _VER = [0]
_STOP = set("a an the of to in on for and or is are was were be been it this that these those with as at by from how what when which who whom do does did can could should would will may might must not no if then than so we you i they he she them their our your its into about over under per each any all more most such via".split())
def _stem(w):
    for suf in ("ations", "ation", "ingly", "ings", "ing", "edly", "ed", "ies", "es", "ly", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf): return w[: -len(suf)] + ("y" if suf == "ies" else "")
    return w
def tok(t): return [_stem(w) for w in re.findall(r"[a-z0-9]+|[^\x00-\x7f\s]+", (t or "").lower()) if w not in _STOP]

class BM25:
    """Okapi BM25 (k1=1.5, b=0.75) over pre-tokenised documents; score() returns a numpy vector over all docs."""
    def __init__(self, docs, k1=1.5, b=0.75):
        self.k1, self.b = k1, b; self.n = len(docs); self.tf = [collections.Counter(d) for d in docs]; self.len = np.array([len(d) for d in docs], dtype="float32"); self.avg = float(self.len.mean()) if self.n else 1.0
        df = collections.Counter(); self.post = collections.defaultdict(list)
        for i, c in enumerate(self.tf):
            for w, f in c.items(): df[w] += 1; self.post[w].append((i, f))
        self.idf = {w: math.log(1 + (self.n - d + .5) / (d + .5)) for w, d in df.items()}
    def score(self, q):
        s = np.zeros(self.n, dtype="float32")
        for w in set(q):
            if w not in self.idf: continue
            idf = self.idf[w]
            for i, f in self.post[w]: s[i] += idf * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
        return s

def _db():
    c = sqlite3.connect(config.DB_PATH, timeout=30, check_same_thread=False)
    c.execute("CREATE TABLE IF NOT EXISTS kb_chunks(id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, source TEXT, owner TEXT, text TEXT, emb BLOB, builtin INT DEFAULT 0, ts TEXT DEFAULT CURRENT_TIMESTAMP)"); c.execute("CREATE TABLE IF NOT EXISTS kb_import_meta(key TEXT PRIMARY KEY, value TEXT)"); return c
def _chunks(text, size=700, overlap=90):
    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) <= size: return [text] if text else []
    out, cur = [], ""
    for s in re.split(r"(?<=[.!?])\s+", text):
        if len(cur) + len(s) + 1 <= size: cur = (cur + " " + s).strip()
        else:
            if cur: out.append(cur)
            cur = (cur[-overlap:] + " " + s).strip()
    if cur: out.append(cur)
    return out
def drive_dir():
    """Where the user's earlier RAG builder wrote its output (MyDrive/<App>_AI). Override with KB_DRIVE_DIR."""
    k = os.environ.get("APP_KIND", "Franchise"); return os.environ.get("KB_DRIVE_DIR") or f"/content/drive/MyDrive/{'FranchiseOps_AI' if k == 'Franchise' else 'FreightQuote_AI'}"
def _drive_rows():
    """Read the Milestone 3 RAG Builder handoff. Prefer kb_export.json when its
    embedding model matches the application's embedder; otherwise use the
    source-attributed synthetic_kb/all_chunks.jsonl corpus and embed in-app.
    Returns dictionaries: title, source, text, emb(bytes or None).
    """
    d = drive_dir(); export_path = os.path.join(d, "kb_export.json")
    expected_model = gpu.S["models"]["embed"].get("name")
    rows = []
    if os.path.isfile(export_path):
        try:
            with open(export_path, encoding="utf-8") as f: pack = json.load(f)
            if isinstance(pack, dict) and pack.get("format") == "kb-v1" and isinstance(pack.get("chunks"), list):
                model_matches = pack.get("emb_model") == expected_model
                for ch in pack["chunks"][:100000]:
                    text = str(ch.get("text") or "").strip()
                    if len(text) < 20: continue
                    emb_blob = None
                    if model_matches and ch.get("emb"):
                        try:
                            raw = base64.b64decode(ch["emb"], validate=True)
                            if raw and len(raw) % 4 == 0: emb_blob = raw
                        except Exception: emb_blob = None
                    rows.append({"title": str(ch.get("title") or "Knowledge document")[:240],
                                 "source": str(ch.get("source") or "RAG Builder")[:1000],
                                 "text": text[:12000], "emb": emb_blob})
                if rows: return rows
        except Exception:
            rows = []
    p = os.path.join(d, "synthetic_kb", "all_chunks.jsonl")
    if os.path.isfile(p):
        with open(p, encoding="utf-8") as f:
            for line in f:
                if not line.strip(): continue
                try: ch = json.loads(line)
                except Exception: continue
                text = str(ch.get("text") or "").strip()
                if len(text) < 20: continue
                rows.append({"title": str(ch.get("title") or "Knowledge document")[:240],
                             "source": str(ch.get("source") or "RAG Builder")[:1000],
                             "text": text[:12000], "emb": None})
        if rows: return rows
    # Backward-compatible fallback for older crawler-only exports.
    meta_dir = os.path.join(d, "faiss_indexes")
    if os.path.isdir(meta_dir):
        for name in sorted(os.listdir(meta_dir)):
            if not name.endswith("_chunks_meta.json"): continue
            try:
                with open(os.path.join(meta_dir, name), encoding="utf-8") as f: meta = json.load(f)
                for ch in meta:
                    text = str(ch.get("text") or "").strip()
                    if len(text) >= 20:
                        rows.append({"title": str(ch.get("title") or "Knowledge document")[:240],
                                     "source": str(ch.get("source") or "RAG Builder")[:1000],
                                     "text": text[:12000], "emb": None})
            except Exception: continue
    return rows

def _drive_signature():
    d = drive_dir(); parts = []
    for rel in ("manifest.json", "pdf_document_catalog.csv", "synthetic_kb/all_chunks.jsonl", "kb_export.json"):
        path = os.path.join(d, rel)
        try:
            st = os.stat(path); parts.append(f"{rel}:{st.st_size}:{st.st_mtime_ns}")
        except OSError: parts.append(f"{rel}:missing")
    return hashlib.sha256("|".join(parts).encode()).hexdigest()

def drive_status():
    """Report extracted unique PDFs, the subset represented in chunks, and app-import counts."""
    d = drive_dir(); manifest = {}; pdfs = 0; extracted = 0; chunks_file = 0
    chunk_urls = set(); extracted_pdf_urls = set()
    try:
        mp = os.path.join(d, "manifest.json")
        if os.path.isfile(mp):
            with open(mp, encoding="utf-8") as f: manifest = json.load(f)
        pdfs = int(manifest.get("unique_pdf_content_in_folder", manifest.get("valid_pdf_files_in_folder", 0)) or 0)
        extracted = int(manifest.get("unique_content_pdfs", 0) or 0)
    except Exception:
        manifest = {}
    catalog = os.path.join(d, "pdf_document_catalog.csv")
    if os.path.isfile(catalog):
        try:
            import csv
            with open(catalog, encoding="utf-8-sig", newline="") as f: cat_rows = list(csv.DictReader(f))
            valid = [r for r in cat_rows if (r.get("status") or "").lower() == "extracted" and int(r.get("extracted_words") or 0) > 0]
            if cat_rows: pdfs = len({r.get("sha256") or r.get("file_name") for r in cat_rows})
            extracted = len({r.get("sha256") or r.get("file_name") for r in valid}) if cat_rows else extracted
            for r in valid:
                src = str(r.get("source_url") or "").strip()
                if src.lower().startswith(("http://", "https://")): extracted_pdf_urls.add(src)
        except Exception: pass
    chunk_path = os.path.join(d, "synthetic_kb", "all_chunks.jsonl")
    if os.path.isfile(chunk_path):
        try:
            with open(chunk_path, encoding="utf-8") as f:
                for line in f:
                    if not line.strip(): continue
                    chunks_file += 1
                    try: source = str(json.loads(line).get("source") or "").strip()
                    except Exception: continue
                    if source.lower().startswith(("http://", "https://")): chunk_urls.add(source)
        except Exception: pass
    # Count only URLs that belong to an extracted PDF and are represented in the chunk file.
    chunked_pdf_sources = len(extracted_pdf_urls.intersection(chunk_urls))
    export_path = os.path.join(d, "kb_export.json"); export_chunks = 0; export_model = ""
    if os.path.isfile(export_path):
        # The export may contain thousands of base64 embeddings. Read only its small header here;
        # the full JSON is parsed once, only when an import is actually requested.
        try:
            with open(export_path, encoding="utf-8") as f: header = f.read(8192)
            mm = re.search(r'"emb_model"\s*:\s*"([^"\\]+)"', header)
            export_model = mm.group(1) if mm else ""
            export_chunks = chunks_file  # Builder export is produced one-for-one from all_chunks.jsonl.
        except Exception: pass
    c = _db()
    try:
        imported = int(c.execute("SELECT COUNT(*) FROM kb_chunks WHERE builtin=2").fetchone()[0])
        imported_titles = int(c.execute("SELECT COUNT(DISTINCT title) FROM kb_chunks WHERE builtin=2").fetchone()[0])
        imported_sources = int(c.execute("SELECT COUNT(DISTINCT source) FROM kb_chunks WHERE builtin=2 AND (source LIKE 'http://%' OR source LIKE 'https://%')").fetchone()[0])
        try: last = c.execute("SELECT value FROM kb_import_meta WHERE key='signature'").fetchone(); last_sig = last[0] if last else ""
        except Exception: last_sig = ""
        try: stamp = c.execute("SELECT value FROM kb_import_meta WHERE key='imported_at'").fetchone(); imported_at = stamp[0] if stamp else ""
        except Exception: imported_at = ""
    finally: c.close()
    sig = _drive_signature()
    target_met = extracted >= 150 and chunked_pdf_sources >= 150 and chunks_file > 0
    return {"drive_dir": d, "drive_mounted": os.path.isdir(d), "pdf_files": pdfs,
            "extracted_pdfs": extracted, "source_urls": len(chunk_urls), "chunked_pdf_sources": chunked_pdf_sources,
            "builder_chunks": chunks_file, "export_chunks": export_chunks, "export_model": export_model,
            "imported_chunks": imported, "imported_titles": imported_titles, "imported_sources": imported_sources,
            "imported_at": imported_at, "newer_corpus_available": bool(chunks_file or export_chunks) and sig != last_sig,
            "target_150_met": target_met, "signature": sig}

def _insert_drive_rows(conn, rows):
    seen = set(); ins = []
    for row in rows:
        title, source, text = row["title"], row["source"], row["text"]
        norm = re.sub(r"\s+", " ", text).strip().lower()
        key = hashlib.sha256(norm.encode("utf-8", errors="ignore")).hexdigest()
        if key in seen or len(text) < 20: continue
        seen.add(key)
        ins.append((title, source, None, text, row.get("emb"), 2))
    conn.executemany("INSERT INTO kb_chunks(title,source,owner,text,emb,builtin) VALUES(?,?,?,?,?,?)", ins)
    return len(ins)

def import_drive():
    """Atomically replace the app's Drive-imported corpus; never delete old rows when no valid new corpus exists."""
    _seed(); rows = _drive_rows()
    if not rows: raise ValueError(f"No valid chunks found in {drive_dir()}. Run the Milestone 3 RAG Builder first.")
    sig = _drive_signature(); c = _db()
    try:
        c.execute("BEGIN IMMEDIATE")
        c.execute("CREATE TABLE IF NOT EXISTS kb_import_meta(key TEXT PRIMARY KEY, value TEXT)")
        c.execute("DELETE FROM kb_chunks WHERE builtin=2")
        n = _insert_drive_rows(c, rows)
        if not n: raise ValueError("The Drive corpus contained no non-empty unique chunks; the previous imported corpus was not replaced.")
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        c.execute("INSERT OR REPLACE INTO kb_import_meta(key,value) VALUES('signature',?)", (sig,))
        c.execute("INSERT OR REPLACE INTO kb_import_meta(key,value) VALUES('imported_at',?)", (stamp,))
        c.commit()
    except Exception:
        c.rollback(); raise
    finally: c.close()
    _VER[0] += 1; _SC.clear(); _MASK.clear()
    st = drive_status()
    st["loaded_chunks"] = n
    return st

def _seed():
    import kb_pack
    kind = os.environ.get("APP_KIND", "Franchise"); pack = kb_pack.FRANCHISE if kind == "Franchise" else kb_pack.FREIGHT
    c = _db()
    try:
        if c.execute("SELECT COUNT(*) FROM kb_chunks WHERE builtin=1").fetchone()[0] == 0:
            rows = []
            try:
                for d in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "kb_docs.json"), encoding="utf-8")).get(kind, []):
                    rows += [(d["title"], "Knowledge pack (project documentation)", None, ch, None, 1) for ch in _chunks(d["content"])]
            except Exception: pass
            rows += [(t, s + " (sample)", None, ch, None, 1) for t, s, x in pack for ch in _chunks(x)]
            c.executemany("INSERT INTO kb_chunks(title,source,owner,text,emb,builtin) VALUES(?,?,?,?,?,?)", rows); c.commit()
        have_drive = c.execute("SELECT COUNT(*) FROM kb_chunks WHERE builtin=2").fetchone()[0]
    finally: c.close()
    # First-run convenience only. Subsequent corpus refreshes are explicit via Admin/Copilot -> Import from Drive.
    if not have_drive and os.path.isdir(drive_dir()):
        rows = _drive_rows()
        if rows:
            sig = _drive_signature(); c = _db()
            try:
                c.execute("BEGIN IMMEDIATE"); n = _insert_drive_rows(c, rows)
                if n:
                    c.execute("INSERT OR REPLACE INTO kb_import_meta(key,value) VALUES('signature',?)", (sig,))
                    c.execute("INSERT OR REPLACE INTO kb_import_meta(key,value) VALUES('imported_at',?)", (time.strftime("%Y-%m-%d %H:%M:%S"),))
                c.commit()
            except Exception: c.rollback()
            finally: c.close()
def _load():
    """(Re)build the in-memory view: rows, BM25 index and the embedding matrix. Embeddings are computed on the GPU once and stored in SQLite."""
    with _LOCK:
        if _C["ver"] == _VER[0] and _C["rows"]: return _C
        _seed(); c = _db()
        try:
            rows = [{"id": r[0], "title": r[1], "source": r[2], "owner": r[3], "text": r[4], "emb": r[5], "builtin": r[6]} for r in c.execute("SELECT id,title,source,owner,text,emb,builtin FROM kb_chunks ORDER BY id")]
        finally: c.close()
        _C.update(ver=_VER[0], rows=rows, bm25=BM25([tok(re.sub(r"^Taught:\s*", "", r["title"])) * 2 + tok(r["text"]) for r in rows]), emb=None, emb_n=-1); return _C
def _embeddings():
    C = _load()
    if gpu.S["models"]["embed"]["state"] != "ready": return None
    with _LOCK:
        if _C["emb"] is not None and _C["emb_n"] == len(_C["rows"]): return _C["emb"]
        need = [i for i, r in enumerate(_C["rows"]) if r["emb"] is None]
        if need:
            v = gpu.embed([_C["rows"][i]["text"] for i in need])
            if v is None: return None
            c = _db()
            try:
                for i, e in zip(need, v): _C["rows"][i]["emb"] = e.astype("float32").tobytes(); c.execute("UPDATE kb_chunks SET emb=? WHERE id=?", (_C["rows"][i]["emb"], _C["rows"][i]["id"]))
                c.commit()
            finally: c.close()
        dim = len(np.frombuffer(_C["rows"][0]["emb"], dtype="float32")); mat = np.stack([np.frombuffer(r["emb"], dtype="float32") if r["emb"] and len(r["emb"]) == dim * 4 else np.zeros(dim, "float32") for r in _C["rows"]])
        _C["emb"], _C["emb_n"] = mat, len(_C["rows"]); return mat
def warm():
    """Called once the embedder is ready: index everything so the first question is fast."""
    try: _embeddings()
    except Exception: pass

def add(title, source, text, owner, embs=None):
    _load(); parts = [c for c in _chunks(text) if len(c) >= 20]
    if not parts: return 0
    c = _db()
    try:
        c.executemany("INSERT INTO kb_chunks(title,source,owner,text,emb,builtin) VALUES(?,?,?,?,?,0)", [(title, source, owner, p, (embs[i] if embs else None)) for i, p in enumerate(parts)]); c.commit()
    finally: c.close()
    _VER[0] += 1; return len(parts)
def delete_doc(title, owner):
    c = _db()
    try: n = c.execute("DELETE FROM kb_chunks WHERE title=? AND owner=? AND builtin=0", (title, owner)).rowcount; c.commit()
    finally: c.close()
    _VER[0] += 1; return n
def read_pdf(name, data):
    if name.lower().endswith(".pdf"):
        import pdfplumber
        with pdfplumber.open(io.BytesIO(data)) as pdf: return "\n".join((p.extract_text() or "") for p in pdf.pages)
    return data.decode("utf-8", errors="ignore")
def docs(owner): C = _load(); return [{k: v for k, v in r.items() if k != "emb"} for r in C["rows"] if r["owner"] in (None, owner)]

def _rank(v, mask, n=30):
    idx = np.where(mask)[0]
    if not len(idx): return []
    o = idx[np.argsort(-v[idx])][:n]; return [int(i) for i in o if v[i] > 0]
_SC = collections.OrderedDict(); _MASK = {}
def search(q, owner, k=4, mode="hybrid", rerank=True, exclude_taught=False):
    """Cached front door: identical queries are answered from memory until the corpus changes."""
    key = (_VER[0], q.strip().lower(), owner, k, mode, bool(rerank) and gpu.S["models"]["rerank"]["state"] == "ready", gpu.S["models"]["embed"]["state"], bool(exclude_taught))
    if key in _SC: _SC.move_to_end(key); return _SC[key]
    r = _search(q, owner, k, mode, rerank, exclude_taught=exclude_taught); _SC[key] = r
    while len(_SC) > 300: _SC.popitem(last=False)
    return r
def _search(q, owner, k=4, mode="hybrid", rerank=True, exclude_taught=False):
    """mode: bm25 | dense | hybrid (BM25 + dense, RRF) ; hybrid then cross-encoder rerank when loaded. Returns hits with the score breakdown."""
    C = _load(); rows = C["rows"]
    if not rows or not q.strip(): return []
    mk = (C["ver"], owner, bool(exclude_taught)); mask = _MASK.get(mk)
    if mask is None:
        if len(_MASK) > 64: _MASK.clear()
        mask = _MASK[mk] = np.array([
            r["owner"] in (None, owner) and (not exclude_taught or not str(r.get("title") or "").startswith("Taught: "))
            for r in rows
        ])
    bm = C["bm25"].score(tok(q)).astype("float32", copy=True); dn = None; used = []
    # De-prioritize taught Q&A snippets against authoritative policy/SOP docs when both are searched together
    if not exclude_taught:
        for i, r in enumerate(rows):
            if str(r.get("title") or "").startswith("Taught: "):
                bm[i] *= 0.65
    if mode in ("dense", "hybrid"):
        try:
            mat = _embeddings(); qv = gpu.embed([q]) if mat is not None else None
            if mat is not None and qv is not None: dn = mat @ qv[0]
        except Exception: dn = None
    if mode == "dense" and dn is None: mode = "bm25"
    pool_n = max(24, k * 6)
    lists = []
    if mode in ("bm25", "hybrid"): lists.append(("bm25", _rank(bm, mask, n=pool_n))); used.append("BM25")
    if dn is not None and mode in ("dense", "hybrid"): lists.append(("dense", _rank(dn + 1, mask, n=pool_n))); used.append("dense")
    rrf = collections.defaultdict(float); pos = collections.defaultdict(dict)
    for nm, lst in lists:
        for r, i in enumerate(lst): rrf[i] += 1 / (60 + r + 1); pos[i][nm] = r + 1
    order = sorted(rrf, key=lambda i: -rrf[i])[:max(12, k * 3)]; rr = None
    if rerank and mode != "bm25" and order: rr = gpu.rerank(q, [rows[i]["text"] for i in order])
    bm_max = float(bm[mask].max()) if np.any(mask) else 0.0
    if rr is not None:
        used.append("rerank"); ix = np.argsort(-rr); z = 1 / (1 + np.exp(-rr[ix])); order = [order[j] for j in ix]; sc = {i: float(zz) for i, zz in zip(order, z)}
    else:
        top = max(rrf.values()) if rrf else 1; sc = {i: rrf[i] / top for i in order}
        if mode == "bm25": mx = bm_max or 1.0; sc = {i: float(bm[i]) / mx for i in order}
        elif mode == "dense" and dn is not None: sc = {i: float(dn[i]) for i in order}
        elif mode == "hybrid" and dn is None:
            mx = bm_max or 1.0; sc = {i: float(bm[i]) / mx for i in order}
            order = sorted(order, key=lambda i: -sc[i])
    out = []; seen_text = set()
    for i in order:
        if bm[i] <= 0 and (dn is None or dn[i] < 0.3): continue
        if bm_max > 0 and (bm[i] / bm_max) < 0.18 and (dn is None or dn[i] < 0.35): continue
        r = rows[i]
        norm_t = re.sub(r"\s+", " ", r["text"]).strip().lower()[:180]
        if norm_t in seen_text: continue
        seen_text.add(norm_t)
        why = " · ".join([f"{n} #{pos[i][n]}" for n in ("bm25", "dense") if n in pos[i]] + ([f"rerank {sc[i]:.2f}"] if rr is not None else []))
        out.append({"title": r["title"], "source": r["source"], "text": r["text"], "score": round(sc[i], 3), "why": why, "via": "+".join(used), "owner": r["owner"], "id": r["id"]})
        if len(out) >= max(k, 1): break
    return out

_LH = {"t": 0, "b": None, "meta": None}
def live_hits(q, k=4, scope=None):
    """BM25 over the live operational records: open tickets and (Franchise) customer feedback. Respects outlet scope."""
    if scope == "__UNASSIGNED__": return []
    import live_engine as LE
    import time as _t
    def _scoped(meta_list, s_vec):
        o = np.argsort(-s_vec)
        out = []
        for i in o:
            if s_vec[i] <= 0: break
            if scope and meta_list[i][2] != scope: continue
            out.append({"title": meta_list[i][0], "source": "live data", "text": meta_list[i][1], "score": round(float(s_vec[i]), 2), "why": "BM25 on live records", "via": "live"})
            if len(out) >= k: break
        return out
    if _LH["b"] is not None and _t.time() - _LH["t"] < 20:
        s = _LH["b"].score(tok(q))
        return _scoped(_LH["meta"], s)
    docs_, meta = [], []
    try:
        for r in LE.conn().execute("SELECT action_id, type, target, detail, severity, status FROM agent_actions ORDER BY action_id DESC LIMIT 600").fetchall():
            docs_.append(f"{r[1]} {r[2]} {r[3]} {r[4]}"); meta.append((f"Ticket #{r[0]} · {r[1]} · {r[2]} · {r[4]} · {r[5]}", f"{r[3]}", str(r[2])))
        if os.environ.get("APP_KIND", "Franchise") == "Franchise":
            for r in LE.conn().execute("SELECT outlet_id, rating, comment FROM feedback ORDER BY rowid DESC LIMIT 800").fetchall():
                docs_.append(f"{r[0]} {r[2]}"); meta.append((f"Review · {r[0]} · {r[1]}★", str(r[2]), str(r[0])))
    except Exception: return []
    if not docs_: return []
    b = BM25([tok(d) for d in docs_]); _LH.update(t=_t.time(), b=b, meta=meta); s = b.score(tok(q))
    return _scoped(meta, s)

def export_json(owner):
    C = _load(); mine = [r for r in C["rows"] if r["owner"] == owner]
    return {"format": "kb-v1", "emb_model": gpu.S["models"]["embed"]["name"], "chunks": [{"title": r["title"], "source": r["source"], "text": r["text"], "emb": base64.b64encode(r["emb"]).decode() if r["emb"] else None} for r in mine]}
def import_json(data, owner):
    if not isinstance(data, dict) or data.get("format") != "kb-v1": raise ValueError("not a kb-v1 export")
    same = data.get("emb_model") == gpu.S["models"]["embed"]["name"]; n = 0; c = _db()
    try:
        for ch in data.get("chunks", [])[:20000]:
            e = base64.b64decode(ch["emb"]) if same and ch.get("emb") else None
            c.execute("INSERT INTO kb_chunks(title,source,owner,text,emb,builtin) VALUES(?,?,?,?,?,0)", (str(ch["title"])[:200], str(ch.get("source", "imported"))[:200], owner, str(ch["text"])[:4000], e)); n += 1
        c.commit()
    finally: c.close()
    _VER[0] += 1; return n, same

def evaluate(kind, owner="eval"):
    """recall@1 / recall@3 / MRR on the built-in question set, for each retrieval mode, so the benefit of hybrid + rerank is measured, not assumed."""
    import kb_pack
    pairs = kb_pack.EVAL[kind]; rows = []
    for name, mode, rr in (("BM25 only", "bm25", False), ("Dense only", "dense", False), ("Hybrid (BM25+dense, RRF)", "hybrid", False), ("Hybrid + cross-encoder rerank", "hybrid", True)):
        r1 = r3 = mrr = 0; ok = True
        for q, want in pairs:
            hits = search(q, owner, 5, mode, rr)
            if (mode in ("dense", "hybrid") and "dense" not in (hits[0]["via"] if hits else "dense")) or (rr and hits and "rerank" not in hits[0]["via"]): ok = False
            titles = []
            for h in hits:
                if h["title"] not in titles: titles.append(h["title"])
            if want in titles: p = titles.index(want) + 1; r1 += p == 1; r3 += p <= 3; mrr += 1 / p
        n = len(pairs); rows.append({"method": name, "recall@1": round(r1 / n, 2) if ok else None, "recall@3": round(r3 / n, 2) if ok else None, "MRR": round(mrr / n, 2) if ok else None, "note": "" if ok else "model not loaded yet"})
    return rows