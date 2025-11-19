import json
from datetime import datetime
from app.db.database import SessionLocal
from app.db.models.models import User
from app.db.models.student import Student
from app.db.models.mentor import Mentor, MentorService
from app.db.models.booking import Booking
from app.db.models.models_realtime import Notification
from app.db.models.review import Review
from app.db.models.fellowship import Fellowship, FellowshipApplication, FellowshipStatus
from app.db.models.availability import MentorAvailability
from app.db.models.admin_review import FellowshipReview
from sqlalchemy.orm import Session
from pathlib import Path  # ← add this import
from app.db.database import Base
from app.db.database import engine
from datetime import datetime
from uuid import uuid4


Base.metadata.create_all(bind=engine)


def load_data(file_path: str):
    db: Session = SessionLocal()

    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # --- STEP 1: Load Users ---
    for entry in data:
        if entry["model"] == "User":
            fields = entry["fields"]
            user = User(**fields)
            db.add(user)
            print(f"✅ Added user: {fields['email']}")

    # Commit users before adding related models
    db.commit()
    print("\n💾 Users committed to the database.\n")

    # --- STEP 2: Load Mentors ---
    for entry in data:
        if entry["model"] == "Mentor":
            fields = entry["fields"]
            user = db.query(User).filter_by(email=fields["user_email"]).first()

            if not user:
                print(f"⚠️ Skipping Mentor — user '{fields['user_email']}' not found.")
                continue

            mentor = Mentor(
                user_id=user.id,
                bio=fields.get("bio"),
                skills=fields.get("skills"),
                experience_years=fields.get("experience_years"),
                portfolio_urls=fields.get("portfolio_urls"),
                location=fields.get("location"),
            )
            db.add(mentor)
            print(f"✅ Added mentor for user: {user.email}")

    db.commit()
    print("\n💾 Mentors committed.\n")

    # --- STEP 3: Load Students ---
    for entry in data:
        if entry["model"] == "Student":
            fields = entry["fields"]
            user = db.query(User).filter_by(email=fields["user_email"]).first()

            if not user:
                print(f"⚠️ Skipping Student — user '{fields['user_email']}' not found.")
                continue

            student = Student(user_id=user.id)
            db.add(student)
            print(f"✅ Added student for user: {user.email}")

    db.commit()
    print("\n💾 Students committed.\n")

    # --- STEP 4: Load Mentor Services ---
    for entry in data:
        if entry["model"] == "MentorService":
            fields = entry["fields"]
            mentor_user = db.query(User).filter_by(email=fields["mentor_email"]).first()

            if not mentor_user:
                print(f"⚠️ Skipping MentorService — mentor '{fields['mentor_email']}' not found.")
                continue

            mentor = db.query(Mentor).filter_by(user_id=mentor_user.id).first()
            if not mentor:
                print(f"⚠️ Skipping MentorService — no mentor record for '{fields['mentor_email']}'.")
                continue

            service = MentorService(
                mentor_id=mentor.id,
                service_type=fields.get("service_type"),
                price=fields.get("price"),
                description=fields.get("description"),
            )
            db.add(service)
            print(f"✅ Added service for mentor: {mentor_user.email}")

    db.commit()
    print("\n💾 Mentor Services committed.\n")

    # --- STEP 5: Load Bookings ---
    for entry in data:
        if entry["model"] == "Booking":
            fields = entry["fields"]
            mentor_user = db.query(User).filter_by(email=fields["mentor_email"]).first()
            student_user = db.query(User).filter_by(email=fields["student_email"]).first()

            if not mentor_user or not student_user:
                print(f"⚠️ Skipping Booking — mentor or student not found.")
                continue

            mentor = db.query(Mentor).filter_by(user_id=mentor_user.id).first()
            student = db.query(Student).filter_by(user_id=student_user.id).first()

            if not mentor or not student:
                print(f"⚠️ Skipping Booking — missing mentor or student record.")
                continue
            slot_start_str = "2025-10-20T10:00:00Z"
            slot_end_str = "2025-10-20T11:00:00Z"

            slot_start = datetime.fromisoformat(slot_start_str.replace("Z", "+00:00"))
            slot_end = datetime.fromisoformat(slot_end_str.replace("Z", "+00:00"))

            booking = Booking(
                id=str(uuid4()),
                mentor_id=mentor.id,
                student_id=student.id,
                slot_start=slot_start,
                slot_end=slot_end,
                duration_minutes=60,
                status="CONFIRMED",
                notes="Discuss career advice and coding portfolio.",
                goals_text="Improve coding interview skills."
            )
            db.add(booking)
            print(f"✅ Added booking between {mentor_user.email} and {student_user.email}")

    db.commit()
    print("\n🎉 All data loaded successfully!\n")
    db.close()


if __name__ == "__main__":
    data_file = Path(__file__).parent / "data.json"
    load_data(str(data_file))
