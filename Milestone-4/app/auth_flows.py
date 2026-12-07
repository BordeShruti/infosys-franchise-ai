"""Signup and password-recovery routes for the main FranchiseOps FastAPI app.
These routes share the existing users table and JWT configuration; they do not
create a second auth database or a separate FastAPI application.
"""
import hashlib, hmac, json, re, secrets, smtplib, ssl, sqlite3, time, jwt
from contextlib import contextmanager
from email.message import EmailMessage
from fastapi import APIRouter, HTTPException, Request
import auth
import config
import db

router = APIRouter()

SECURITY_QUESTIONS = [
    "What is your favourite teacher's name?",
    "What is the name of your first school?",
    "What is your childhood nickname?",
    "What is the name of your favourite childhood friend?",
    "What was your first pet's name?",
]
OTP_EXPIRY_SECONDS = 300
OTP_RESEND_COOLDOWN = 30
OTP_MAX_ATTEMPTS = 5
ANSWER_MAX_ATTEMPTS = 5
ANSWER_LOCK_SECONDS = 15 * 60
RESET_TOKEN_SECONDS = 10 * 60

@contextmanager
def _connection():
    conn = db.get_conn()
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def _json(request_data):
    if not isinstance(request_data, dict):
        raise HTTPException(400, "Invalid request body.")
    return request_data

def _clean_email(value):
    email = str(value or "").strip().lower()
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(422, "Enter a valid email address.")
    return email

def _validate_password(password):
    password = str(password or "")
    if len(password.encode("utf-8")) > 72:
        raise HTTPException(422, "Password must not exceed 72 UTF-8 bytes.")
    if len(password) < 8:
        raise HTTPException(422, "Password must contain at least 8 characters.")
    if any(ch.isspace() for ch in password):
        raise HTTPException(422, "Password must not contain spaces or whitespace.")
    if not re.search(r"[A-Z]", password):
        raise HTTPException(422, "Password must contain at least one uppercase letter.")
    if not re.search(r"[a-z]", password):
        raise HTTPException(422, "Password must contain at least one lowercase letter.")
    if not re.search(r"[0-9]", password):
        raise HTTPException(422, "Password must contain at least one number.")
    if not re.search(r"[^A-Za-z0-9\s]", password):
        raise HTTPException(422, "Password must contain at least one special character.")
    return password

def _answer_hash(answer, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", str(answer).strip().casefold().encode("utf-8"), salt.encode("utf-8"), 160_000).hex()
    return f"{salt}:{digest}"

def _verify_answer(answer, stored):
    if not answer or not stored:
        return False
    try:
        salt, expected = str(stored).split(":", 1)
        actual = hashlib.pbkdf2_hmac("sha256", str(answer).strip().casefold().encode("utf-8"), salt.encode("utf-8"), 160_000).hex()
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False

def _otp_digest(email, otp):
    secret = str(config.JWT_SECRET_KEY).encode("utf-8")
    return hmac.new(secret, f"otp:{email}:{otp}".encode("utf-8"), hashlib.sha256).hexdigest()

def _is_admin_locked(user):
    if not user:
        return False
    # The second condition supports older rows created before admin_locked existed.
    return bool(user["admin_locked"] or 0) or (str(user["account_status"] or "").lower() == "locked" and not user["lock_until"])

def _deny_admin_locked(user):
    if _is_admin_locked(user):
        raise HTTPException(403, "This account has been locked by an administrator. Sign-in and password recovery are disabled. Please contact your administrator.")

def _get_user_by_email(conn, email):
    return conn.execute(
        "SELECT id, username, email, role, account_status, lock_until, COALESCE(admin_locked,0) AS admin_locked, security_question, security_answer, security_answer_hash FROM users WHERE email=? COLLATE NOCASE",
        (email,)
    ).fetchone()

def _fake_question(email):
    idx = int(hashlib.sha256(("question:" + email).encode()).hexdigest(), 16) % len(SECURITY_QUESTIONS)
    return SECURITY_QUESTIONS[idx]

def _issue_reset_token(conn, user):
    now = int(time.time())
    jti = secrets.token_urlsafe(24)
    expiry = now + RESET_TOKEN_SECONDS
    payload = {"sub": user["email"], "uid": int(user["id"]), "purpose": "reset", "jti": jti, "iat": now, "exp": expiry}
    token = jwt.encode(payload, config.JWT_SECRET_KEY, algorithm="HS256")
    conn.execute("INSERT INTO auth_reset_tokens(jti,user_id,expires_at,used) VALUES(?,?,?,0)", (jti, user["id"], expiry))
    return token

def _send_otp_email(to_email, otp):
    """Send the recovery OTP as a branded HTML email with a plain-text fallback.

    A successful return means Gmail's SMTP server accepted the message. It does
    not guarantee inbox placement; recipients may still see it in Spam/Promotions.
    """
    import logging
    from email.utils import formatdate, make_msgid

    email_id = str(getattr(config, "EMAIL_ID", "") or "").strip()
    email_password = str(getattr(config, "EMAIL_PASSWORD", "") or "").replace(" ", "")
    if not email_id or not email_password:
        raise HTTPException(
            503,
            "Email OTP is not configured. Add EMAIL_ID (sender Gmail address) and EMAIL_PASSWORD (Gmail App Password) to Colab Secrets, enable notebook access, then restart the runtime."
        )

    # OTP is generated server-side and constrained to six digits by otp_request().
    if not re.fullmatch(r"[0-9]{6}", str(otp)):
        raise HTTPException(500, "Could not create a valid verification code. Please try again.")

    message = EmailMessage()
    message["Subject"] = "FranchiseOps AI | Security Verification Code"
    message["From"] = email_id
    message["To"] = to_email
    message["Date"] = formatdate(localtime=True)
    message["Message-ID"] = make_msgid()

    plain_text = (
        "SECURITY VERIFICATION\n\n"
        "Use the code below to access your account.\n\n"
        f"{otp}\n\n"
        "VALID FOR 5 MINUTES\n\n"
        "If you did not request this code, you can safely ignore this email. "
        "Never share your verification code with anyone."
    )
    message.set_content(plain_text)

    # Table-based, inline-styled HTML for reliable rendering in Gmail and mobile clients.
    html_body = f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="margin:0;padding:24px 10px;background:#f7fafc;font-family:Arial,Helvetica,sans-serif;color:#282344;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="border-collapse:collapse;">
    <tr><td align="center">
      <table role="presentation" width="640" cellspacing="0" cellpadding="0" border="0" style="width:100%;max-width:640px;background:#ffd900;border:3px solid #282344;border-radius:22px;border-collapse:separate;">
        <tr><td align="center" style="padding:38px 34px 42px;">
          <h1 style="margin:8px 0 24px;font-size:27px;line-height:1.25;font-weight:700;color:#282344;">🔐 Security Verification</h1>
          <p style="margin:0 0 38px;font-size:20px;line-height:1.5;font-weight:700;color:#282344;">Use the code below to access your account.</p>
          <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background:#ffffff;border:3px dashed #282344;border-collapse:separate;">
            <tr><td align="center" style="padding:30px 12px;">
              <div style="font-size:50px;line-height:1.2;font-weight:800;letter-spacing:11px;color:#282344;white-space:nowrap;">{otp}</div>
            </td></tr>
          </table>
          <p style="margin:38px 0 20px;font-size:16px;line-height:1.4;font-weight:700;color:#282344;">VALID FOR 5 MINUTES</p>
          <p style="margin:26px 0 0;font-size:13px;line-height:1.6;color:#282344;">If you did not request this code, you can safely ignore this email.<br>Never share your verification code with anyone.</p>
        </td></tr>
      </table>
    </td></tr>
  </table>
</body>
</html>"""
    message.add_alternative(html_body, subtype="html")

    try:
        with smtplib.SMTP_SSL(
            "smtp.gmail.com", 465,
            context=ssl.create_default_context(),
            timeout=25
        ) as smtp:
            smtp.ehlo()
            smtp.login(email_id, email_password)
            refused = smtp.send_message(message)
            if refused:
                raise smtplib.SMTPRecipientsRefused(refused)
        logging.getLogger("franchiseops.auth.email").info(
            "Gmail SMTP accepted a password-recovery OTP message; inbox placement is not guaranteed."
        )
    except smtplib.SMTPAuthenticationError as exc:
        logging.getLogger("franchiseops.auth.email").exception("Gmail SMTP authentication failed while sending OTP.")
        raise HTTPException(
            502,
            "Gmail rejected the sender credentials. Verify EMAIL_ID and use a Gmail App Password in EMAIL_PASSWORD, then restart the runtime."
        ) from exc
    except smtplib.SMTPRecipientsRefused as exc:
        logging.getLogger("franchiseops.auth.email").exception("Gmail SMTP refused the OTP recipient.")
        raise HTTPException(
            502,
            "The recipient email server refused this address. Check the registered email address and try again."
        ) from exc
    except Exception as exc:
        logging.getLogger("franchiseops.auth.email").exception("OTP email delivery failed.")
        raise HTTPException(
            502,
            "The OTP email could not be submitted to Gmail. Check the sender's Gmail App Password, internet connection, and recipient address, then try again."
        ) from exc

@router.post("/api/auth/signup", status_code=201)
async def signup(request: Request):
    data = _json(await request.json())
    username = str(data.get("username") or "").strip()
    email = _clean_email(data.get("email"))
    password = _validate_password(data.get("password"))
    confirm = str(data.get("confirm_password") or "")
    question = str(data.get("security_question") or "")
    answer = str(data.get("security_answer") or "").strip()
    if len(username) < 3 or len(username) > 50 or not re.fullmatch(r"[A-Za-z0-9._-]+", username):
        raise HTTPException(422, "Username must be 3–50 characters and use only letters, numbers, dots, dashes or underscores.")
    if password != confirm:
        raise HTTPException(422, "Passwords do not match.")
    if question not in SECURITY_QUESTIONS:
        raise HTTPException(422, "Please choose a valid security question.")
    if not answer or len(answer) > 200:
        raise HTTPException(422, "Please enter a security answer of 1–200 characters.")
    # Public self-registration must never grant privileged roles. Admins can change
    # a user's role later from the existing Platform Admin page.
    password_hash = auth.hash_password(password)
    answer_hash = _answer_hash(answer)
    try:
        with _connection() as conn:
            conn.execute(
                "INSERT INTO users(username,email,password_hash,role,outlet_id,security_question,security_answer_hash,failed_attempts,lock_until,account_status,admin_locked,password_changed_at) VALUES(?,?,?,'Staff',NULL,?,?,0,NULL,'active',0,0)",
                (username, email, password_hash, question, answer_hash)
            )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(409, "That username or email is already registered.") from exc
    return {"message": "Account created successfully with Staff access. Please sign in. An administrator can update your role if required."}

@router.post("/api/auth/forgot/security-question")
async def security_question(request: Request):
    data = _json(await request.json())
    email = _clean_email(data.get("email"))
    with _connection() as conn:
        user = _get_user_by_email(conn, email)
        _deny_admin_locked(user)
        question = (user["security_question"] if user else None) or _fake_question(email)
    return {"question": question}

@router.post("/api/auth/forgot/security-verify")
async def security_verify(request: Request):
    data = _json(await request.json())
    email = _clean_email(data.get("email"))
    answer = str(data.get("answer") or "").strip()
    if not answer or len(answer) > 200:
        raise HTTPException(422, "Please enter your security answer.")
    now = int(time.time())
    with _connection() as conn:
        user = _get_user_by_email(conn, email)
        _deny_admin_locked(user)
        throttle = conn.execute("SELECT attempts,locked_until FROM auth_recovery_attempts WHERE email=? COLLATE NOCASE", (email,)).fetchone()
        if throttle and int(throttle["locked_until"] or 0) > now:
            mins = max(1, (int(throttle["locked_until"]) - now + 59) // 60)
            raise HTTPException(429, f"Too many incorrect answers. Try again in {mins} minute(s).")
        stored = user["security_answer_hash"] if user else None
        if stored:
            valid = _verify_answer(answer, stored)
        else:
            # Compatibility for legacy demo users whose recovery answer predates
            # hashed security answers. Newly registered users always use a hash.
            legacy = str(user["security_answer"] or "") if user else ""
            valid = bool(user and legacy and hmac.compare_digest(answer.casefold(), legacy.strip().casefold()))
        if valid:
            conn.execute("DELETE FROM auth_recovery_attempts WHERE email=? COLLATE NOCASE", (email,))
            token = _issue_reset_token(conn, user)
        else:
            attempts = (int(throttle["attempts"]) if throttle else 0) + 1
            locked_until = now + ANSWER_LOCK_SECONDS if attempts >= ANSWER_MAX_ATTEMPTS else 0
            if locked_until:
                attempts = 0
            conn.execute("INSERT INTO auth_recovery_attempts(email,attempts,locked_until) VALUES(?,?,?) ON CONFLICT(email) DO UPDATE SET attempts=excluded.attempts,locked_until=excluded.locked_until", (email, attempts, locked_until))
            token = None
    if not valid:
        raise HTTPException(400, "Incorrect security answer. Please try again.")
    return {"reset_token": token}

@router.post("/api/auth/forgot/otp/request")
async def otp_request(request: Request):
    data = _json(await request.json())
    email = _clean_email(data.get("email"))
    now = int(time.time())
    with _connection() as conn:
        user = _get_user_by_email(conn, email)
        _deny_admin_locked(user)
        existing = conn.execute("SELECT last_sent_at FROM auth_otp_records WHERE email=? COLLATE NOCASE", (email,)).fetchone()
        if existing and now - int(existing["last_sent_at"]) < OTP_RESEND_COOLDOWN:
            wait = max(1, OTP_RESEND_COOLDOWN - (now - int(existing["last_sent_at"])))
            raise HTTPException(429, f"Please wait {wait} seconds before requesting another OTP.")
    # Keep the response identical for registered and unregistered addresses to
    # prevent account enumeration. A 200 response alone does NOT prove an email
    # was sent when no account matches this address.
    generic = {
        "message": "Request processed. If this is the email registered to an active account, a 6-digit code has been sent. Check Inbox, Spam, and Promotions. The code is valid for 5 minutes.",
        "expires_in": OTP_EXPIRY_SECONDS,
        "resend_in": OTP_RESEND_COOLDOWN,
    }
    if not user:
        import logging
        logging.getLogger("franchiseops.auth.email").warning(
            "OTP request did not match an account; no email was sent (generic response returned)."
        )
        return generic
    otp = f"{secrets.randbelow(1_000_000):06d}"
    _send_otp_email(email, otp)
    sent_at = int(time.time())
    with _connection() as conn:
        # Recheck admin lock after the network call to close the race where an
        # administrator locks the user while the OTP email is being sent.
        current = _get_user_by_email(conn, email)
        _deny_admin_locked(current)
        conn.execute("INSERT INTO auth_otp_records(email,otp_hash,created_at,last_sent_at,attempts) VALUES(?,?,?,?,0) ON CONFLICT(email) DO UPDATE SET otp_hash=excluded.otp_hash,created_at=excluded.created_at,last_sent_at=excluded.last_sent_at,attempts=0", (email, _otp_digest(email, otp), sent_at, sent_at))
    return generic

@router.post("/api/auth/forgot/otp/verify")
async def otp_verify(request: Request):
    data = _json(await request.json())
    email = _clean_email(data.get("email"))
    otp = str(data.get("otp") or "").strip()
    if not re.fullmatch(r"[0-9]{6}", otp):
        raise HTTPException(422, "Enter all 6 digits of the OTP.")
    now = int(time.time())
    error_status = None
    error_message = None
    token = None
    with _connection() as conn:
        user = _get_user_by_email(conn, email)
        _deny_admin_locked(user)
        record = conn.execute("SELECT otp_hash,created_at,attempts FROM auth_otp_records WHERE email=? COLLATE NOCASE", (email,)).fetchone()
        if not user or not record:
            error_status, error_message = 400, "No active OTP. Please request a new OTP."
        elif now - int(record["created_at"]) >= OTP_EXPIRY_SECONDS:
            conn.execute("DELETE FROM auth_otp_records WHERE email=? COLLATE NOCASE", (email,))
            error_status, error_message = 400, "OTP expired. Please request a new OTP."
        elif int(record["attempts"]) >= OTP_MAX_ATTEMPTS:
            error_status, error_message = 429, "Maximum attempts reached. Please request a new OTP."
        else:
            conn.execute("UPDATE auth_otp_records SET attempts=attempts+1 WHERE email=? COLLATE NOCASE AND attempts<?", (email, OTP_MAX_ATTEMPTS))
            actual = _otp_digest(email, otp)
            if not hmac.compare_digest(actual, record["otp_hash"]):
                remaining = OTP_MAX_ATTEMPTS - (int(record["attempts"]) + 1)
                if remaining <= 0:
                    error_status, error_message = 429, "Maximum attempts reached. Please request a new OTP."
                else:
                    error_status, error_message = 400, f"Incorrect OTP. {remaining} attempt(s) remaining."
            else:
                token = _issue_reset_token(conn, user)
                conn.execute("DELETE FROM auth_otp_records WHERE email=? COLLATE NOCASE", (email,))
    # Raise only after the transaction commits, so failed OTP attempts and expiry
    # cleanup are persisted rather than rolled back by SQLite's context manager.
    if error_status:
        raise HTTPException(error_status, error_message)
    return {"reset_token": token}

@router.post("/api/auth/reset-password")
async def reset_password(request: Request):
    data = _json(await request.json())
    token = str(data.get("reset_token") or "")
    password = _validate_password(data.get("new_password"))
    if password != str(data.get("confirm_password") or ""):
        raise HTTPException(422, "Passwords do not match.")
    try:
        payload = jwt.decode(token, config.JWT_SECRET_KEY, algorithms=["HS256"], options={"require": ["exp", "iat", "jti", "sub"]})
    except jwt.PyJWTError as exc:
        raise HTTPException(400, "Your reset session expired. Please start again.") from exc
    if payload.get("purpose") != "reset":
        raise HTTPException(400, "Invalid reset session. Please start again.")
    now = int(time.time())
    with _connection() as conn:
        user = conn.execute("SELECT id,email,account_status,lock_until,COALESCE(admin_locked,0) AS admin_locked FROM users WHERE id=?", (payload.get("uid"),)).fetchone()
        _deny_admin_locked(user)
        record = conn.execute("SELECT user_id,expires_at,used FROM auth_reset_tokens WHERE jti=?", (payload.get("jti"),)).fetchone()
        if not record or int(record["used"]) or int(record["expires_at"]) <= now or int(record["user_id"]) != int(payload.get("uid", -1)):
            raise HTTPException(400, "This reset session has expired or has already been used. Please start again.")
        conn.execute("UPDATE users SET password_hash=?,password_changed_at=?,failed_attempts=0,lock_until=NULL,account_status='active' WHERE id=? AND COALESCE(admin_locked,0)=0", (auth.hash_password(password), now, user["id"]))
        conn.execute("UPDATE auth_reset_tokens SET used=1 WHERE jti=?", (payload["jti"],))
        conn.execute("DELETE FROM auth_otp_records WHERE email=? COLLATE NOCASE", (user["email"],))
        conn.execute("DELETE FROM auth_recovery_attempts WHERE email=? COLLATE NOCASE", (user["email"],))
    return {"message": "Password updated successfully. Please sign in."}