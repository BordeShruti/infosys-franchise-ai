"""Standard JWT Authentication and Security Service for FranchiseOps AI."""
import datetime, hashlib, hmac, os, sqlite3
import jwt
from fastapi import Request, HTTPException
import config
from db import get_conn

JWT_SECRET = config.JWT_SECRET_KEY
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24

def hash_password(password: str) -> str:
    """Secure password hashing using PBKDF2-HMAC-SHA256 with unique 16-byte random salt."""
    salt = os.urandom(16).hex()
    h = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
    return f"{salt}:{h}"

def verify_password(password: str, stored_hash: str) -> bool:
    """Verifies password using the unique salt stored in the hash, with legacy fallback support."""
    if not password or not stored_hash:
        return False
    if ":" in stored_hash:
        try:
            salt, h_val = stored_hash.split(":", 1)
            computed = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
            return hmac.compare_digest(computed, h_val)
        except Exception:
            return False
    if "$" in stored_hash:
        try:
            salt, h_val = stored_hash.split("$", 1)
            computed = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()
            return hmac.compare_digest(computed, h_val)
        except Exception:
            return False
    # Legacy fixed-salt PBKDF2 fallback
    legacy = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), b"infosys_franchiseops_salt", 100_000).hex()
    if hmac.compare_digest(legacy, stored_hash):
        return True
    # Legacy plain SHA-256 fallback
    sha = hashlib.sha256(password.encode("utf-8")).hexdigest()
    if hmac.compare_digest(sha, stored_hash):
        return True
    return False

def create_access_token(user: dict, expires_delta: datetime.timedelta = None) -> str:
    """Generates a signed JWT access token containing subject, role, and outlet scope."""
    exp = datetime.datetime.utcnow() + (expires_delta or datetime.timedelta(hours=JWT_EXPIRATION_HOURS))
    payload = {
        "sub": user["email"],
        "email": user["email"],
        "username": user.get("username", user["email"]),
        "role": user.get("role", "Staff"),
        "outlet": user.get("outlet") or user.get("outlet_id"),
        "exp": exp,
        "iat": datetime.datetime.utcnow()
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return token if isinstance(token, str) else token.decode("utf-8")

def decode_token(token: str) -> dict:
    """Decodes and validates a JWT token. Raises HTTPException(401) on failure or expiry."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Authentication token has expired. Please log in again.")
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid authentication token.")

def get_authenticated_user(request: Request) -> dict:
    """
    Extracts, validates, and looks up the authenticated user from the database.
    Checks:
    1. Authorization header (Bearer <token>) or auth cookies ('token', 'access_token', 'session')
    2. JWT cryptographic validity and expiration
    3. User existence in SQLite database
    4. Account lock status:
       - If temporarily locked (lock_until > now), rejects with HTTP 403.
       - If lock_until is in the past, allows access (recovery).
       - If permanently locked (account_status == 'locked' and lock_until is NULL), rejects with HTTP 403.
    Returns server-side user dict: { id, email, username, role, outlet }
    """
    token = None
    auth_header = request.headers.get("authorization") or request.headers.get("Authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
    if not token:
        token = request.cookies.get("token") or request.cookies.get("access_token") or request.cookies.get("session")

    if not token:
        raise HTTPException(
            status_code=401,
            detail="Authentication required. Please provide a valid Bearer token or log in."
        )

    payload = decode_token(token)
    email = payload.get("sub") or payload.get("email")
    if not email:
        raise HTTPException(status_code=401, detail="Invalid token payload: missing subject.")

    with get_conn() as conn:
        row = conn.execute(
            "SELECT id, username, email, role, outlet_id, account_status, lock_until, COALESCE(admin_locked,0), COALESCE(password_changed_at,0) FROM users WHERE email = ?;",
            (email,)
        ).fetchone()

        if not row:
            raise HTTPException(status_code=401, detail="Authenticated user no longer exists in database.")

        uid, username, uemail, role, outlet_id, account_status, lock_until, admin_locked, password_changed_at = row

        now = datetime.datetime.utcnow()
        now_iso = now.isoformat()
        permanently_locked = bool(admin_locked) or (str(account_status or "").lower() == "locked" and not lock_until)
        if permanently_locked:
            raise HTTPException(status_code=403, detail="Account is locked by an administrator. Sign-in and password recovery are disabled. Please contact your administrator.")

        if lock_until and str(lock_until) > now_iso:
            raise HTTPException(
                status_code=403,
                detail=f"Account is temporarily locked until {lock_until}."
            )

        token_iat = int(payload.get("iat", 0) or 0)
        if token_iat < int(password_changed_at or 0):
            raise HTTPException(status_code=401, detail="Your session was invalidated. Please sign in again.")

        return {
            "id": uid,
            "username": username,
            "email": uemail,
            "role": role,
            "outlet": outlet_id
        }