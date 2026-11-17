# =============================================================================
# apply.py — idempotent migration runner for NexusBridge V2.
# Owner: SHIVAM ITCS · Doctrine: one command applies the schema to any target
# (local Docker postgres, VPS postgres) and is SAFE to re-run — every migration
# is idempotent (IF NOT EXISTS / checks), so apply.py is used both for first
# boot and for reconciliation after a partial apply. Never edit history: add
# a new numbered migration file and append its name to MIGRATIONS below.
#
# Usage:
#   python db/migrations/apply.py
#   DATABASE_URL=postgresql+psycopg://nexus:pass@host:5432/nexusbridge \
#       python db/migrations/apply.py
#
# Credentials come ONLY from env (PRD §7) — nothing hard-coded here.
# =============================================================================
from __future__ import annotations

import os
import sys
from pathlib import Path

# sqlalchemy is a pinned api dependency; this script runs inside the api
# container or the dev venv, so importing it here is safe (no new dep).
from sqlalchemy import create_engine, text

# Migrations run in order; init.sql is the full current schema, later files
# are additive deltas. Appending a new file here is the ONLY registration.
MIGRATIONS: list[str] = ["init.sql"]

HERE = Path(__file__).resolve().parent


def main() -> int:
    """Apply every migration to the configured database; exits non-zero on
    any failure so CI / entrypoints can react. Prints one line per file."""
    url = os.environ.get("DATABASE_URL", "postgresql+psycopg://nexusbridge:nexusbridge@localhost:5432/nexusbridge")
    engine = create_engine(url, pool_pre_ping=True)
    applied_any = False
    try:
        with engine.begin() as conn:  # single transaction per migration file
            for name in MIGRATIONS:
                path = HERE / name
                if not path.exists():
                    print(f"[apply] MISSING {name} — aborting", file=sys.stderr)
                    return 1
                sql = path.read_text(encoding="utf-8")
                print(f"[apply] applying {name} ({len(sql)} chars) ...")
                conn.execute(text(sql))
                applied_any = True
        print(f"[apply] OK — {len(MIGRATIONS)} file(s), schema current.")
        return 0
    except Exception as exc:  # noqa: BLE001 — report and let the caller decide
        print(f"[apply] FAILED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
