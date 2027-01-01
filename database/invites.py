"""Single-use invites. Only a hash of each token is stored, like session tokens."""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from database.connection import session

INVITE_TTL_DAYS = 7

_SELECT = """SELECT invites.*, users.email AS used_by_email
             FROM invites LEFT JOIN users ON users.id = invites.used_by"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _public(row) -> dict:
    if row["used_at"]:
        status = "used"
    elif row["revoked_at"]:
        status = "revoked"
    else:
        status = "active" if row["expires_at"] > _now() else "expired"
    return {"id": row["id"], "note": row["note"], "status": status, "created_at": row["created_at"],
            "expires_at": row["expires_at"], "used_at": row["used_at"], "used_by": row["used_by_email"]}


def _get(connection, invite_id: str) -> dict | None:
    row = connection.execute(f"{_SELECT} WHERE invites.id = ?", (invite_id,)).fetchone()
    return _public(row) if row else None


def create_invite(created_by: str, note: str | None = None) -> tuple[dict, str]:
    """Return the invite and its token, which cannot be read again."""
    token, invite_id = secrets.token_urlsafe(32), str(uuid4())
    expires_at = (datetime.now(timezone.utc) + timedelta(days=INVITE_TTL_DAYS)).isoformat()
    with session() as connection:
        connection.execute(
            "INSERT INTO invites (id, token_hash, note, created_by, created_at, expires_at) VALUES (?, ?, ?, ?, ?, ?)",
            (invite_id, _hash(token), note, created_by, _now(), expires_at),
        )
        return _get(connection, invite_id), token


def list_invites() -> list[dict]:
    with session() as connection:
        return [_public(row) for row in connection.execute(f"{_SELECT} ORDER BY invites.created_at DESC")]


def revoke_invite(invite_id: str) -> dict | None:
    """Cancel an unused invite. A used one is returned unchanged."""
    with session() as connection:
        connection.execute("UPDATE invites SET revoked_at = ? WHERE id = ? AND used_at IS NULL AND revoked_at IS NULL", (_now(), invite_id))
        return _get(connection, invite_id)


def usable_invite_id(connection, token: str | None) -> str | None:
    row = connection.execute(
        "SELECT id FROM invites WHERE token_hash = ? AND used_at IS NULL AND revoked_at IS NULL AND expires_at > ?",
        (_hash(token or ""), _now()),
    ).fetchone()
    return row["id"] if row else None


def mark_used(connection, invite_id: str, user_id: str) -> None:
    connection.execute("UPDATE invites SET used_by = ?, used_at = ? WHERE id = ?", (user_id, _now(), invite_id))
