from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models.models import MentorService, Mentor
from app.schemas.mentor import MentorServiceCreate, MentorServiceUpdate, MentorServiceResponse
from app.dependencies import get_current_user


router = APIRouter(prefix="/mentor-services", tags=["Mentor Services"])


@router.post("/", response_model=MentorServiceResponse, status_code=status.HTTP_201_CREATED)
def create_service(
    service_in: MentorServiceCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Only mentors can create services."""
    mentor = db.query(Mentor).filter(Mentor.user_id == current_user.id).first()
    if not mentor:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only mentors can create services"
        )

    service = MentorService(
        mentor_id=mentor.id,
        **service_in.model_dump(exclude_unset=True)
    )
    db.add(service)
    db.commit()
    db.refresh(service)
    return service


@router.get("/", response_model=list[MentorServiceResponse])
def list_services(db: Session = Depends(get_db)):
    """List all mentor services."""
    return db.query(MentorService).all()


@router.put("/{service_id}", response_model=MentorServiceResponse)
def update_service(
    service_id: str,
    service_in: MentorServiceUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Update a mentor service."""

    service = db.query(MentorService).filter(MentorService.id == service_id).first()
    if not service:
        raise HTTPException(status_code=404, detail="Service not found")

    # Check that the current user is the owner mentor
    if service.mentor.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the owner mentor can update this service"
        )

    for field, value in service_in.model_dump(exclude_unset=True).items():
        setattr(service, field, value)
    db.commit()
    db.refresh(service)
    return service


@router.delete("/{service_id}")
def delete_service(
    service_id: str,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """Delete a mentor service. Only the mentor who owns it can delete it."""

    # Find the service
    service = db.query(MentorService).filter(MentorService.id == service_id).first()
    if not service:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found")

    # Find the mentor linked to current user
    mentor = db.query(Mentor).filter(Mentor.user_id == current_user.id).first()
    if not mentor or service.mentor_id != mentor.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to delete this service"
        )

    db.delete(service)
    db.commit()
    return {"ok": True}
