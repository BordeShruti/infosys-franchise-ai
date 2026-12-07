"""Authentication for the web app: PBKDF2 password hashing, progressive lockout (5 min, 15 min, permanent), security-question reset, HttpOnly JWT cookie sessions. Independent of any UI framework."""
import re, os, hmac, hashlib, secrets, sqlite3, datetime, threading
import jwt
from config import DB_PATH, JWT_SECRET_KEY, ADMIN_EMAIL_ID, ADMIN_PASSWORD, KIND, DEMO_MODE
QUESTIONS = ["What was the name of your first pet?", "What is your mother's maiden name?", "What was the name of your first school?", "What city were you born in?", "What is your favorite book/movie?"]
LOCK_LADDER = {3: 300, 4: 900}; PERMA = 5
ROLES = {"Franchise": ["Admin", "Franchise Owner", "Store Manager", "Staff", "Auditor"], "Freight": ["Admin", "Operations Manager", "Freight Broker", "Auditor", "Customer"]}[KIND]
DEMO = {"Franchise": [("owner", "owner@infosys.com", "Franchise Owner"), ("manager", "manager@infosys.com", "Store Manager"), ("staff", "staff@infosys.com", "Staff"), ("auditor", "auditor@infosys.com", "Auditor")],
        "Freight": [("ops", "ops@infosys.com", "Operations Manager"), ("broker", "broker@infosys.com", "Freight Broker"), ("auditor", "auditor@infosys.com", "Auditor"), ("customer", "customer@infosys.com", "Customer")]}[KIND]
_L = threading.RLock()
def _c():
    c = sqlite3.connect(DB_PATH, timeout=30); c.execute("PRAGMA journal_mode=WAL;"); c.row_factory = sqlite3.Row; return c
def hash_pw(pw, salt=None):
    salt = salt or secrets.token_hex(8); return f"pbkdf2${salt}${hashlib.pbkdf2_hmac('sha256', pw.encode(), salt.encode(), 120_000).hex()}"
def check_pw(pw, h):
    try: _, salt, _ = h.split("$"); return hmac.compare_digest(hash_pw(pw, salt), h)
    except Exception: return False
def init():
    with _L, _c() as c:
        c.execute("CREATE TABLE IF NOT EXISTS app_users(email TEXT PRIMARY KEY, username TEXT UNIQUE, pw TEXT, role TEXT, sq TEXT, sa TEXT, failed INT DEFAULT 0, lock_until TEXT, status TEXT DEFAULT 'active', created TEXT, last_login TEXT, avatar TEXT)")
        try: c.execute("ALTER TABLE app_users ADD COLUMN avatar TEXT;")
        except Exception: pass
        try: c.execute("ALTER TABLE user_prefs ADD COLUMN avatar TEXT;")
        except Exception: pass
        def add(u, e, r, pw):
            if not c.execute("SELECT 1 FROM app_users WHERE email=?", (e,)).fetchone(): c.execute("INSERT INTO app_users(email,username,pw,role,sq,sa,created) VALUES(?,?,?,?,?,?,?)", (e, u, hash_pw(pw), r, QUESTIONS[0], hashlib.sha256(b"infosys").hexdigest(), now()))
        add("admin", ADMIN_EMAIL_ID, "Admin", ADMIN_PASSWORD)
        for u, e, r in (DEMO if DEMO_MODE else []): add(u, e, r, "Demo@1234")
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30), name="IST")
def now(): return datetime.datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")
def strength(pw):
    if not pw or len(pw) < 8 or not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw): return False, "Password too weak: at least 8 characters with a letter and a digit."
    return True, "ok"
def register(username, email, pw, role, sq, sa):
    if not (username and email and pw and sa.strip()): return False, "Fill in every field."
    ok, m = strength(pw)
    if not ok: return False, m
    if role not in ("Customer", "Staff"): role = "Customer"          # self-service sign-up never grants an elevated role; Admin promotes users
    try:
        with _L, _c() as c: c.execute("INSERT INTO app_users(email,username,pw,role,sq,sa,created) VALUES(?,?,?,?,?,?,?)", (email.lower().strip(), username.strip(), hash_pw(pw), role, sq, hashlib.sha256(sa.strip().lower().encode()).hexdigest(), now()))
        return True, "Account created. Sign in."
    except sqlite3.IntegrityError: return False, "An account with this email or username already exists."
def login(login_id, pw):
    """-> (ok, message, user_dict|None)"""
    lid = (login_id or "").strip().lower()
    with _L, _c() as c:
        r = c.execute("SELECT * FROM app_users WHERE lower(email)=? OR lower(username)=?", (lid, lid)).fetchone()
        if not r: return False, "No such user.", None
        if r["status"] != "active": return False, "This account is locked or inactive. An Admin must unlock it before sign-in.", None
        if r["lock_until"] and now() < r["lock_until"]: return False, f"Temporarily locked until {r['lock_until'][11:16]} UTC.", None
        if check_pw(pw, r["pw"]):
            c.execute("UPDATE app_users SET failed=0, lock_until=NULL, last_login=? WHERE email=?", (now(), r["email"])); return True, "ok", {"email": r["email"], "username": r["username"], "role": r["role"]}
        n = (r["failed"] or 0) + 1; lock = None; st = r["status"]
        if n >= PERMA: st = "locked"
        elif n in LOCK_LADDER: lock = (datetime.datetime.now() + datetime.timedelta(seconds=LOCK_LADDER[n])).isoformat(timespec="seconds")
        c.execute("UPDATE app_users SET failed=?, lock_until=?, status=? WHERE email=?", (n, lock, st, r["email"]))
        return False, f"Wrong password. {max(0, PERMA - n)} attempt(s) left before lockout.", None
def question_for(email):
    """Return a recovery question only for an active account."""
    email = (email or "").lower().strip()
    with _c() as c:
        r = c.execute("SELECT sq, status FROM app_users WHERE lower(email)=?", (email,)).fetchone()
    if not r or r["status"] != "active": return None
    return r["sq"]
def reset(email, answer, new_pw):
    """Security-question reset. Locked accounts must be unlocked by an Admin first."""
    email = (email or "").lower().strip()
    with _L, _c() as c:
        r = c.execute("SELECT sa, status FROM app_users WHERE lower(email)=?", (email,)).fetchone()
        if not r: return False, "Recovery could not be completed. Check the account details or contact an administrator."
        if r["status"] != "active": return False, "This account is locked. Password recovery is disabled; contact an administrator to unlock it."
        ok, m = strength(new_pw)
        if not ok: return False, m
        expected = hashlib.sha256((answer or "").strip().lower().encode()).hexdigest()
        if not hmac.compare_digest(r["sa"] or "", expected): return False, "Security answer does not match."
        # Deliberately do not write status='active': only the Admin unlock action may do that.
        c.execute("UPDATE app_users SET pw=?, failed=0, lock_until=NULL WHERE lower(email)=? AND status='active'", (hash_pw(new_pw), email))
        return True, "Password reset. Sign in."
def users():
    with _c() as c:
        return [dict(r) for r in c.execute("SELECT email, username, role, status, failed, last_login, created FROM app_users ORDER BY created")]
def set_role(email, role):
    email = (email or "").lower().strip()
    with _L, _c() as c:
        cur = c.execute("UPDATE app_users SET role=? WHERE lower(email)=?", (role, email))
    if cur.rowcount: revoke(email)
    return cur.rowcount
def unlock(email):
    email = (email or "").lower().strip()
    with _L, _c() as c:
        c.execute("UPDATE app_users SET status='active', failed=0, lock_until=NULL WHERE lower(email)=?", (email,))
        c.execute("DELETE FROM otp WHERE lower(email)=? AND purpose='reset'", (email,))
    revoke(email)
import time as _time
def revoke(email):
    with _L, _c() as c:
        c.execute("CREATE TABLE IF NOT EXISTS revoked_before(email TEXT PRIMARY KEY, ts REAL)"); c.execute("INSERT OR REPLACE INTO revoked_before VALUES(?,?)", (email, _time.time()))
def token(u): return jwt.encode({**u, "iatf": _time.time(), "iat": datetime.datetime.utcnow(), "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=10)}, JWT_SECRET_KEY, algorithm="HS256")
def decode(t):
    try:
        p = jwt.decode(t, JWT_SECRET_KEY, algorithms=["HS256"])
        with _c() as c:
            c.execute("CREATE TABLE IF NOT EXISTS revoked_before(email TEXT PRIMARY KEY, ts REAL)")
            r = c.execute("SELECT role, status FROM app_users WHERE email=?", (p["email"],)).fetchone(); rv = c.execute("SELECT ts FROM revoked_before WHERE email=?", (p["email"],)).fetchone()
        if rv and float(p.get("iatf") or 0) <= float(rv[0]): return None
        return {"email": p["email"], "username": p["username"], "role": r["role"]} if r and r["status"] == "active" else None      # role is re-read so an Admin's change applies at once
    except Exception: return None
# ---------------------------------------------------------------- e-mail OTP, profile, preferences, invitations
import mailer
def _otp_init():
    with _L, _c() as c:
        c.execute("CREATE TABLE IF NOT EXISTS otp(email TEXT, purpose TEXT, code TEXT, expires TEXT, tries INT DEFAULT 0, PRIMARY KEY(email, purpose))")
        c.execute("CREATE TABLE IF NOT EXISTS user_prefs(email TEXT PRIMARY KEY, lang TEXT DEFAULT 'English', email_alerts INT DEFAULT 0, daily_digest INT DEFAULT 0, last_digest TEXT)")
_otp_init()
def _otp_html(code, purpose):
    """Branded HTML email; the plain-text body remains available as a fallback."""
    heading = "Security Verification" if purpose == "reset" else "Email Verification"
    lead = "Use the code below to access your account." if purpose == "reset" else "Use the code below to verify your email address."
    spaced = " ".join(code)
    return f'''<!doctype html><html><body style="margin:0;padding:28px 12px;background:#f6f8fb;font-family:Arial,Helvetica,sans-serif;color:#282344">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0"><tr><td align="center">
<table role="presentation" width="640" cellspacing="0" cellpadding="0" style="max-width:640px;width:100%;background:#ffd900;border:3px solid #282344;border-radius:22px">
<tr><td align="center" style="padding:48px 36px 24px"><div style="font-size:25px;font-weight:800">🔐 {heading}</div>
<p style="font-size:20px;font-weight:700;margin:26px 0 0">{lead}</p></td></tr>
<tr><td style="padding:12px 38px"><div style="background:#fff;border:3px dashed #282344;text-align:center;padding:28px 12px;font-size:48px;line-height:1.2;font-weight:900;letter-spacing:.20em;color:#282344">{spaced}</div></td></tr>
<tr><td align="center" style="padding:24px 24px 42px;font-size:16px;font-weight:800">VALID FOR 5 MINUTES
<p style="font-size:12px;font-weight:400;line-height:1.6;margin:18px 0 0">If you did not request this code, you can safely ignore this message.</p>
</td></tr></table></td></tr></table></body></html>'''
def recovery_question(email):
    """Return a recovery question only for active accounts, with an explicit lock message."""
    email = (email or "").lower().strip()
    with _c() as c:
        r = c.execute("SELECT sq, status FROM app_users WHERE lower(email)=?", (email,)).fetchone()
    if not r: return {"q": None, "locked": False, "msg": "No recovery question is available. Check the account details or contact an administrator."}
    if r["status"] != "active": return {"q": None, "locked": True, "msg": "This account is locked. Password recovery is disabled; contact an administrator to unlock it."}
    return {"q": r["sq"], "locked": False, "msg": ""}
def send_otp(email, purpose):
    """Send a 6-digit, five-minute OTP. Locked accounts cannot request password recovery."""
    email = (email or "").lower().strip()
    if "@" not in email: return False, "Enter a valid e-mail address."
    if purpose not in ("reset", "register"): return False, "Unknown verification purpose."
    if not mailer.configured():
        return False, "E-mail is not configured on this server, so codes cannot be sent."
    code = f"{secrets.randbelow(10**6):06d}"
    exp = (datetime.datetime.now() + datetime.timedelta(minutes=5)).isoformat(timespec="seconds")
    with _L, _c() as c:
        if purpose == "reset":
            account = c.execute("SELECT status FROM app_users WHERE lower(email)=?", (email,)).fetchone()
            if not account: return True, "If the account exists and is eligible, a code was sent."
            if account["status"] != "active": return False, "This account is locked. Password recovery is disabled; contact an administrator to unlock it."
        c.execute("INSERT OR REPLACE INTO otp(email,purpose,code,expires,tries) VALUES(?,?,?,?,0)",
                  (email, purpose, hashlib.sha256(code.encode()).hexdigest(), exp))
    text_body = f"Your {KIND} platform verification code is {code}. It expires in 5 minutes. If you did not ask for it, ignore this message."
    ok, m = mailer.send(email, f"{code} — {KIND} Security Verification", text_body, html=_otp_html(code, purpose))
    if not ok:
        with _L, _c() as c: c.execute("DELETE FROM otp WHERE lower(email)=? AND purpose=?", (email, purpose))
        return False, m
    return True, "Code sent to " + email + ". It expires in 5 minutes."
def check_otp(email, purpose, code):
    email = (email or "").lower().strip()
    with _L, _c() as c:
        r = c.execute("SELECT * FROM otp WHERE email=? AND purpose=?", (email, purpose)).fetchone()
        if not r or now() > r["expires"] or (r["tries"] or 0) >= 5: return False
        c.execute("UPDATE otp SET tries=tries+1 WHERE email=? AND purpose=?", (email, purpose))
        if hmac.compare_digest(hashlib.sha256(str(code).strip().encode()).hexdigest(), r["code"]): c.execute("DELETE FROM otp WHERE email=? AND purpose=?", (email, purpose)); return True
    return False
def reset_with_otp(email, code, new_pw):
    """OTP reset. Re-check account status immediately before consuming the code."""
    email = (email or "").lower().strip()
    with _L, _c() as c:
        r = c.execute("SELECT status FROM app_users WHERE lower(email)=?", (email,)).fetchone()
        if not r: return False, "Recovery could not be completed. Check the account details or contact an administrator."
        if r["status"] != "active":
            c.execute("DELETE FROM otp WHERE lower(email)=? AND purpose='reset'", (email,))
            return False, "This account is locked. Password recovery is disabled; contact an administrator to unlock it."
        ok, m = strength(new_pw)
        if not ok: return False, m
        if not check_otp(email, "reset", code): return False, "The code is wrong or has expired."
        # Status is intentionally unchanged; a reset cannot unlock a locked account.
        c.execute("UPDATE app_users SET pw=?, failed=0, lock_until=NULL WHERE lower(email)=? AND status='active'", (hash_pw(new_pw), email))
        return True, "Password reset. Sign in."
def register_verified(username, email, pw, role, sq, sa, code):
    if mailer.configured() and not check_otp(email, "register", code): return False, "Enter the 6-digit code that was e-mailed to you."
    return register(username, email, pw, role, sq, sa or "-")
def profile(email):
    with _c() as c:
        r = c.execute("SELECT email, username, role, status, failed, created, last_login, avatar FROM app_users WHERE lower(email)=?", (email.lower(),)).fetchone(); p = c.execute("SELECT * FROM user_prefs WHERE email=?", (email.lower(),)).fetchone()
    d = dict(r) if r else {}; d["prefs"] = dict(p) if p else {"lang": "English", "email_alerts": 0, "daily_digest": 0}; return d
def set_prefs(email, **kw):
    with _L, _c() as c:
        c.execute("INSERT OR IGNORE INTO user_prefs(email) VALUES(?)", (email.lower(),))
        for k in ("lang", "email_alerts", "daily_digest", "last_digest"):
            if k in kw: c.execute(f"UPDATE user_prefs SET {k}=? WHERE email=?", (kw[k], email.lower()))
def update_name(email, username):
    username = (username or "").strip()
    if len(username) < 3: return False, "User name needs at least 3 characters."
    try:
        with _L, _c() as c: c.execute("UPDATE app_users SET username=? WHERE lower(email)=?", (username, email.lower()))
        return True, "Saved."
    except sqlite3.IntegrityError: return False, "That user name is taken."
def change_password(email, old, new):
    ok, m = strength(new)
    if not ok: return False, m
    with _L, _c() as c:
        r = c.execute("SELECT pw FROM app_users WHERE lower(email)=?", (email.lower(),)).fetchone()
        if not r or not check_pw(old, r["pw"]): return False, "Current password is wrong."
        c.execute("UPDATE app_users SET pw=? WHERE lower(email)=?", (hash_pw(new), email.lower())); return True, "Password changed."
def invite(email, username, role):
    """Admin creates an account and e-mails a one-time password (shown to the admin when e-mail is not configured)."""
    if role not in ROLES: return False, "Unknown role."
    email = email.lower().strip(); tmp = "Tmp-" + secrets.token_urlsafe(6)
    try:
        with _L, _c() as c: c.execute("INSERT INTO app_users(email,username,pw,role,sq,sa,created) VALUES(?,?,?,?,?,?,?)", (email, username.strip(), hash_pw(tmp), role, QUESTIONS[0], hashlib.sha256(secrets.token_hex(8).encode()).hexdigest(), now()))
    except sqlite3.IntegrityError: return False, "An account with this email or user name already exists."
    ok, m = mailer.send(email, "You have been invited", f"An account was created for you as {role}.\nSign in with {email} and the temporary password {tmp}, then change it under My Profile.")
    return True, (f"Invitation e-mailed to {email}." if ok else f"Account created. E-mail is not configured, so give them this temporary password yourself: {tmp}")
def deactivate(email, on=True):
    """Lock or reactivate an account. Locking also invalidates sessions and recovery OTPs."""
    email = (email or "").lower().strip()
    with _L, _c() as c:
        cur = c.execute("UPDATE app_users SET status=?, failed=CASE WHEN ?='locked' THEN failed ELSE 0 END, lock_until=NULL WHERE lower(email)=?", ("locked" if on else "active", "locked" if on else "active", email))
        if on: c.execute("DELETE FROM otp WHERE lower(email)=?", (email,))
    if cur.rowcount: revoke(email)
    return cur.rowcount
def set_avatar(email, avatar_data):
    with _L, _c() as c:
        c.execute("UPDATE app_users SET avatar=? WHERE lower(email)=?", (avatar_data, email.lower()))
        c.execute("INSERT OR IGNORE INTO user_prefs(email) VALUES(?)", (email.lower(),))
        c.execute("UPDATE user_prefs SET avatar=? WHERE lower(email)=?", (avatar_data, email.lower()))
    return True, "Avatar updated."