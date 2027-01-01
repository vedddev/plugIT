"""The first account runs the gateway; everyone after it needs an invite."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from database.connection import session
from database.initialization import initialize_database

PASSWORD = "safe-pass-123"


@pytest.fixture
def people(rig):
    """``rig.client`` is the admin; this signs up others, each in a fresh browser."""
    from api import server

    def sign_up(email, invite=None):
        client = TestClient(server.app, raise_server_exceptions=False)
        client.reply = client.post("/auth/register", json={"email": email, "password": PASSWORD, "invite": invite})
        return client

    return sign_up


def invite(rig, **body):
    return rig.client.post("/admin/invites", json=body).json()


def listed(rig):
    return rig.client.get("/admin/invites").json()["data"]


def test_first_account_is_the_admin(rig):
    assert rig.client.get("/auth/me").json()["role"] == "admin"


@pytest.mark.parametrize("code", [None, "", "made-up"])
def test_nobody_else_gets_in_without_a_valid_invite(rig, people, code):
    stranger = people("b@rig.test", code)
    assert stranger.reply.status_code == 403
    assert "invite" in stranger.reply.json()["detail"]
    assert stranger.get("/auth/me").status_code == 401


def test_invite_creates_an_ordinary_signed_in_user(rig, people):
    friend = people("b@rig.test", invite(rig)["token"])
    assert friend.reply.status_code == 201
    assert friend.get("/auth/me").json()["role"] == "user"


def test_invite_works_once(rig, people):
    token = invite(rig)["token"]
    people("b@rig.test", token)
    assert people("c@rig.test", token).reply.status_code == 403


def test_simultaneous_sign_ups_cannot_share_an_invite(rig, people):
    token = invite(rig)["token"]
    with ThreadPoolExecutor(6) as pool:
        codes = list(pool.map(lambda i: people(f"u{i}@rig.test", token).reply.status_code, range(6)))
    assert sorted(codes) == [201] + [403] * 5


def test_simultaneous_first_accounts_make_one_admin(rig, people):
    with session() as connection:
        connection.execute("DELETE FROM users WHERE id != 'legacy-system'")
    with ThreadPoolExecutor(6) as pool:
        codes = list(pool.map(lambda i: people(f"u{i}@rig.test").reply.status_code, range(6)))
    assert sorted(codes) == [201] + [403] * 5


def test_expired_invite_is_refused(rig, people):
    token = invite(rig)["token"]
    with session() as connection:
        connection.execute("UPDATE invites SET expires_at = '2026-01-01T00:00:00+00:00'")
    assert people("b@rig.test", token).reply.status_code == 403
    assert listed(rig)[0]["status"] == "expired"


def test_cancelled_invite_is_refused(rig, people):
    created = invite(rig)
    assert rig.client.post(f"/admin/invites/{created['id']}/revoke").json()["status"] == "revoked"
    assert people("b@rig.test", created["token"]).reply.status_code == 403


def test_failed_sign_up_does_not_use_up_the_invite(rig, people):
    token = invite(rig)["token"]
    assert people("a@rig.test", token).reply.status_code == 409
    assert people("b@rig.test", token).reply.status_code == 201


def test_list_shows_who_joined_but_never_the_token(rig, people):
    created = invite(rig, note="For Sam")
    people("b@rig.test", created["token"])
    [row] = listed(rig)
    assert (row["note"], row["status"], row["used_by"]) == ("For Sam", "used", "b@rig.test")
    assert "token" not in row
    with session() as connection:
        assert created["token"] not in str([tuple(r) for r in connection.execute("SELECT * FROM invites")])


def test_only_the_admin_manages_invites(rig, people):
    created = invite(rig)
    friend = people("b@rig.test", created["token"])
    for client, status in ((friend, 403), (people("c@rig.test"), 401)):
        assert client.get("/admin/invites").status_code == status
        assert client.post("/admin/invites", json={}).status_code == status
        assert client.post(f"/admin/invites/{created['id']}/revoke").status_code == status


def test_server_key_can_invite(rig, people, monkeypatch):
    monkeypatch.setenv("SMARTLLM_ADMIN_KEY", "server-secret")
    token = people("c@rig.test").post("/admin/invites", json={}, headers={"X-Admin-Key": "server-secret"}).json()["token"]
    assert people("b@rig.test", token).reply.status_code == 201


def test_unknown_invite_is_404(rig):
    assert rig.client.post("/admin/invites/nope/revoke").status_code == 404


def test_page_can_tell_whether_an_invite_is_needed(rig):
    assert rig.client.get("/auth/registration").json() == {"invite_required": True}
    with session() as connection:
        connection.execute("DELETE FROM users WHERE id != 'legacy-system'")
    assert rig.client.get("/auth/registration").json() == {"invite_required": False}


def roles():
    with session() as connection:
        return dict(connection.execute("SELECT email, role FROM users WHERE id != 'legacy-system'").fetchall())


def test_existing_install_makes_the_oldest_account_admin(rig, people):
    people("b@rig.test", invite(rig)["token"])
    with session() as connection:
        connection.execute("UPDATE users SET role = 'user' WHERE id != 'legacy-system'")
    initialize_database()
    assert roles() == {"a@rig.test": "admin", "b@rig.test": "user"}


def test_restart_does_not_replace_the_admin(rig, people):
    people("b@rig.test", invite(rig)["token"])
    with session() as connection:
        connection.execute("UPDATE users SET role = CASE email WHEN 'b@rig.test' THEN 'admin' ELSE 'user' END WHERE id != 'legacy-system'")
    initialize_database()
    assert roles() == {"a@rig.test": "user", "b@rig.test": "admin"}
