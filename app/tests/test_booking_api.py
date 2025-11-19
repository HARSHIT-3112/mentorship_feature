import pytest
from types import SimpleNamespace
from datetime import datetime, timedelta
from unittest.mock import AsyncMock
from sqlalchemy.orm import sessionmaker

from app.db.models.availability import MentorAvailability
from app.db.models.booking import Booking
from app.services.booking_service import create_booking_async
from app.dependencies import get_current_user
from unittest.mock import AsyncMock, MagicMock
import asyncio


def _iso(dt: datetime) -> str:
    return dt.replace(microsecond=0).isoformat()


@pytest.mark.usefixtures("db_session")
@pytest.mark.asyncio
async def test_create_booking_flow_mocked(client, db_session, create_test_user, monkeypatch):
    mentor = create_test_user["mentor"]
    student = create_test_user["student"]
    user = create_test_user["user"]

    # create a slot 4 hours from now
    start = datetime.utcnow().replace(minute=0, second=0, microsecond=0) + timedelta(hours=4)
    end = start + timedelta(hours=1)
    slot = MentorAvailability(mentor_id=mentor.id, start_time=start, end_time=end)
    db_session.add(slot)
    db_session.commit()

    # Patch Redis completely
    fake_redis = MagicMock()
    fake_redis.set = AsyncMock(return_value=True)
    fake_redis.delete = AsyncMock(return_value=True)
    fake_redis.ttl = AsyncMock(return_value=100)
    fake_redis.ping = AsyncMock(return_value=True)

    monkeypatch.setattr("app.managers.redis_manager.get_redis", AsyncMock(return_value=fake_redis))
    monkeypatch.setattr("app.services.booking_service.lock_slot", AsyncMock(return_value=True))
    monkeypatch.setattr("app.services.booking_service.unlock_slot", AsyncMock(return_value=True))

    # Override current user
    client.app.dependency_overrides[get_current_user] = lambda: user

    Engine = db_session.get_bind()
    SessionLocal = sessionmaker(bind=Engine)
    new_session = SessionLocal()

    try:
        # Lock via endpoint (TestClient can be used from async tests)
        resp_lock = client.post(f"/availability/{slot.id}/lock")
        assert resp_lock.status_code == 200

        # Create booking — await the async function
        booking_input = SimpleNamespace(
            slotId=slot.id,
            mentor_id=mentor.id,
            goalsText="Help me learn X",
            documents=None,
        )
        booking_obj = await create_booking_async(new_session, booking_input, user)
        assert booking_obj.mentor_id == mentor.id

        new_session.commit()
        new_session.close()

        # Verify slot is booked
        db_session.expire(slot)
        db_session.refresh(slot)
        assert slot.is_booked is True

        # Confirm via endpoint
        resp_confirm = client.post(f"/availability/{slot.id}/confirm")
        assert resp_confirm.status_code == 200

        # Ensure our mocks were called
        fake_redis.set.assert_called()
        fake_redis.delete.assert_called()

    finally:
        client.app.dependency_overrides.pop(get_current_user, None)
        try:
            new_session.close()
        except Exception:
            pass

@pytest.mark.usefixtures("db_session")
def test_lock_rejects_already_booked_slot_mocked(client, db_session, create_test_user, monkeypatch):
    """
    Slot already booked → lock endpoint returns 400.
    """
    mentor = create_test_user["mentor"]
    user = create_test_user["user"]

    start = datetime.utcnow().replace(minute=0, second=0, microsecond=0) + timedelta(hours=2)
    end = start + timedelta(hours=1)
    slot = MentorAvailability(mentor_id=mentor.id, start_time=start, end_time=end, is_booked=True)
    db_session.add(slot)
    db_session.commit()

    monkeypatch.setattr('app.managers.redis_manager.lock_slot', AsyncMock(return_value=True))
    client.app.dependency_overrides[get_current_user] = lambda: user

    try:
        resp = client.post(f"/availability/{slot.id}/lock")
        assert resp.status_code == 400
    finally:
        client.app.dependency_overrides.pop(get_current_user, None)


@pytest.mark.usefixtures("db_session")
@pytest.mark.asyncio
async def test_lock_fails_when_redis_reports_locked_mocked(client, db_session, create_test_user, monkeypatch):
    # Setup test users
    mentor = create_test_user["mentor"]
    user = create_test_user["user"]

    # Create a mentor availability slot
    start = datetime.utcnow().replace(minute=0, second=0, microsecond=0) + timedelta(hours=6)
    end = start + timedelta(hours=1)
    slot = MentorAvailability(mentor_id=mentor.id, start_time=start, end_time=end)
    db_session.add(slot)
    db_session.commit()

    # Mock Redis lock to always fail
    monkeypatch.setattr("app.routes.availability.lock_slot", AsyncMock(return_value=False))
    monkeypatch.setattr("app.managers.redis_manager.get_redis", AsyncMock())

    # Override current_user dependency
    client.app.dependency_overrides[get_current_user] = lambda: user

    # Call the endpoint
    response = client.post(f"/availability/{slot.id}/lock")

    # Assert the status code matches the endpoint behavior (409 Conflict)
    assert response.status_code == 409
    assert response.json()["detail"] == "Slot is already locked"



@pytest.fixture(autouse=True)
def clear_overrides(client):
    yield
    client.app.dependency_overrides.clear()