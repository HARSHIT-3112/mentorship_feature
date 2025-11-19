import pytest
from types import SimpleNamespace
from datetime import datetime, timedelta

import app.dependencies as deps
from app.db.models.mentor import Mentor, MentorService, ServiceType, Specialization
from app.db.models.review import Review
from app.db.models.models import User
from app.db.models.student import Student
from app.db.models.booking import Booking, BookingStatus
from unittest.mock import patch
from app.dependencies import get_current_user, get_db

# ---------------------------------------------------------------------
# Helpers (single consistent override functions)
# ---------------------------------------------------------------------
def override_current_user(user: User | None = None, user_id: str | None = None,
                          role: str | None = None,
                          is_verified: bool = True,
                          is_profile_complete: bool = True,
                          is_admin: bool = False):
    """
    Return a dependency override lambda that provides a SimpleNamespace
    matching what get_current_user should return in tests.
    Accepts either a SQLAlchemy User instance (preferred in fixtures)
    or a plain user_id string. Always returns primitive attributes only.
    """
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


def override_db(db_session):
    """Return a fake dependency override for get_db that yields the test session."""
    return lambda: db_session


# ---------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------

def test_get_mentor_profile_and_services(client, db_session, create_test_user):
    mentor = create_test_user["mentor"]

    services = [
        MentorService(
            mentor_id=mentor.id,
            service_type=ServiceType.CALL.name,
            price=100,
            description="Test call service",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        ),
        MentorService(
            mentor_id=mentor.id,
            service_type=ServiceType.SHORT_TERM.name,
            price=200,
            description="Short-term service",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        ),
    ]

    db_session.add_all(services)
    db_session.commit()

    client.app.dependency_overrides[get_current_user] = override_current_user(user=mentor.user)
    client.app.dependency_overrides[get_db] = override_db(db_session)

    # No auth needed to GET a public mentor profile in your routes
    res = client.get(f"/mentors/{mentor.id}")
    assert res.status_code == 200
    body = res.json()
    assert body.get("id") == mentor.id

    # Get services via mentor-specific route
    res2 = client.get(f"/mentors/{mentor.id}/services")
    assert res2.status_code == 200
    svcs = res2.json()
    assert any(s.get("mentor_id") == mentor.id for s in svcs)


def test_reviews_pagination_and_creation(client, db_session, create_test_user):
    mentor = create_test_user["mentor"]
    user = create_test_user["user"]

    # Ensure a Student exists for current_user
    student = db_session.query(Student).filter(Student.user_id == user.id).first()
    if not student:
        student = Student(user_id=user.id)
        db_session.add(student)
        db_session.commit()
        db_session.refresh(student)

    # Create initial review in DB
    rev = Review(
        mentor_id=mentor.id,
        student_id=student.id,
        rating=4,
        comment="Good"
    )
    db_session.add(rev)
    db_session.commit()

    # GET reviews (listing)
    res = client.get(f"/mentors/{mentor.id}/reviews?limit=10&offset=0")
    assert res.status_code == 200
    arr = res.json()
    assert isinstance(arr, list)

    # Create a CONFIRMED booking that qualifies as completed
    booking = Booking(
        mentor_id=str(mentor.id),
        student_id=student.id,
        slot_start=datetime.utcnow() - timedelta(days=2),
        slot_end=datetime.utcnow() - timedelta(days=2) + timedelta(hours=1),
        status=BookingStatus.CONFIRMED
    )
    db_session.add(booking)
    db_session.commit()
    db_session.refresh(booking)

    # Now post a review as this user (override deps consistently)
    client.app.dependency_overrides[deps.get_current_user] = override_current_user(user=user, role=getattr(user, "role", None))
    client.app.dependency_overrides[deps.get_db] = override_db(db_session)

    try:
        res2 = client.post(
            f"/mentors/{mentor.id}/reviews",
            json={
                "mentor_id": mentor.id,
                "student_id": student.id,
                "rating": 5,
                "comment": "Excellent"
            }
        )

        assert res2.status_code == 201
        data = res2.json()
        assert data["rating"] == 5
        assert data["comment"] == "Excellent"
        assert data["mentor_id"] == mentor.id
        assert data["student_id"] == student.id
        assert "studentSummary" in data
        assert data["studentSummary"]["id"] == student.id
    finally:
        # clear overrides to avoid side effects
        client.app.dependency_overrides.clear()


# ------------------------ NEW TESTS ------------------------

def test_create_and_list_mentors(client, db_session, create_test_user):
    user = create_test_user["user"]

    # Create a specialization for testing
    spec = Specialization(name="Web Development")
    db_session.add(spec)
    db_session.commit()

    # Set overrides using the single helper
    client.app.dependency_overrides[deps.get_current_user] = override_current_user(user=user, role="mentor")
    client.app.dependency_overrides[deps.get_db] = override_db(db_session)

    payload = {
        "bio": "Corporate and international contracts lawyer with 12 years of experience mentoring junior lawyers.",
        "skills": ["contract_drafting", "negotiation", "commercial_litigation"],
        "experience_years": 12,
        "portfolio_urls": ["https://aylindemirlegal.com", "https://linkedin.com/in/aylin-demir"],
        "location": "Ankara, Turkey",
        "education": [
            { "institution": "Istanbul University Faculty of Law", "degree": "LL.B.", "year": 2011 },
            { "institution": "University of Chicago", "degree": "Certificate in Arbitration", "year": 2018 }
        ],
        "contributions": [
            { "project": "Mentorship Program for Junior Lawyers", "description": "Ran a 6-month program.", "link": "https://aylindemirlegal.com/mentorship" },
            { "project": "Article: International Contract Disputes", "description": "Published in Law Journal", "link": "https://lawjournal.org/international-contracts" }
        ],
        "specialization_ids": [spec.id]
    }

    # make sure test user has no mentor to avoid unique constraint collision
    db_session.query(Mentor).filter(Mentor.user_id == user.id).delete()
    db_session.commit()

    res = client.post("/mentors/", json=payload)
    assert res.status_code in (200, 201)
    data = res.json()
    assert data["user"]["id"] == user.id
    assert "contract_drafting" in data["skills"]

    # Now list all mentors
    res2 = client.get("/mentors/")
    assert res2.status_code == 200
    mentors = res2.json()
    assert isinstance(mentors, list)
    assert any(m.get("user", {}).get("id") == user.id for m in mentors)


# ---------------------------------------------------------------------
# TEST: Get Mentor Profile (not found)
# ---------------------------------------------------------------------
def test_get_mentor_profile_not_found(client):
    # provide a primitive fake user so the route's auth dependency doesn't return 401
    client.app.dependency_overrides[deps.get_current_user] = override_current_user(
        user_id="test-user-id", role="student"
    )

    res = client.get("/mentors/nonexistent-id")
    assert res.status_code == 404


# ---------------------------------------------------------------------
# TEST: Mentor Update (Forbidden for non-owner)
# ---------------------------------------------------------------------
def test_update_mentor_not_owner_forbidden(client, db_session, create_test_user):
    mentor = create_test_user["mentor"]

    # create another user and override as that user (not the mentor)
    other = User(email="newuser@example.com", username="newuser")
    db_session.add(other)
    db_session.commit()

    client.app.dependency_overrides[deps.get_current_user] = override_current_user(
        user_id=other.id, role="student"
    )
    client.app.dependency_overrides[deps.get_db] = override_db(db_session)

    res = client.patch(f"/mentors/{mentor.id}", json={"bio": "Hack attempt"})
    assert res.status_code == 403


# ---------------------------------------------------------------------
# TEST: Mentor Deletion
# ---------------------------------------------------------------------
def test_delete_mentor_success(client, db_session, create_test_user):
    mentor = create_test_user["mentor"]
    user = create_test_user["user"]

    # ensure there are no bookings
    db_session.query(Booking).filter(Booking.mentor_id == mentor.id).delete()
    db_session.commit()

    client.app.dependency_overrides[deps.get_current_user] = override_current_user(
        user=user, role="mentor"
    )
    client.app.dependency_overrides[deps.get_db] = override_db(db_session)

    res = client.delete(f"/mentors/{mentor.id}")
    assert res.status_code == 204


def test_delete_mentor_with_active_booking(client, db_session, create_test_user):
    mentor = create_test_user["mentor"]
    user = create_test_user["user"]

    # ensure student exists
    student = db_session.query(Student).filter_by(user_id=user.id).first()
    if not student:
        student = Student(user_id=user.id)
        db_session.add(student)
        db_session.commit()
        db_session.refresh(student)

    # create active booking (not completed)
    booking = Booking(
        mentor_id=mentor.id,
        student_id=student.id,
        slot_start=datetime.utcnow(),
        slot_end=datetime.utcnow() + timedelta(hours=1),
        status=BookingStatus.PENDING,
    )
    db_session.add(booking)
    db_session.commit()

    client.app.dependency_overrides[deps.get_current_user] = override_current_user(
        user=user, role="mentor"
    )
    client.app.dependency_overrides[deps.get_db] = override_db(db_session)

    res = client.delete(f"/mentors/{mentor.id}")
    assert res.status_code == 409


# ---------------------------------------------------------------------
# TEST: Reviews & Ratings
# ---------------------------------------------------------------------
def test_get_mentor_reviews_empty(client, db_session, create_test_user):
    mentor = create_test_user["mentor"]
    db_session.query(Review).filter(Review.mentor_id == mentor.id).delete()
    db_session.commit()

    res = client.get(f"/mentors/{mentor.id}/reviews")
    assert res.status_code == 200
    assert isinstance(res.json(), list)


def test_create_review_unauthorized(client, db_session, create_test_user):
    mentor = create_test_user["mentor"]
    res = client.post(f"/mentors/{mentor.id}/reviews", json={"rating": 5, "comment": "Great"})
    assert res.status_code in (401, 403)


def test_create_review_without_completed_booking_forbidden(client, db_session, create_test_user):
    mentor = create_test_user["mentor"]
    user = create_test_user["user"]

    student = db_session.query(Student).filter_by(user_id=user.id).first()
    if not student:
        student = Student(user_id=user.id)
        db_session.add(student)
        db_session.commit()
        db_session.refresh(student)

    # remove confirmed bookings (none completed)
    db_session.query(Booking).filter(
        Booking.mentor_id == mentor.id,
        Booking.student_id == student.id,
        Booking.status == BookingStatus.CONFIRMED,
    ).delete()
    db_session.commit()

    client.app.dependency_overrides[deps.get_current_user] = override_current_user(
        user=user, role="student"
    )
    client.app.dependency_overrides[deps.get_db] = override_db(db_session)

    res = client.post(
        f"/mentors/{mentor.id}/reviews",
        json={
            "mentor_id": mentor.id,
            "student_id": student.id,
            "rating": 5,
            "comment": "Still good",
        },
    )
    assert res.status_code == 403


def test_ratings_summary(client, db_session, create_test_user):
    mentor = create_test_user["mentor"]
    user = create_test_user["user"]

    student = db_session.query(Student).filter(Student.user_id == user.id).first()
    if not student:
        student = Student(user_id=user.id)
        db_session.add(student)
        db_session.commit()
        db_session.refresh(student)

    # clear existing reviews
    db_session.query(Review).filter(Review.mentor_id == mentor.id).delete()
    db_session.commit()

    reviews = [
        Review(mentor_id=mentor.id, student_id=student.id, rating=5, comment="Excellent"),
        Review(mentor_id=mentor.id, student_id=student.id, rating=4, comment="Good"),
        Review(mentor_id=mentor.id, student_id=student.id, rating=3, comment="Ok"),
    ]
    db_session.add_all(reviews)
    db_session.commit()

    res = client.get(f"/mentors/{mentor.id}/ratings-summary")
    assert res.status_code == 200
    data = res.json()
    assert "average" in data
    assert "count" in data
    assert isinstance(data["breakdown"], dict)


# ---------------------------------------------------------------------
# TEST: File Upload Endpoints
# ---------------------------------------------------------------------
@patch("app.services.media_service.s3_client.put_object")
@patch("app.services.media_service.s3_client.generate_presigned_url")
def test_upload_profile_picture(mock_presign, mock_put, client):
    # Mock the S3 upload
    mock_put.return_value = {"ResponseMetadata": {"HTTPStatusCode": 200}}

    # Mock the presigned URL generation
    mock_presign.return_value = "https://fake-s3-url.com/profile.png"

    file_content = b"fake image data"
    files = {"file": ("profile.png", file_content, "image/png")}
    res = client.post("/mentors/upload-profile-picture", files=files)

    assert res.status_code == 200
    assert "url" in res.json()
    assert res.json()["url"] == "https://fake-s3-url.com/profile.png"


@patch("app.services.media_service.s3_client.put_object")
@patch("app.services.media_service.s3_client.generate_presigned_url")
def test_upload_portfolio(mock_presign, mock_put, client):
    # Mock the S3 upload
    mock_put.return_value = {"ResponseMetadata": {"HTTPStatusCode": 200}}

    # Mock the presigned URL generation
    mock_presign.return_value = "https://fake-s3-url.com/portfolio.pdf"

    file_content = b"fake pdf data"
    files = {"file": ("portfolio.pdf", file_content, "application/pdf")}
    res = client.post("/mentors/upload-portfolio", files=files)

    assert res.status_code == 200
    assert "url" in res.json()
    assert res.json()["url"] == "https://fake-s3-url.com/portfolio.pdf"

# ---------------------------------------------------------------------
# CLEANUP: clear dependency overrides after each test
# ---------------------------------------------------------------------
@pytest.fixture(autouse=True)
def clear_overrides(client):
    yield
    client.app.dependency_overrides.clear()