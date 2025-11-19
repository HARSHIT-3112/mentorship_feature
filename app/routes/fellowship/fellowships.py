from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional

from app.db.database import get_db
from app.db.models.fellowship import Fellowship, FellowshipApplication, ApplicationStatus
from app.db.models.student import Student
from app.db.models.models import Mentor
from app.schemas.fellowship import (
    FellowshipCreate, FellowshipResponse,
    FellowshipApplicationCreate, FellowshipApplicationResponse, ApplicationStatus
)
from app.dependencies import get_current_user  # your auth dependency
from app.tasks.fellowship_tasks import send_fellowship_application_notification


router = APIRouter(prefix="/fellowships", tags=["fellowships"])


# ---------- FELLOWSHIPS ----------
@router.post("/", response_model=FellowshipResponse,
             status_code=status.HTTP_201_CREATED)
def create_fellowship(
    data: FellowshipCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    """An endpoint to create a fellowship by a mentor."""
    mentor = db.query(Mentor).filter_by(id=data.mentor_id).first()
    if not mentor:
        raise HTTPException(status_code=404, detail="Mentor not found")

    fellowship = Fellowship(
        mentor_id=data.mentor_id,
        title=data.title,
        description=data.description
    )
    db.add(fellowship)
    db.commit()
    db.refresh(fellowship)
    return fellowship


@router.get("/", response_model=List[FellowshipResponse])
def list_fellowships(
    status_filter: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Fellowship)
    if status_filter:
        query = query.filter(Fellowship.status == status_filter)
    return query.order_by(Fellowship.created_at.desc()).all()


# ---------- APPLICATIONS ----------
@router.post("/applications", response_model=FellowshipApplicationResponse, status_code=status.HTTP_201_CREATED)
def apply_to_fellowship_application(
    data: FellowshipApplicationCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    # 1️⃣ Check if student profile exists
    student = db.query(Student).filter_by(user_id=current_user.id).first()

    # 2️⃣ Auto-create one if it doesn’t
    if not student:
        student = Student(user_id=current_user.id)
        db.add(student)
        db.commit()
        db.refresh(student)

    # 3️⃣ Prevent duplicate applications
    active_app = (
        db.query(FellowshipApplication)
        .filter(
            FellowshipApplication.fellowship_id == data.fellowship_id,
            FellowshipApplication.student_id == student.id,
            FellowshipApplication.status.in_(["pending", "under_review", "approved"]),
        )
        .first()
    )

    if active_app:
        raise HTTPException(
            status_code=400,
            detail="You already have an active or pending application for this fellowship."
        )

    # 4️⃣ Check fellowship existence
    fellowship = db.query(Fellowship).filter_by(id=data.fellowship_id).first()
    if not fellowship:
        raise HTTPException(status_code=404, detail="Fellowship not found.")

    # 5️⃣ Create application
    application = FellowshipApplication(
        fellowship_id=data.fellowship_id,
        student_id=student.id,
        motivation=data.motivation,
        cv_url=str(data.cv_url) if data.cv_url else None,
        status=ApplicationStatus.PENDING  # default state
    )

    db.add(application)
    db.commit()
    db.refresh(application)

    # 6️⃣ Optional async notification
    # send_fellowship_application_notification.delay(application.id, "new_application")

    return application


@router.get("/applications", response_model=List[FellowshipApplicationResponse])
def list_my_applications(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    """Get all the applications which a student have."""
    student = db.query(Student).filter_by(user_id=current_user.id).first()
    print(f"the user is {student}")
    if not student:
        raise HTTPException(status_code=400,
                            detail="Only students can view their applications.")
    return db.query(FellowshipApplication).filter_by(student_id=student.id).all()



@router.get("/applications/{application_id}", response_model=FellowshipApplicationResponse)
def get_application(
    application_id: str,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    app = db.query(FellowshipApplication).filter_by(id=application_id).first()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    # Students can only see their own applications
    student = db.query(Student).filter_by(user_id=current_user.id).first()
    if student and app.student_id != student.id and not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Not authorized")

    return app


@router.get("/{fellowship_id}", response_model=FellowshipResponse)
def get_fellowship(fellowship_id: str, db: Session = Depends(get_db)):
    fellowship = db.query(Fellowship).filter_by(id=fellowship_id).first()
    if not fellowship:
        raise HTTPException(status_code=404, detail="Fellowship not found")
    return fellowship
