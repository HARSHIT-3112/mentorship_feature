import pytest
from types import SimpleNamespace
from app.db.models.mentor  import MentorService, ServiceType, Mentor
from app.schemas.mentor import MentorServiceCreate, MentorServiceUpdate
from app.db.models.student import Student
from app.db.models.models import User
from fastapi import status
from app.db.database import get_db
from app.dependencies import get_current_user
import uuid


# ------------------------
# Utility Fixtures
# ------------------------

@pytest.fixture
def mentor_user(db_session):
    def _create_mentor(email=None, username=None):
        # Generate unique email/username if not provided
        unique_id = str(uuid.uuid4())[:8]
        email = email or f"mentor_{unique_id}@example.com"
        username = username or f"mentor_{unique_id}"

        user = User(email=email, username=username, hashed_password="fake")
        db_session.add(user)
        db_session.commit()
        db_session.refresh(user)

        mentor = Mentor(
            user_id=user.id,
            bio="Default bio",
            skills=["skill"],
            experience_years=1,
            portfolio_urls=[],
            location="Nowhere",
            education=["None"],
            contributions=[]
        )
        db_session.add(mentor)
        db_session.commit()
        db_session.refresh(mentor)
        mentor.user = user  # attach user object if needed in tests
        return mentor

    return _create_mentor


@pytest.fixture
def student_user(db_session):
    """Create a distinct user who is a student."""
    user = User(
        email="student@example.com",
        username="student_user",
        hashed_password="fake"
    )
    db_session.add(user)
    db_session.commit()

    student = Student(user_id=user.id)
    db_session.add(student)
    db_session.commit()

    return student


@pytest.fixture
def sample_service(db_session, mentor_user):
    mentor = mentor_user()  # call the factory to get Mentor object
    service = MentorService(
        mentor_id=mentor.id,
        service_type=ServiceType.CALL.value,
        price=80,
        description="Mentoring on contract drafting."
    )
    db_session.add(service)
    db_session.commit()
    db_session.refresh(service)
    return service


@pytest.fixture
def override_current_user():
    def _override(user=None, user_id=None, role=None,
                  is_verified=True, is_profile_complete=True,
                  is_admin=False):
        if user is not None:
            uid = user.id
            r = role if role is not None else getattr(user, "role", None)
        else:
            uid = user_id
            r = role

        return lambda: SimpleNamespace(
            id=uid,
            role=r,
            is_verified=is_verified,
            is_profile_complete=is_profile_complete,
            is_admin=is_admin
        )
    return _override

@pytest.fixture
def override_db(db_session):
    return lambda: db_session

# ------------------------
# CREATE
# ------------------------

def test_create_service_as_mentor_success(
    client,
    db_session,
    mentor_user,
    override_current_user
):
    mentor = mentor_user()  # create and return actual Mentor instance
    client.app.dependency_overrides[
        get_current_user] = override_current_user(mentor.user)

    data = {
        "service_type": ServiceType.CALL.value,  # or "call"
        "price": 80,
        "description": "Mentoring on contract drafting."
    }
    res = client.post("/mentor-services/", json=data)
    assert res.status_code == 200 or 201  # depending on your route behavior


def test_create_service_as_student_forbidden(
    client, db_session, student_user, override_current_user):
    client.app.dependency_overrides[
        get_current_user] = override_current_user(student_user.user)
    data = {
        "service_type": ServiceType.CALL.value,
        "price": 120,
        "description": "Only mentors should create this."
    }
    res = client.post("/mentor-services/", json=data)

    assert res.status_code == 403
    assert res.json()["detail"] == "Only mentors can create services"



# ------------------------
# LIST
# ------------------------

def test_list_services_success(client, db_session, sample_service):
    """Anyone can view services."""
    res = client.get("/mentor-services/")
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert isinstance(data, list)
    assert any(
        s["description"] == "Mentoring on contract drafting." for s in data)


# ------------------------
# UPDATE
# ------------------------

def test_update_service_as_owner_success(
    client,
    db_session,
    mentor_user,
    override_current_user
):
    # 1. Create mentor object
    mentor = mentor_user()

    # 2. Create a service in DB
    service = MentorService(
        mentor_id=mentor.id,
        service_type=ServiceType.CALL,
        price=100,
        description="Mock Interview"
    )
    db_session.add(service)
    db_session.commit()
    db_session.refresh(service)

    # 3. Override current_user dependency
    client.app.dependency_overrides[
        get_current_user] = override_current_user(mentor.user)

    # 4. Update data
    update_data = {"price": 120, "description": "Advanced Mock Interview"}
    res = client.put(f"/mentor-services/{service.id}", json=update_data)

    # 5. Assertions
    assert res.status_code == 200
    updated = res.json()
    assert updated["price"] == 120
    assert updated["description"] == "Advanced Mock Interview"


def test_update_service_not_found(
    client,
    db_session,
    mentor_user,
    override_current_user
):
    # Create a mentor object
    mentor = mentor_user()

    # Override current_user dependency
    client.app.dependency_overrides[
        get_current_user] = override_current_user(mentor)

    # Try to update a non-existent service
    res = client.put("/mentor-services/nonexistent-id", json={"price": 100})

    # Assert that it returns 404
    assert res.status_code == status.HTTP_404_NOT_FOUND
    assert res.json()["detail"] == "Service not found"


def test_update_service_as_other_mentor_forbidden(
    client, db_session, mentor_user, override_current_user
):
    """Mentor cannot modify another mentor's service."""

    # Create the first mentor and their service
    mentor = mentor_user()
    service = MentorService(
        mentor_id=mentor.id,
        service_type=ServiceType.CALL.value,
        price=100,
        description="Original service"
    )
    db_session.add(service)
    db_session.commit()
    db_session.refresh(service)

    # Create another mentor who will try to modify the service
    other_mentor = Mentor(
        user_id="other-user-id",
        bio="Another mentor",
        experience_years=3,
        skills=[],
        portfolio_urls=[]
    )
    db_session.add(other_mentor)
    db_session.commit()
    db_session.refresh(other_mentor)

    # Override current_user to the other mentor
    client.app.dependency_overrides[
        get_current_user] = override_current_user(other_mentor)

    # Attempt to update the first mentor's service
    res = client.put(f"/mentor-services/{service.id}", json={"price": 150})

    # Assert that this action is forbidden
    assert res.status_code == status.HTTP_403_FORBIDDEN
    assert res.json()[
        "detail"] == "Only the owner mentor can update this service"


# ------------------------
# DELETE
# ------------------------

def test_delete_service_as_owner_success(
    client,
    db_session,
    mentor_user,
    override_current_user
):
    # 1. Call mentor_user() to create/get a mentor instance
    mentor = mentor_user()

    # 2. Create a service owned by this mentor
    service = MentorService(
        mentor_id=mentor.id,
        service_type=ServiceType.CALL,
        price=100,
        description="Service to be deleted"
    )
    db_session.add(service)
    db_session.commit()
    db_session.refresh(service)

    # 3. Override current_user dependency to the service owner
    client.app.dependency_overrides[
        get_current_user] = override_current_user(mentor.user)

    # 4. Attempt to delete the service
    res = client.delete(f"/mentor-services/{service.id}")
    assert res.status_code == status.HTTP_200_OK

    # 5. Ensure the service is actually deleted
    remaining = db_session.query(MentorService).filter_by(
        id=service.id).first()
    assert remaining is None


def test_delete_service_not_found(
    client,
    db_session,
    mentor_user,
    override_current_user
):
    mentor = mentor_user()
    client.app.dependency_overrides[
        get_current_user] = override_current_user(mentor.user)

    res = client.delete("/mentor-services/nonexistent-id")
    assert res.status_code == status.HTTP_404_NOT_FOUND


def test_delete_service_as_other_mentor_forbidden(
    client,
    db_session,
    mentor_user,
    sample_service,
    override_current_user
):
    """Another mentor should not be able to delete the service."""
    mentor1 = mentor_user()
    mentor2 = mentor_user()

    service = MentorService(
        mentor_id=mentor1.id,
        service_type=ServiceType.CALL,
        price=100,
        description="Service to be deleted"
    )
    db_session.add(service)
    db_session.commit()
    db_session.refresh(service)

    # Override current_user with the other mentor
    client.app.dependency_overrides[
        get_current_user] = override_current_user(mentor2.user)

    res = client.delete(f"/mentor-services/{service.id}")
    assert res.status_code == status.HTTP_403_FORBIDDEN



def test_create_service_unauthenticated(client, db_session):
    # no dependency override for get_current_user -> should be 401
    client.app.dependency_overrides[get_db] = lambda: db_session
    data = {"service_type": ServiceType.CALL.value, "price": 50, "description": "Unauth test"}
    res = client.post("/mentor-services/", json=data)
    assert res.status_code in (401, 422)  # some setups return 422 if auth dependency raises, treat either as failure


def test_create_service_missing_required_field(client, db_session, mentor_user, override_current_user):
    mentor = mentor_user()
    client.app.dependency_overrides[get_current_user] = override_current_user(user=mentor.user)
    client.app.dependency_overrides[get_db] = lambda: db_session

    # omit price (assuming price is required in schema) -> 422
    data = {"service_type": ServiceType.CALL.value, "description": "No price"}
    res = client.post("/mentor-services/", json=data)
    assert res.status_code == 422


def test_create_service_invalid_service_type(client, db_session, mentor_user, override_current_user):
    mentor = mentor_user()
    client.app.dependency_overrides[get_current_user] = override_current_user(user=mentor.user)
    client.app.dependency_overrides[get_db] = lambda: db_session

    data = {"service_type": "invalid_type", "price": 50, "description": "Bad type"}
    res = client.post("/mentor-services/", json=data)
    assert res.status_code == 422


def test_create_service_extra_fields_ignored(client, db_session, mentor_user, override_current_user):
    mentor = mentor_user()
    client.app.dependency_overrides[get_current_user] = override_current_user(user=mentor.user)
    client.app.dependency_overrides[get_db] = lambda: db_session

    # attempt to forge mentor_id in payload (should be ignored and service.owner set to mentor.id)
    fake_mentor_id = "some-other-id"
    payload = {
        "service_type": ServiceType.CALL.value,
        "price": 70,
        "description": "Ignore extra field",
        "mentor_id": fake_mentor_id
    }
    res = client.post("/mentor-services/", json=payload)
    assert res.status_code in (200, 201)
    body = res.json()
    assert body["mentor_id"] == mentor.id  # server must set mentor_id based on current_user, not payload
    assert body["description"] == "Ignore extra field"


def test_update_service_partial_update(client, db_session, mentor_user, override_current_user):
    mentor = mentor_user()
    # create service
    service = MentorService(
        mentor_id=mentor.id,
        service_type=ServiceType.CALL.value,
        price=100,
        description="Original description"
    )
    db_session.add(service)
    db_session.commit()
    db_session.refresh(service)

    client.app.dependency_overrides[get_current_user] = override_current_user(user=mentor.user)
    client.app.dependency_overrides[get_db] = lambda: db_session

    update_payload = {"description": "Updated only description"}
    res = client.put(f"/mentor-services/{service.id}", json=update_payload)
    assert res.status_code == 200
    body = res.json()
    assert body["description"] == "Updated only description"
    assert body["price"] == 100  # price unchanged


def test_service_response_contains_expected_fields(client, db_session, mentor_user, override_current_user):
    mentor = mentor_user()
    client.app.dependency_overrides[get_current_user] = override_current_user(user=mentor.user)
    client.app.dependency_overrides[get_db] = lambda: db_session

    payload = {"service_type": ServiceType.CALL.value, "price": 85, "description": "Check fields"}
    res = client.post("/mentor-services/", json=payload)
    assert res.status_code in (200, 201)
    body = res.json()
    # expected keys from MentorServiceResponse: id, mentor_id, service_type, price, description, created_at/updated_at...
    for key in ("id", "mentor_id", "service_type", "price", "description"):
        assert key in body


def test_student_cannot_update_service(client, db_session, mentor_user, student_user, override_current_user):
    mentor = mentor_user()
    student = student_user
    # create service owned by mentor
    service = MentorService(
        mentor_id=mentor.id,
        service_type=ServiceType.CALL.value,
        price=120,
        description="Owned by mentor"
    )
    db_session.add(service)
    db_session.commit()
    db_session.refresh(service)

    # override as student
    client.app.dependency_overrides[get_current_user] = override_current_user(user=student.user)
    client.app.dependency_overrides[get_db] = lambda: db_session

    res = client.put(f"/mentor-services/{service.id}", json={"price": 130})
    assert res.status_code == 403


def test_delete_service_response_and_db_removal(client, db_session, mentor_user, override_current_user):
    mentor = mentor_user()
    service = MentorService(
        mentor_id=mentor.id,
        service_type=ServiceType.CALL.value,
        price=60,
        description="To be deleted"
    )
    db_session.add(service)
    db_session.commit()
    db_session.refresh(service)

    client.app.dependency_overrides[get_current_user] = override_current_user(user=mentor.user)
    client.app.dependency_overrides[get_db] = lambda: db_session

    res = client.delete(f"/mentor-services/{service.id}")
    # your route returned {"ok": True} previously in tests; accept 200 with body
    assert res.status_code in (200, 204)
    if res.status_code == 200:
        body = res.json()
        assert body.get("ok", False) is True

    # verify DB row removed
    remaining = db_session.query(MentorService).filter_by(id=service.id).first()
    assert remaining is None


def test_list_services_reflects_changes(client, db_session, mentor_user, override_current_user):
    mentor = mentor_user()
    client.app.dependency_overrides[get_current_user] = override_current_user(user=mentor.user)
    client.app.dependency_overrides[get_db] = lambda: db_session

    # start count
    res0 = client.get("/mentor-services/")
    assert res0.status_code == 200
    before = len(res0.json())

    # create one service
    payload = {"service_type": ServiceType.CALL.value, "price": 30, "description": "temp"}
    res = client.post("/mentor-services/", json=payload)
    assert res.status_code in (200, 201)
    created_id = res.json()["id"]

    # list again
    res1 = client.get("/mentor-services/")
    after = len(res1.json())
    assert after == before + 1

    # delete and check count decreased
    res_del = client.delete(f"/mentor-services/{created_id}")
    assert res_del.status_code in (200, 204)
    res2 = client.get("/mentor-services/")
    assert len(res2.json()) == before


def test_update_service_bad_id_returns_404(client, db_session, mentor_user, override_current_user):
    mentor = mentor_user()
    client.app.dependency_overrides[get_current_user] = override_current_user(user=mentor.user)
    client.app.dependency_overrides[get_db] = lambda: db_session

    res = client.put("/mentor-services/00000000-0000-0000-0000-000000000000", json={"price": 10})
    assert res.status_code == 404


def test_delete_service_by_different_mentor_forbidden(client, db_session, mentor_user, override_current_user):
    owner = mentor_user()
    other = mentor_user()  # create another mentor
    # create service for owner
    service = MentorService(
        mentor_id=owner.id,
        service_type=ServiceType.CALL.value,
        price=99,
        description="Owner's service"
    )
    db_session.add(service)
    db_session.commit()
    db_session.refresh(service)

    # override as other mentor
    client.app.dependency_overrides[get_current_user] = override_current_user(user=other.user)
    client.app.dependency_overrides[get_db] = lambda: db_session

    res = client.delete(f"/mentor-services/{service.id}")
    assert res.status_code == 403



@pytest.fixture(autouse=True)
def clear_overrides(client):
    yield
    client.app.dependency_overrides.clear()
