#!/bin/sh
set -eu

export APP_KIND="${APP_KIND:-Franchise}"
export APP_DATA_DIR="${APP_DATA_DIR:-/data}"
export PERSIST_DIR="${PERSIST_DIR:-$APP_DATA_DIR}"
export HF_HOME="${HF_HOME:-/hf_cache}"
export HF_HUB_CACHE="${HF_HUB_CACHE:-$HF_HOME/hub}"
export MPLCONFIGDIR="${MPLCONFIGDIR:-/tmp/matplotlib}"
export TZ="${TZ:-Asia/Kolkata}"
export PORT="${PORT:-8000}"
export AI_MODE="${AI_MODE:-auto}"

mkdir -p "$APP_DATA_DIR" "$APP_DATA_DIR/inbox" "$HF_HOME" "$HF_HUB_CACHE" "$MPLCONFIGDIR"

if [ ! -w "$APP_DATA_DIR" ]; then
    echo "[entrypoint] ERROR: $APP_DATA_DIR is not writable by $(id -un) (uid=$(id -u)). Check volume ownership." >&2
    exit 1
fi

if [ "$APP_KIND" = "Franchise" ]; then
    DB_NAME="franchise_database.db"
else
    DB_NAME="freight_database.db"
fi
DB_PATH_EFFECTIVE="$APP_DATA_DIR/$DB_NAME"

if [ -f "$DB_PATH_EFFECTIVE" ]; then
    echo "[entrypoint] Existing persistent database detected at $DB_PATH_EFFECTIVE (preserving existing data)."
else
    echo "[entrypoint] Fresh volume at $DB_PATH_EFFECTIVE; initializing schema cleanly..."
    python - <<'PYEOF'
import os, sys, csv
sys.path.insert(0, "/app")
from db import init_db
from seed_data import seed_all
import live_engine as LE, authx, data_feeder as FD, copilot_pro as CP

init_db()
seed_all()
LE.init_live_tables()
authx.init()
FD.init()

base_csv = "/app/taught_questions.csv"
if os.path.exists(base_csv) and len(CP.taught_rows()) < 50:
    with open(base_csv, "r", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            CP.teach(r.get("question") or r.get("q", ""), r.get("answer") or r.get("a", ""), r.get("keywords") or "", "admin")
    print(f"[entrypoint] Seeded {len(CP.taught_rows())} baseline Milestone-3 taught questions.")
PYEOF
fi

if [ "${IMPORT_VALIDATED_TAUGHT:-0}" = "1" ] && [ -f "/app/validated_taught_questions.csv" ]; then
    echo "[entrypoint] Checking validated Milestone-4 taught questions import..."
    python - <<'PYEOF'
import csv, sys
sys.path.insert(0, "/app")
import copilot_pro as CP

with CP._tdb() as conn:
    existing = {row[0].strip().lower() for row in conn.execute("SELECT q FROM copilot_taught").fetchall()}

added = 0
with open("/app/validated_taught_questions.csv", "r", encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        q = (r.get("question") or r.get("q") or "").strip()
        if q and q.lower() not in existing:
            if CP.teach(q, r.get("answer") or r.get("a", ""), r.get("keywords") or "", "admin@infosys.com"):
                existing.add(q.lower())
                added += 1
print(f"[entrypoint] Validated dataset sync complete: {added} added, {len(CP.taught_rows())} total taught.")
PYEOF
fi

echo "[entrypoint] Starting FranchiseOps AI (APP_KIND=$APP_KIND, APP_DATA_DIR=$APP_DATA_DIR, AI_MODE=$AI_MODE, PORT=$PORT, user=$(id -un))"
exec uvicorn server:app --host 0.0.0.0 --port "$PORT" --workers 1 --timeout-graceful-shutdown 5
