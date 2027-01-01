"""Each user's token quota covers one calendar month (UTC), then starts again."""

from datetime import datetime, timezone

import pytest

from api.quota import QUOTA_LIMIT, check_quota
from database.connection import session
from errors.exceptions import QuotaExceededError

BODY = {"messages": [{"role": "user", "content": "hello"}]}
MID_MARCH = datetime(2026, 3, 15, tzinfo=timezone.utc)


def test_last_month_does_not_count(rig):
    rig.spend(QUOTA_LIMIT, "2026-02-28T23:59:59.999999Z")
    check_quota(rig.user["id"], now=MID_MARCH)


@pytest.mark.parametrize("when", ["2026-03-01T00:00:00Z", "2026-03-01T00:00:00.000001Z", "2026-03-14T12:00:00Z"])
def test_this_month_counts_from_its_first_instant(rig, when):
    rig.spend(QUOTA_LIMIT, when)
    with pytest.raises(QuotaExceededError):
        check_quota(rig.user["id"], now=MID_MARCH)


def test_usage_adds_up_within_the_month(rig):
    rig.spend(QUOTA_LIMIT - 1, "2026-03-02T00:00:00Z")
    check_quota(rig.user["id"], now=MID_MARCH)
    rig.spend(1, "2026-03-03T00:00:00Z")
    with pytest.raises(QuotaExceededError):
        check_quota(rig.user["id"], now=MID_MARCH)


@pytest.mark.parametrize("now, resets", [(MID_MARCH, "2026-04-01"), (datetime(2026, 12, 31, tzinfo=timezone.utc), "2027-01-01")])
def test_error_says_when_the_quota_resets(rig, now, resets):
    rig.spend(QUOTA_LIMIT, now.isoformat())
    with pytest.raises(QuotaExceededError, match=resets):
        check_quota(rig.user["id"], now=now)


def test_users_do_not_share_a_quota(rig):
    rig.spend(QUOTA_LIMIT, "2026-03-02T00:00:00Z")
    check_quota("another-user", now=MID_MARCH)


def test_a_new_key_or_the_playground_does_not_add_quota(rig):
    rig.spend(QUOTA_LIMIT)
    second = rig.client.post("/admin/api-keys", json={"name": "second"}).json()["key"]
    replies = [
        rig.client.post("/v1/chat/completions", headers={"Authorization": f"Bearer {second}"}, json=BODY),
        rig.client.post("/dashboard/playground/chat", json=BODY),
    ]
    assert [reply.status_code for reply in replies] == [429, 429]
    assert rig.provider.conversations == []


def test_keys_without_an_owner_share_the_legacy_quota(rig):
    _, key = rig.store.create("old key")
    with session() as connection:
        connection.execute(
            """INSERT INTO request_events (id, api_key_id, user_id, input_tokens, output_tokens, total_tokens, cost, success, created_at)
               VALUES ('e', 'another-old-key', 'legacy-system', 0, 0, ?, 0, 1, ?)""",
            (QUOTA_LIMIT, datetime.now(timezone.utc).isoformat()),
        )
    assert rig.client.post("/v1/chat/completions", headers={"Authorization": f"Bearer {key}"}, json=BODY).status_code == 429


def test_blocked_user_works_again_next_month(rig):
    rig.spend(QUOTA_LIMIT)
    blocked = rig.client.post("/v1/chat/completions", headers=rig.headers, json=BODY)
    assert (blocked.status_code, blocked.json()["error"]["code"]) == (429, "quota_exceeded")
    with session() as connection:
        connection.execute("UPDATE request_events SET created_at = '2026-01-31T23:59:59Z'")
    assert rig.client.post("/v1/chat/completions", headers=rig.headers, json=BODY).status_code == 200


def test_default_allows_real_use():
    assert QUOTA_LIMIT == 1_000_000


def test_lookup_uses_an_index_on_user_and_date(rig):
    with session() as connection:
        plan = connection.execute(
            "EXPLAIN QUERY PLAN SELECT SUM(total_tokens) FROM request_events WHERE user_id = ? AND created_at >= ?",
            ("u", "2026-03-01"),
        ).fetchall()
    assert "user_id=? AND created_at>?" in plan[0]["detail"]
