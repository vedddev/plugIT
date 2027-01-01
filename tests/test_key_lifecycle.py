"""Revoked keys stay revoked, and every accepted expiry date works."""

from datetime import datetime, timedelta, timezone

import pytest

from errors.exceptions import AuthenticationError


def status(rig, key):
    return rig.client.get("/v1/models", headers={"Authorization": f"Bearer {key}"}).status_code


def create(rig, expires_at):
    return rig.client.post("/admin/api-keys", json={"name": "temporary", "expires_at": expires_at}).json()


def wall_clock(hours):
    """An ISO time without a timezone, ``hours`` from now in UTC."""
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).replace(tzinfo=None).isoformat()


def test_rotating_a_revoked_key_does_not_revive_it(rig):
    rig.client.post(f"/admin/api-keys/{rig.key_id}/revoke")
    reply = rig.client.post(f"/admin/api-keys/{rig.key_id}/rotate")
    assert reply.status_code == 409
    assert "revoked" in reply.json()["detail"]
    assert "sk-smartllm-" not in reply.text
    assert rig.client.get(f"/admin/api-keys/{rig.key_id}").json()["is_active"] == 0


def test_rotating_an_active_key_replaces_its_secret(rig):
    old = rig.headers["Authorization"].removeprefix("Bearer ")
    new = rig.client.post(f"/admin/api-keys/{rig.key_id}/rotate").json()["key"]
    assert (status(rig, old), status(rig, new)) == (401, 200)


def test_rotating_an_unknown_key_is_404(rig):
    assert rig.client.post("/admin/api-keys/nope/rotate").status_code == 404


@pytest.mark.parametrize("hours, expected", [(1, 200), (-1, 401)])
def test_expiry_without_a_timezone_means_utc(rig, hours, expected):
    key = create(rig, wall_clock(hours))
    assert key["expires_at"].endswith("+00:00")
    assert status(rig, key["key"]) == expected


def test_expiry_keeps_the_timezone_it_was_given(rig):
    soon = datetime.now(timezone(timedelta(hours=5, minutes=30))) + timedelta(hours=1)
    assert status(rig, create(rig, soon.isoformat())["key"]) == 200
    assert status(rig, create(rig, (soon - timedelta(hours=2)).isoformat())["key"]) == 401


@pytest.mark.parametrize("hours", [1, -1])
def test_keys_already_saved_without_a_timezone_work(rig, hours):
    record, key = rig.store.create("old")
    with rig.store._connection() as connection:
        connection.execute("UPDATE api_keys SET expires_at = ? WHERE id = ?", (wall_clock(hours), record["id"]))
    if hours > 0:
        assert rig.store.authenticate(key)["id"] == record["id"]
    else:
        with pytest.raises(AuthenticationError):
            rig.store.authenticate(key)
