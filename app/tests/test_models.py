import pytest
from datetime import datetime, timedelta

from app.db.models.models import User
from app.db.models.admin_review import FellowshipReview
from app.db.models.mentor import Mentor, MentorService
from app.db.models.availability import MentorAvailability
from app.db.models.booking import Booking, BookingDocument, BookingGoal, BookingStatus
from app.db.models.fellowship import Fellowship, FellowshipApplication, FellowshipStatus
from app.db.models.review import Review
from app.db.models.student import Student


def test_mentor_availability_crud(db_session, create_test_user):
    mentor = create_test_user["mentor"]

    start = datetime.utcnow().replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    end = start + timedelta(hours=1)

    slot = MentorAvailability(mentor_id=mentor.id, start_time=start, end_time=end)
    db_session.add(slot)
    db_session.commit()

    # read
    s = db_session.query(MentorAvailability).filter_by(id=slot.id).first()
    assert s is not None
    assert s.mentor_id == mentor.id

    # update
    s.is_booked = True
    db_session.commit()
    s2 = db_session.query(MentorAvailability).filter_by(id=slot.id).first()
    assert s2.is_booked is True

    # delete
    db_session.delete(s2)
    db_session.commit()
    assert db_session.query(MentorAvailability).filter_by(id=slot.id).first() is None


def test_booking_and_goals_documents_flow(db_session, create_test_user):
    mentor = create_test_user["mentor"]
    student = create_test_user["student"]

    start = datetime.utcnow().replace(minute=0, second=0, microsecond=0) + timedelta(hours=2)
    end = start + timedelta(hours=1)

    booking = Booking(mentor_id=mentor.id, student_id=student.id, slot_start=start, slot_end=end)
    db_session.add(booking)
    db_session.commit()

    # Add a goal
    goal = BookingGoal(booking_id=booking.id, goal_text="Learn X")
    db_session.add(goal)
    db_session.commit()

    g = db_session.query(BookingGoal).filter_by(booking_id=booking.id).first()
    assert g.goal_text == "Learn X"

    # Add a document
    doc = BookingDocument(booking_id=booking.id, filename="notes.pdf", file_path="s3://bucket/key")
    db_session.add(doc)
    db_session.commit()

    d = db_session.query(BookingDocument).filter_by(booking_id=booking.id).first()
    assert d.filename == "notes.pdf"

    # Cleanup cascade
    db_session.delete(booking)
    db_session.commit()
    assert db_session.query(Booking).filter_by(id=booking.id).first() is None
    # booking_goals and booking_documents should be deleted via cascade
    assert db_session.query(BookingGoal).filter_by(booking_id=booking.id).first() is None
    assert db_session.query(BookingDocument).filter_by(booking_id=booking.id).first() is None


def test_services_and_reviews(db_session, create_test_user):
    mentor = create_test_user["mentor"]

    svc = MentorService(mentor_id=mentor.id, price=100, description="Call service")
    db_session.add(svc)
    db_session.commit()

    # review
    student = create_test_user["student"]
    rev = Review(mentor_id=mentor.id, student_id=student.id, rating=5, comment="Great")
    db_session.add(rev)
    db_session.commit()

    r = db_session.query(Review).filter_by(mentor_id=mentor.id).first()
    assert r.rating == 5


def test_fellowship_application_flow(db_session, create_test_user):
    mentor = create_test_user["mentor"]
    student = create_test_user["student"]

    fellowship = Fellowship(mentor_id=mentor.id, title="Internship", description="desc")
    db_session.add(fellowship)
    db_session.commit()

    app = FellowshipApplication(fellowship_id=fellowship.id, student_id=student.id, motivation="I want it")
    db_session.add(app)
    db_session.commit()

    a = db_session.query(FellowshipApplication).filter_by(fellowship_id=fellowship.id).first()
    assert a.motivation == "I want it"



@pytest.fixture(autouse=True)
def clear_overrides(client):
    yield
    client.app.dependency_overrides.clear()