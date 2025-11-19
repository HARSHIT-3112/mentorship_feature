import pytest
from types import SimpleNamespace
from app.db.models.fellowship import Fellowship, FellowshipApplication, ApplicationStatus
from app.db.models.mentor import Mentor
from app.db.models.student import Student
from app.dependencies import get_current_user, get_db



# ------------------- Fixtures -------------------
@pytest.fixture
def mentor_user(create_test_user):
    return create_test_user["mentor"], create_test_user["user"]


@pytest.fixture
def student_user(create_test_user):
    return create_test_user["student"], create_test_user["user"]


@pytest.fixture(autouse=True)
def clear_overrides(client):
    yield
    client.app.dependency_overrides.clear()


# ------------------- Fellowship Tests -------------------
def test_create_fellowship_success(client, db_session, mentor_user):
    mentor, user = mentor_user
    client.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=user.id, role="mentor", is_verified=True, is_profile_complete=True
    )
    client.app.dependency_overrides[get_db] = lambda: db_session

    payload = {"mentor_id": mentor.id, "title": "AI Fellowship", "description": "Learn AI"}
    res = client.post("/fellowships/", json=payload)
    assert res.status_code == 201
    data = res.json()
    assert data["title"] == "AI Fellowship"
    assert data["mentor_id"] == mentor.id
    assert data["status"] == "open"


def test_create_fellowship_mentor_not_found(client, db_session, student_user):
    _, user = student_user
    client.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=user.id)
    client.app.dependency_overrides[get_db] = lambda: db_session

    payload = {"mentor_id": "nonexistent", "title": "Test", "description": "Desc"}
    res = client.post("/fellowships/", json=payload)
    assert res.status_code == 404
    assert res.json()["detail"] == "Mentor not found"


def test_list_fellowships(client, db_session, mentor_user):
    mentor, user = mentor_user
    f1 = Fellowship(mentor_id=mentor.id, title="F1", description="D1")
    f2 = Fellowship(mentor_id=mentor.id, title="F2", description="D2", status="closed")
    db_session.add_all([f1, f2])
    db_session.commit()

    client.app.dependency_overrides[get_db] = lambda: db_session
    res = client.get("/fellowships/")
    assert res.status_code == 200
    data = res.json()
    assert len(data) >= 2

    res_filtered = client.get("/fellowships/?status_filter=closed")
    filtered = res_filtered.json()
    assert all(f["status"] == "closed" for f in filtered)


def test_get_fellowship_success_and_not_found(client, db_session, mentor_user):
    mentor, _ = mentor_user
    fellowship = Fellowship(mentor_id=mentor.id, title="Single", description="Desc")
    db_session.add(fellowship)
    db_session.commit()

    client.app.dependency_overrides[get_db] = lambda: db_session
    # exists
    res = client.get(f"/fellowships/{fellowship.id}")
    assert res.status_code == 200
    assert res.json()["id"] == fellowship.id
    # not exists
    res2 = client.get("/fellowships/nonexistent")
    assert res2.status_code == 404
    assert res2.json()["detail"] == "Fellowship not found"


# ------------------- Application Tests -------------------
def test_apply_to_fellowship_success(client, db_session, student_user, mentor_user):
    student, user = student_user
    mentor, _ = mentor_user
    fellowship = Fellowship(mentor_id=mentor.id, title="Apply Test", description="Desc")
    db_session.add(fellowship)
    db_session.commit()

    client.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=user.id, role="student"
    )
    client.app.dependency_overrides[get_db] = lambda: db_session

    payload = {"fellowship_id": fellowship.id, "motivation": "I want it"}
    res = client.post("/fellowships/applications", json=payload)
    assert res.status_code == 201
    app_data = res.json()
    assert app_data["motivation"] == "I want it"
    assert app_data["status"] == "pending"


def test_apply_to_fellowship_auto_create_student(client, db_session, student_user, mentor_user):
    student, user = student_user
    mentor, _ = mentor_user
    # delete student profile to test auto-create
    db_session.query(Student).filter_by(id=student.id).delete()
    db_session.commit()
    fellowship = Fellowship(mentor_id=mentor.id, title="AutoStudent", description="Desc")
    db_session.add(fellowship)
    db_session.commit()

    client.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=user.id)
    client.app.dependency_overrides[get_db] = lambda: db_session

    payload = {"fellowship_id": fellowship.id, "motivation": "Auto-create"}
    res = client.post("/fellowships/applications", json=payload)
    assert res.status_code == 201
    student_obj = db_session.query(Student).filter_by(user_id=user.id).first()
    assert student_obj is not None


def test_apply_duplicate_prevention(client, db_session, student_user, mentor_user):
    student, user = student_user
    mentor, _ = mentor_user
    fellowship = Fellowship(mentor_id=mentor.id, title="Dup Test", description="Desc")
    db_session.add(fellowship)
    db_session.commit()

    existing_app = FellowshipApplication(
        fellowship_id=fellowship.id, student_id=student.id, status="pending"
    )
    db_session.add(existing_app)
    db_session.commit()

    client.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=user.id)
    client.app.dependency_overrides[get_db] = lambda: db_session

    payload = {"fellowship_id": fellowship.id, "motivation": "Try again"}
    res = client.post("/fellowships/applications", json=payload)
    assert res.status_code == 400
    assert "active or pending application" in res.json()["detail"]


def test_list_my_applications_success_and_no_student(client, db_session, student_user, mentor_user):
    student, user = student_user
    mentor, _ = mentor_user
    fellowship = Fellowship(mentor_id=mentor.id, title="App List", description="Desc")
    db_session.add(fellowship)
    db_session.commit()

    app = FellowshipApplication(fellowship_id=fellowship.id, student_id=student.id)
    db_session.add(app)
    db_session.commit()

    # normal student
    client.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=user.id)
    client.app.dependency_overrides[get_db] = lambda: db_session
    res = client.get("/fellowships/applications")
    assert res.status_code == 200
    assert any(a["id"] == app.id for a in res.json())

    # remove student profile to test error
    db_session.query(Student).filter_by(id=student.id).delete()
    db_session.commit()
    res2 = client.get("/fellowships/applications")
    assert res2.status_code == 400
    assert "Only students" in res2.json()["detail"]


def test_get_application_success_unauthorized_not_found(client, db_session, student_user, mentor_user):
    student, user = student_user
    mentor, _ = mentor_user

    # create application for another student
    other_student = Student(user_id="other")
    db_session.add(other_student)
    db_session.commit()
    fellowship = Fellowship(mentor_id=mentor.id, title="App Auth", description="Desc")
    db_session.add(fellowship)
    db_session.commit()
    app = FellowshipApplication(fellowship_id=fellowship.id, student_id=other_student.id)
    db_session.add(app)
    db_session.commit()

    client.app.dependency_overrides[get_db] = lambda: db_session

    # unauthorized access
    client.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=user.id,
        role="student",
        is_verified=True,
        is_profile_complete=True,
        is_admin=False
    )
    res = client.get(f"/fellowships/applications/{app.id}")
    assert res.status_code == 403

    # admin access
    client.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=user.id,
        role="student",
        is_verified=True,
        is_profile_complete=True,
        is_admin=True
    )
    res_admin = client.get(f"/fellowships/applications/{app.id}")
    assert res_admin.status_code == 200

    # not found
    res_nf = client.get("/fellowships/applications/nonexistent")
    assert res_nf.status_code == 404


# ------------------- New Fellowship & Application Tests -------------------

def test_list_my_applications_empty(client, db_session, student_user):
    """Test a student with no applications."""
    student, user = student_user

    client.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=user.id)
    client.app.dependency_overrides[get_db] = lambda: db_session

    res = client.get("/fellowships/applications")
    assert res.status_code == 200
    assert res.json() == []  # should return empty list


def test_get_application_student_can_see_own(client, db_session, student_user, mentor_user):
    """Student can access their own application."""
    student, user = student_user
    mentor, _ = mentor_user

    fellowship = Fellowship(mentor_id=mentor.id, title="Own App Test", description="Desc")
    db_session.add(fellowship)
    db_session.commit()
    app = FellowshipApplication(fellowship_id=fellowship.id, student_id=student.id)
    db_session.add(app)
    db_session.commit()

    client.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=user.id, role="student", is_verified=True, is_profile_complete=True, is_admin=False
    )
    client.app.dependency_overrides[get_db] = lambda: db_session

    res = client.get(f"/fellowships/applications/{app.id}")
    assert res.status_code == 200
    assert res.json()["id"] == app.id


def test_get_application_forbidden_for_other_student(client, db_session, student_user, mentor_user):
    """Student cannot see another student's application."""
    student, user = student_user
    mentor, _ = mentor_user

    other_student = Student(user_id="other-student")
    db_session.add(other_student)
    db_session.commit()

    fellowship = Fellowship(mentor_id=mentor.id, title="Forbidden Test", description="Desc")
    db_session.add(fellowship)
    db_session.commit()

    app = FellowshipApplication(fellowship_id=fellowship.id, student_id=other_student.id)
    db_session.add(app)
    db_session.commit()

    client.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=user.id, role="student", is_verified=True, is_profile_complete=True, is_admin=False
    )
    client.app.dependency_overrides[get_db] = lambda: db_session

    res = client.get(f"/fellowships/applications/{app.id}")
    assert res.status_code == 403
    assert res.json()["detail"] == "Not authorized"


def test_apply_to_nonexistent_fellowship(client, db_session, student_user):
    """Trying to apply to a fellowship that does not exist."""
    student, user = student_user

    client.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=user.id)
    client.app.dependency_overrides[get_db] = lambda: db_session

    payload = {"fellowship_id": "nonexistent", "motivation": "Test"}
    res = client.post("/fellowships/applications", json=payload)
    assert res.status_code == 404
    assert res.json()["detail"] == "Fellowship not found."


def test_list_fellowships_with_no_data(client, db_session):
    """Listing fellowships when DB has none."""
    client.app.dependency_overrides[get_db] = lambda: db_session

    res = client.get("/fellowships/")
    assert res.status_code == 200
    assert res.json() == []


def test_create_fellowship_invalid_payload(client, db_session, mentor_user):
    """Creating a fellowship with missing fields."""
    mentor, user = mentor_user
    client.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=user.id, role="mentor", is_verified=True, is_profile_complete=True
    )
    client.app.dependency_overrides[get_db] = lambda: db_session

    payload = {"mentor_id": mentor.id, "title": ""}  # missing description
    res = client.post("/fellowships/", json=payload)
    assert res.status_code == 422  # Unprocessable Entity due to validation error


def test_apply_multiple_applications(client, db_session, student_user, mentor_user):
    """Student can apply to different fellowships, but not duplicate for same fellowship."""
    student, user = student_user
    mentor, _ = mentor_user

    f1 = Fellowship(mentor_id=mentor.id, title="F1", description="D1")
    f2 = Fellowship(mentor_id=mentor.id, title="F2", description="D2")
    db_session.add_all([f1, f2])
    db_session.commit()

    client.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=user.id)
    client.app.dependency_overrides[get_db] = lambda: db_session

    # apply to first fellowship
    res1 = client.post("/fellowships/applications", json={
        "fellowship_id": f1.id,
        "motivation": "I want this fellowship"
    })
    assert res1.status_code == 201

    # apply to second fellowship
    res2 = client.post("/fellowships/applications", json={
        "fellowship_id": f2.id,
        "motivation": "I want this one too"
    })
    assert res2.status_code == 201

    # duplicate for first fellowship
    res_dup = client.post("/fellowships/applications", json={
        "fellowship_id": f1.id,
        "motivation": "Trying again"
    })
    assert res_dup.status_code == 400
    assert "active or pending application" in res_dup.json()["detail"]



@pytest.fixture(autouse=True)
def clear_overrides(client):
    yield
    client.app.dependency_overrides.clear()



