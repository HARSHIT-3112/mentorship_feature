from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session
from datetime import datetime
import uuid

from app.db.models.models import Booking, BookingGoal, BookingDocument
from app.schemas.booking import BookingResponse, BookingGoalResponse, BookingDocumentResponse
from app.db.database import get_db
from app.dependencies import get_current_user
from app.services.media_service import upload_file, generate_presigned_url


router = APIRouter(prefix="/booking", tags=["Booking Goals & Documents"])


# ---------------- Helper Functions ---------------- #
async def add_booking_goal(db: Session, booking_id: str, goal_text: str):
    """Add or update booking goal for a booking."""
    booking = db.query(Booking).filter_by(id=booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    # Check if goal exists
    goal = db.query(BookingGoal).filter_by(booking_id=booking_id).first()
    if goal:
        goal.goal_text = goal_text
        goal.updated_at = datetime.utcnow()
    else:
        goal = BookingGoal(
            id=str(uuid.uuid4()),
            booking_id=booking_id,
            goal_text=goal_text,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        db.add(goal)

    db.commit()
    db.refresh(goal)
    return goal


async def upload_booking_document(db: Session, booking_id: str, file: UploadFile):
    """Upload a document to S3 and link it to the booking."""
    booking = db.query(Booking).filter_by(id=booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    # Validate file type
    allowed_extensions = ["pdf", "doc", "docx", "txt", "png", "jpg", "jpeg"]
    extension = file.filename.split(".")[-1].lower()
    if extension not in allowed_extensions:
        raise HTTPException(status_code=400, detail="File type not allowed")

    # Upload file to S3
    file_bytes = await file.read()
    file_key = upload_file(file_bytes, file_extension=extension)

    # Save document record in DB
    document = BookingDocument(
        id=str(uuid.uuid4()),
        booking_id=booking_id,
        filename=file.filename,
        file_path=file_key,  # S3 key
        uploaded_at=datetime.utcnow(),
    )
    db.add(document)
    db.commit()
    db.refresh(document)
    return document


async def list_booking_documents(db: Session, booking_id: str):
    """List all documents uploaded for a booking."""
    booking = db.query(Booking).filter_by(id=booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    documents = db.query(BookingDocument).filter_by(booking_id=booking_id).all()
    # Convert S3 keys to presigned URLs
    document_urls = [generate_presigned_url(doc.file_path) for doc in documents]
    return document_urls


async def get_booking_with_details(db: Session, booking_id: str):
    """Get booking with goals and documents."""
    booking = db.query(Booking).filter_by(id=booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    # Get goal text
    goal_obj = db.query(BookingGoal).filter_by(booking_id=booking_id).first()
    goal_text = goal_obj.goal_text if goal_obj else None

    # Get document URLs
    document_objs = db.query(BookingDocument).filter_by(booking_id=booking_id).all()
    document_urls = [generate_presigned_url(doc.file_path) for doc in document_objs]

    # Build response
    booking_response = BookingResponse.from_orm(booking)
    booking_response.goals = goal_text
    booking_response.documents = document_urls
    return booking_response


# ---------------- Routes ---------------- #
@router.post("/{booking_id}/goal", response_model=BookingGoalResponse)
async def create_or_update_goal(
    booking_id: str,
    goal_text: str = Form(...),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    # Optional: Check if current_user is allowed to modify this booking
    booking = db.query(Booking).filter_by(id=booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    if booking.student_id != current_user.id and booking.mentor_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to modify this booking")

    goal = await add_booking_goal(db, booking_id, goal_text)
    return goal


@router.post("/{booking_id}/documents", response_model=BookingDocumentResponse)
async def upload_document(
    booking_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    # Optional: Check if current_user is allowed to upload for this booking
    booking = db.query(Booking).filter_by(id=booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    if booking.student_id != current_user.id and booking.mentor_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to upload document for this booking")

    document = await upload_booking_document(db, booking_id, file)
    return document


@router.get("/{booking_id}", response_model=BookingResponse)
async def get_booking_details(
    booking_id: str,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    """Get booking details including goals and documents."""
    booking = await get_booking_with_details(db, booking_id)
    return booking


@router.get("/{booking_id}/documents", response_model=list[BookingDocumentResponse])
async def get_documents(
    booking_id: str,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    booking = db.query(Booking).filter_by(id=booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    if booking.student_id != current_user.id and booking.mentor_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to view documents for this booking")

    documents = await list_booking_documents(db, booking_id)
    return documents
