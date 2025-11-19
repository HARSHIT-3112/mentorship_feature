from fastapi import APIRouter, Depends, status, HTTPException
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.schemas.fellowship import FellowshipStatusUpdate
from app.services.fellowship_service import FellowshipService
from app.dependencies import get_current_user
from app.tasks.fellowship_tasks import send_fellowship_status_update_notification


router = APIRouter(prefix="/fellowships", tags=["Fellowship Status"])


@router.patch("/{fellowship_id}/status", status_code=status.HTTP_200_OK)
def update_fellowship_status(
    fellowship_id: str,
    payload: FellowshipStatusUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    """
    Update the status of a fellowship (admin or mentor only)
    """
    # Authorization check (optional)
    if current_user.role not in ["admin", "mentor"]:
        raise HTTPException(
            status_code=403,
            detail="Only mentors or admins can update fellowship status"
        )

    updated_fellowship = FellowshipService.update_fellowship_status(
        db=db,
        fellowship_id=fellowship_id,
        new_status=payload.status
    )

    # Trigger async notification via Celery
    send_fellowship_status_update_notification.delay(updated_fellowship.id, payload.status.value)

    return {
        "message": f"Fellowship status updated to "
            "{updated_fellowship.status.value}",
        "fellowship_id": updated_fellowship.id,
        "status": updated_fellowship.status.value
    }
