import pandas as pd
import live_engine as LE
import blocks as B
from views_core import can
from fastapi import HTTPException

ROLE_OPTIONS = ["Admin", "Franchise Owner", "Store Manager", "Staff", "Auditor"]


def _account_rows(users):
    """Expose only non-sensitive fields needed by the account-management table."""
    rows = []
    for r in users.to_dict("records"):
        username = str(r.get("username") or "")
        email = str(r.get("email") or "")
        role = str(r.get("role") or "Staff")
        raw_status = r.get("account_status")
        status_value = str(raw_status if pd.notna(raw_status) else "active").lower()
        raw_admin_locked = r.get("admin_locked")
        admin_locked = bool(raw_admin_locked) if pd.notna(raw_admin_locked) else False
        raw_lock_until = r.get("lock_until")
        lock_until = raw_lock_until if pd.notna(raw_lock_until) and str(raw_lock_until).strip() else None
        raw_outlet = r.get("outlet_id")
        outlet = str(raw_outlet) if pd.notna(raw_outlet) and str(raw_outlet).strip() else "—"
        if admin_locked or (status_value == "locked" and not lock_until):
            status = "Locked by administrator"
            locked = True
        elif status_value == "locked" and lock_until:
            status = "Temporarily locked"
            locked = True
        else:
            status = "Active"
            locked = False
        rows.append({
            "username": username,
            "email": email,
            "role": role,
            "outlet": outlet,
            "status": status,
            "locked": locked,
        })
    return sorted(rows, key=lambda x: x["username"].casefold())


def admin_dashboard(c, tab=None):
    if not can(c, "users"):
        raise HTTPException(status_code=403, detail="Access denied. Admin role required.")

    with LE._DB_LOCK, LE.conn() as conn:
        users = pd.read_sql(
            "SELECT id, username, email, role, outlet_id, account_status, "
            "COALESCE(admin_locked,0) AS admin_locked, lock_until, created_at FROM users",
            conn
        )
        try:
            logs = pd.read_sql(
                "SELECT ts, actor, event, target, detail FROM audit_log "
                "ORDER BY audit_id DESC LIMIT 50", conn
            )
        except Exception:
            logs = pd.DataFrame(columns=["ts", "actor", "event", "target", "detail"])

    total = len(users)
    locked = sum(1 for r in _account_rows(users) if r["locked"])
    roles_text = " · ".join(f"{k}: {v}" for k, v in users["role"].value_counts().items()) if total else "No accounts yet"
    account_block = {
        "t": "admin_users",
        "rows": _account_rows(users),
        "current_username": str((c.get("user") or {}).get("username") or ""),
        "roles": ROLE_OPTIONS,
    }

    bl = [
        B.hero(None, "Admin Control Center", "Manage platform access, roles, and view system activity logs securely.", None, False),
        B.kpis(
            ("Total Users", total),
            ("Locked Accounts", locked, None, "Warning" if locked > 0 else "Low"),
            ("Users per Role", roles_text),
        ),
        B.card("Create New User", B.form("add_user", [
            {"name": "email", "label": "Email", "type": "text"},
            {"name": "username", "label": "Username", "type": "text"},
            {"name": "temp_pw", "label": "Temporary Password (min 8 chars)", "type": "password"},
            {"name": "role", "label": "Role", "type": "select", "options": ROLE_OPTIONS, "value": "Staff"},
        ], "Add User", "/api/admin/user/add", title="Create User", tone="primary")),
        B.card("Manage Accounts", account_block, sub="Search by username. Review each user's role and status, then perform account actions directly from that row."),
        B.card("System Activity Log (Latest 50)", B.table(logs, ["ts", "actor", B.pill_col("event"), "target", "detail"], search=True, h=300)),
    ]
    return B.page("Platform Admin", "System Security & User Access", bl)