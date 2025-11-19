from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from app.db.database import get_db
from app.db.models.fellowship import FellowshipApplication
from app.schemas.fellowship import (
    FellowshipApplicationDetail, ApplicationStatusUpdate
)
from app.db.models.admin_review import FellowshipReview

from app.dependencies import get_current_admin  # dependency to verify admin role
from app.tasks.fellowship_tasks import send_fellowship_application_notification


router = APIRouter(prefix="/admin/fellowships", tags=["Admin - Fellowships"])


# --- List all fellowship applications ---
@router.get("/applications", response_model=List[FellowshipApplicationDetail])
def list_fellowship_applications(
    db: Session = Depends(get_db),
    current_admin: dict = Depends(get_current_admin),
    status_filter: Optional[str] = Query(None,
                                         description="Filter by status"),
    fellowship_id: Optional[str] = Query(None,
                                         description="Filter by fellowship"),
):
    query = db.query(FellowshipApplication)

    if status_filter:
        query = query.filter(
            FellowshipApplication.status == status_filter)
    if fellowship_id:
        query = query.filter(
            FellowshipApplication.fellowship_id == fellowship_id)

    applications = query.order_by(
        FellowshipApplication.created_at.desc()).all()

    response = []
    for app in applications:
        response.append(
            FellowshipApplicationDetail(
                id=app.id,
                fellowship_id=app.fellowship_id,
                student_id=app.student_id,
                motivation=app.motivation,
                cv_url=app.cv_url,
                status=app.status,
                created_at=app.created_at,
                student_name=app.student.user.name,
                fellowship_title=app.fellowship.title,
            )
        )
    return response


# --- Get single fellowship application detail ---
@router.get("/applications/{application_id}",
            response_model=FellowshipApplicationDetail)
def get_application_detail(
    application_id: str,
    db: Session = Depends(get_db),
    current_admin: dict = Depends(get_current_admin),
):
    app = db.query(FellowshipApplication).filter(
        FellowshipApplication.id == application_id).first()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    review = db.query(FellowshipReview).filter(
        FellowshipReview.application_id == app.id).first()

    return FellowshipApplicationDetail(
        id=app.id,
        fellowship_id=app.fellowship_id,
        student_id=app.student_id,
        motivation=app.motivation,
        cv_url=app.cv_url,
        status=app.status,
        created_at=app.created_at,
        student_name=app.student.user.name,
        fellowship_title=app.fellowship.title,
        admin_comment=review.comment if review else None,
    )


# --- Update fellowship application status ---
@router.put("/applications/{application_id}/status")
def update_application_status(
    application_id: str,
    update_data: ApplicationStatusUpdate,
    db: Session = Depends(get_db),
    current_admin: dict = Depends(get_current_admin),
):
    app = db.query(FellowshipApplication).filter(
        FellowshipApplication.id == application_id).first()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    # Update status
    app.status = update_data.status
    db.add(app)

    # Record admin review
    review = FellowshipReview(
        id=str(application_id) + "-review",
        application_id=app.id,
        admin_id=current_admin["id"],
        comment=update_data.admin_comment,
    )
    db.add(review)
    db.commit()

    # Trigger async notification via Celery
    send_fellowship_application_notification.delay(app.id, update_data.status.value)

    return {"message": "Status updated successfully",
            "new_status": app.status.value}
