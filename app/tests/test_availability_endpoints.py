import pytest
from datetime import datetime, timedelta
from app.db.models.models_realtime import ChatMessage, Notification
from app.db.models.mentor import Mentor
from app.db.models.availability import MentorAvailability
from app.managers.redis_manager import lock_slot as real_lock_slot, unlock_slot as real_unlock
from app.main import app
from app.dependencies import get_current_user
from unittest.mock import AsyncMock


@pytest.fixture()
def patch_mentor_user(client, db_session, create_test_user):
    """
    Ensure get_current_user returns the mentor user for protected mentor endpoints.
    """
    user = create_test_user["user"]

    # override dependency
    async def _fake_current_user():
        return user

    app.dependency_overrides[get_current_user] = _fake_current_user

    yield create_test_user

    # cleanup override after test
    app.dependency_overrides.clear()


def test_create_availability_validation_and_overlap(client, db_session, patch_mentor_user):
    mentor = patch_mentor_user["mentor"]

    # override dependency to always return the mentor's user
    async def _fake_current_user():
        return patch_mentor_user["mentor"].user  # <- return mentor's user

    app.dependency_overrides[get_current_user] = _fake_current_user

    # build times
    start = (datetime.utcnow().replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)).isoformat()
    end = (datetime.fromisoformat(start) + timedelta(hours=1)).isoformat()
    payload = {"start_time": start, "end_time": end}

    # create slot
    res = client.post("/availability/", json=payload)
    assert res.status_code in (200, 201)
    slot = res.json()
    assert slot["mentor_id"] == mentor.id or slot.get("mentor_id") == mentor.id

    # try overlapping slot -> should return 400
    res2 = client.post("/availability/", json={"start_time": start, "end_time": end})
    assert res2.status_code == 400

    # invalid minute not zero
    bad_start = (datetime.utcnow().replace(minute=15, second=0, microsecond=0) + timedelta(hours=2)).isoformat()
    bad_end = (datetime.fromisoformat(bad_start) + timedelta(hours=1)).isoformat()
    res3 = client.post("/availability/", json={"start_time": bad_start, "end_time": bad_end})
    assert res3.status_code == 400

    # clear overrides after test
    app.dependency_overrides.clear()


def test_lock_and_confirm_flow(client, db_session, patch_mentor_user, monkeypatch):
    # Setup: create a slot in DB directly
    mentor = patch_mentor_user["mentor"]
    start = datetime.utcnow().replace(minute=0, second=0, microsecond=0) + timedelta(hours=3)
    end = start + timedelta(hours=1)
    slot = MentorAvailability(mentor_id=mentor.id, start_time=start, end_time=end)
    db_session.add(slot)
    db_session.commit()

    # monkeypatch lock_slot and unlock_slot
    async def fake_lock_slot(_id):
        return True

    async def fake_unlock_slot(_id):
        return True

    fake_redis = AsyncMock()
    fake_redis.ping = AsyncMock(return_value=True)
    fake_redis.set = AsyncMock(return_value=True)
    fake_redis.delete = AsyncMock(return_value=True)

    async def fake_get_redis():
        return fake_redis

    monkeypatch.setattr('app.managers.redis_manager.lock_slot', fake_lock_slot)
    monkeypatch.setattr('app.managers.redis_manager.unlock_slot', fake_unlock_slot)
    monkeypatch.setattr('app.managers.redis_manager.get_redis', fake_get_redis)

    # lock
    r = client.post(f"/availability/{slot.id}/lock")
    assert r.status_code == 200
    assert r.json()["slot_id"] == slot.id

    # confirm
    r2 = client.post(f"/availability/{slot.id}/confirm")
    assert r2.status_code == 200
    assert r2.json()["slot_id"] == slot.id

    # reload slot from DB
    s = db_session.query(MentorAvailability).filter_by(id=slot.id).first()
    assert s.is_booked is True


@pytest.fixture(autouse=True)
def clear_overrides(client):
    yield
    client.app.dependency_overrides.clear()