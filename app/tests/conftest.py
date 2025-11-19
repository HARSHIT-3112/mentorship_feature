import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import asyncio

# Imports from your project (adjust if module path different)
from app.main import app
from app.db.database import Base, get_db
from app.db.models.models import User
from app.db.models.mentor import Mentor
from app.db.models.student import Student


# Override Redis lock functions later via monkeypatch in tests

SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="session")
def prepare_database():
    # create all tables
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def db_session(prepare_database):
    """Yields a SQLAlchemy session and rolls back transactions after each test."""
    connection = engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)

    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


# override get_db dependency to use testing session
def _get_test_db(session):
    try:
        yield session
    finally:
        pass


@pytest.fixture()
def client(db_session, monkeypatch):
    """TestClient with dependency override for DB and a fake current user.

    The tests below monkeypatch `app.dependencies.get_current_user` explicitly where needed
    to simulate authenticated requests for different roles.
    """

    # override get_db
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db

    # Default no-auth current_user (used only if endpoint requires auth and test doesn't patch it)
    # Tests will patch get_current_user explicitly when they need auth.

    with TestClient(app) as c:
        yield c


@pytest.fixture()
def create_test_user(db_session):
    """Create and return a simple user and student/mentor linked objects for tests."""
    # lightweight user creation
    user = User(id="user-test-1", email="test@example.com", username="tester", name="Tester")
    db_session.add(user)
    db_session.commit()
    # create student & mentor records as helpers
    student = Student(id="student-test-1", user_id=user.id)
    db_session.add(student)
    db_session.commit()
    mentor = Mentor(id="mentor-test-1", user_id=user.id, bio="bio", experience_years=3)
    db_session.add(mentor)
    db_session.commit()
    return {"user": user, "student": student, "mentor": mentor}


@pytest.fixture(autouse=True)
def disable_celery_tasks(monkeypatch):
    """Prevent Celery tasks from connecting to Redis during tests."""
    def fake_delay(*args, **kwargs):
        return None

    # replace your real Celery tasks here
    monkeypatch.setattr("app.tasks.fellowship_tasks.send_fellowship_application_notification.delay", fake_delay)
    monkeypatch.setattr("app.tasks.fellowship_tasks.send_fellowship_application_notification.apply_async", fake_delay)