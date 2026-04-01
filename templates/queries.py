"""
<Skill name> database queries.

All functions open their own connection to <name>.db.
See SKILL-SPEC.md section 8.
"""
from __future__ import annotations

import sqlite3

from openkiln import config


def _connection() -> sqlite3.Connection:
    """Opens a connection to <name>.db."""
    db_path = config.get().skill_db_path("<name>")
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


# ── Example: Upsert ──────────────────────────────────────────

# def upsert_thing(thing: dict) -> None:
#     """Insert or update a thing from API data."""
#     conn = _connection()
#     try:
#         conn.execute(
#             """
#             INSERT INTO things (id, name, status, synced_at)
#             VALUES (?, ?, ?, datetime('now'))
#             ON CONFLICT(id) DO UPDATE SET
#                 name = excluded.name,
#                 status = excluded.status,
#                 synced_at = datetime('now')
#             """,
#             (thing.get("id"), thing.get("name"), thing.get("status")),
#         )
#         conn.commit()
#     finally:
#         conn.close()


# ── Example: Read ────────────────────────────────────────────

# def list_things() -> list[sqlite3.Row]:
#     conn = _connection()
#     try:
#         return conn.execute("SELECT * FROM things ORDER BY id DESC").fetchall()
#     finally:
#         conn.close()


# ── Example: Dedup ───────────────────────────────────────────

# def get_pushed_emails(target_id: int) -> set[str]:
#     """Get set of emails already pushed to a target."""
#     conn = _connection()
#     try:
#         rows = conn.execute(
#             "SELECT email FROM pushes WHERE target_id = ?",
#             (target_id,),
#         ).fetchall()
#         return {row["email"] for row in rows}
#     finally:
#         conn.close()
