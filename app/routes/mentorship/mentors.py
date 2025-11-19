from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, Query, status
from typing import List
from sqlalchemy import func

from app.schemas.mentor import MentorCreate, MentorResponse, MentorServiceResponse, MentorUpdate
from app.schemas.student import StudentResponse
from app.schemas.review import ReviewResponse, ReviewCreate, RatingsSummary
from app.schemas.availability import AvailabilityResponse
from app.schemas.mentor import UserPublic

from app.dependencies import get_current_user
from app.services import media_service
from app.db.database import get_db
from sqlalchemy.orm import Session
from app.db.database import SessionLocal
from app.db.models.models import Mentor, MentorService, Specialization,MentorAvailability

from app.db.models.review import Review
from app.db.models.models import User
from app.db.models.student import Student
from app.db.models.models import Booking, BookingStatus
from datetime import datetime
from enum import Enum


router = APIRouter(prefix="/mentors", tags=["Mentors"])


@router.get("/{mentor_id}", response_model=MentorResponse)
def get_mentor_profile(mentor_id: str,
                       db: Session = Depends(get_db),
                       current_user = Depends(get_current_user)):
    mentor = db.query(Mentor).filter(Mentor.id == mentor_id).first()
    if not mentor:
        raise HTTPException(status_code=404, detail="Mentor not found")

    services = db.query(MentorService).filter(MentorService.mentor_id == mentor.id).all()
    availabilities = db.query(MentorAvailability).filter(
        MentorAvailability.mentor_id == mentor.id,
        MentorAvailability.start_time >= func.now()
    ).order_by(MentorAvailability.start_time).limit(20).all()

    reviews_q = db.query(Review).filter(Review.mentor_id == mentor.id).order_by(Review.created_at.desc()).limit(5).all()

    services_out = [
        MentorServiceResponse(
            id=s.id,
            mentor_id=s.mentor_id,  # use snake_case to match Pydantic field
            service_type=s.service_type,  # string is fine
            price=s.price,
            description=s.description,
            created_at=s.created_at or datetime.utcnow(),  # provide fallback if needed
            updated_at=s.updated_at or datetime.utcnow(),
        )
        for s in services
    ]

    avails_out = [
        AvailabilityResponse(
            id=a.id,
            mentor_id=a.mentor_id,
            start_time=a.start_time,   # use the exact field name AvailabilityResponse expects
            end_time=a.end_time,
            is_booked=bool(a.is_booked),
            created_at=getattr(a, "created_at", None),
            updated_at=getattr(a, "updated_at", None),
        )
        for a in availabilities
    ]

    reviews_out = []
    for r in reviews_q:
        student_name = None
        if r.student and r.student.user:
            student_name = r.student.user.name
        reviews_out.append(ReviewResponse(
            id=r.id,
            mentor_id=r.mentor_id,
            student_id=r.student_id,
            rating=r.rating,
            comment=r.comment,
            created_at=r.created_at,
            studentSummary=StudentResponse(id=r.student_id, name=student_name)
        ))

    out = MentorResponse(
        id=mentor.id,
        user=UserPublic.model_validate(mentor.user),  # <-- nested user here
        bio=mentor.bio,
        skills=mentor.skills or [],
        experience_years=mentor.experience_years,
        portfolio_urls=mentor.portfolio_urls or [],
        location=mentor.location,
        services=services_out,
        availabilities=avails_out,
        reviews=reviews_out,
        completed_sessions_count=mentor.completed_sessions_count,
        specializations=mentor.specializations,
        education=mentor.education,
        contributions=mentor.contributions,
        created_at=mentor.created_at,
        updated_at=mentor.updated_at,
    )
    return out


@router.get("/{mentor_id}/reviews", response_model=List[ReviewResponse])
def get_mentor_reviews(
    mentor_id: str,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    mentor = db.query(Mentor).filter(Mentor.id == mentor_id).first()
    if not mentor:
        raise HTTPException(status_code=404, detail="Mentor not found")

    q = db.query(Review).filter(Review.mentor_id == mentor_id).order_by(Review.created_at.desc())
    reviews = q.offset(offset).limit(limit).all()

    out = []
    for r in reviews:
        student_name = r.student.user.name if r.student and r.student.user else None
        out.append(ReviewResponse(
            id=r.id,
            mentor_id=r.mentor_id,
            student_id=r.student_id,
            rating=r.rating,
            comment=r.comment,
            created_at=r.created_at,
            studentSummary=StudentResponse(
                id=r.student.id,
                user_id=r.student.user_id,
                name=r.student.user.name if r.student and r.student.user else None,
                created_at=r.student.created_at,
                updated_at=r.student.updated_at
            )
        ))
    return out


@router.get("/{mentor_id}/services", response_model=List[MentorServiceResponse])
def get_mentor_services(mentor_id: str, db: Session = Depends(get_db)):
    services = db.query(MentorService).filter(MentorService.mentor_id == mentor_id).all()
    return [
        MentorServiceResponse(
            id=s.id,
            mentor_id=s.mentor_id,  # use snake_case to match Pydantic field
            service_type=s.service_type,  # string is fine
            price=s.price,
            description=s.description,
            created_at=s.created_at or datetime.utcnow(),  # provide fallback if needed
            updated_at=s.updated_at or datetime.utcnow(),
        )
        for s in services
    ]


@router.post("/{mentor_id}/reviews", response_model=ReviewResponse, status_code=status.HTTP_201_CREATED)
def create_review(
    mentor_id: str,
    payload: ReviewCreate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    # Get the student row
    student_row = db.query(Student).filter(Student.user_id == current_user.id).first()
    if not student_row:
        raise HTTPException(status_code=403, detail="Only authenticated students may leave reviews")

    # Check for completed booking
    completed = db.query(Booking).filter(
        Booking.mentor_id == mentor_id,
        Booking.student_id == student_row.id,
        Booking.status == BookingStatus.CONFIRMED
    ).first()

    if not completed:
        raise HTTPException(
            status_code=403,
            detail="You can only review mentors after completing a session"
        )

    # Create review
    review = Review(
        mentor_id=mentor_id,
        student_id=student_row.id,
        rating=payload.rating,
        comment=payload.comment
    )
    db.add(review)
    db.commit()
    db.refresh(review)

    # Fetch student name safely within the session
    student_user = db.query(User).filter(User.id == student_row.user_id).first()
    student_name = student_user.name if student_user else None

    return ReviewResponse(
        id=review.id,
        mentor_id=review.mentor_id,
        student_id=review.student_id,
        rating=review.rating,
        comment=review.comment,
        created_at=review.created_at,
        studentSummary=StudentResponse(
            id=student_row.id,
            user_id=student_row.user_id,
            name=student_name,
            created_at=student_row.created_at,
            updated_at=student_row.updated_at
        )
    )



@router.get("/{mentor_id}/ratings-summary", response_model=RatingsSummary)
def ratings_summary(mentor_id: str, db: Session = Depends(get_db)):
    # compute average rating and counts per star
    avg = db.query(func.avg(Review.rating)).filter(Review.mentor_id == mentor_id).scalar()
    total = db.query(func.count(Review.id)).filter(Review.mentor_id == mentor_id).scalar() or 0

    breakdown_q = db.query(
        Review.rating,
        func.count(Review.id)
    ).filter(Review.mentor_id == mentor_id).group_by(Review.rating).all()
    breakdown = {str(rating): int(count) for rating, count in breakdown_q}
    # ensure keys 1..5 exist
    for i in range(1, 6):
        breakdown.setdefault(str(i), 0)

    return RatingsSummary(average=float(avg) if avg else None, count=total, breakdown=breakdown)


@router.patch("/{mentor_id}", response_model=MentorResponse)
def update_mentor(
    mentor_id: str,
    payload: MentorUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    mentor = db.query(Mentor).filter(Mentor.id == mentor_id).first()
    if not mentor:
        raise HTTPException(status_code=404, detail="Mentor not found")

    # allow only owner or admin
    if current_user.id != mentor.user_id and getattr(current_user, "role", None) != "admin" and getattr(current_user, "role", None) != "ADMIN":
        raise HTTPException(status_code=403, detail="Not allowed")

    for field, value in payload.model_dump(exclude_unset=True).items():
        # convert camelCase to model names if necessary
        if field == "experienceYears":
            setattr(mentor, "experience_years", value)
        elif field == "portfolioUrls":
            setattr(mentor, "portfolio_urls", value)
        else:
            setattr(mentor, field, value)
    db.commit()
    db.refresh(mentor)

    # reuse get_mentor_profile formatting
    return get_mentor_profile(mentor_id, db=db, current_user=current_user)


@router.delete("/{mentor_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_mentor(
    mentor_id: str,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    mentor = db.query(Mentor).filter(Mentor.id == mentor_id).first()
    if not mentor:
        raise HTTPException(status_code=404, detail="Mentor not found")
    if current_user.id != mentor.user_id and getattr(current_user, "role", None) != "admin" and getattr(current_user, "role", None) != "ADMIN":
        raise HTTPException(status_code=403, detail="Not allowed")
    # Prevent deletion if there are active bookings or fellowships (business rule)
    active_booking = db.query(Booking).filter(Booking.mentor_id == mentor_id, Booking.status != BookingStatus.COMPLETED).first()
    if active_booking:
        raise HTTPException(status_code=409, detail="Mentor has active bookings and cannot be deleted")
    db.delete(mentor)
    db.commit()
    return None


def _to_plain(item):
    if item is None:
        return None
    if hasattr(item, "model_dump"):  # pydantic v2
        return item.model_dump()
    return item

@router.post("/", response_model=MentorResponse)
def create_mentor_route(
    request: MentorCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    """Create a mentor profile."""

    # 0) Ensure we don't create a second mentor for the same user
    existing = db.query(Mentor).filter(Mentor.user_id == current_user.id).first()
    if existing:
        # Either return existing (200) or raise 409 — choose what makes sense
        raise HTTPException(status_code=409, detail="Mentor profile already exists for this user")

    # 1) Fetch specializations by IDs (if provided)
    specializations = []
    if getattr(request, "specialization_ids", None):
        specializations = db.query(Specialization).filter(
            Specialization.id.in_(request.specialization_ids)
        ).all()
        if not specializations and len(request.specialization_ids) > 0:
            raise HTTPException(status_code=404, detail="One or more specializations not found")

    education_list = [ _to_plain(e) for e in (request.education or []) ]
    contributions_list = [ _to_plain(c) for c in (request.contributions or []) ]

    mentor = Mentor(
        user_id=current_user.id,
        bio=request.bio,
        skills=list(request.skills or []),
        experience_years=request.experience_years,
        portfolio_urls=list(request.portfolio_urls or []),
        location=request.location,
        education=education_list,
        contributions=contributions_list,
        specializations=specializations
    )

    db.add(mentor)
    db.commit()
    db.refresh(mentor)
    return mentor


@router.get("/", response_model=List[MentorResponse])
def list_mentors_route(db: Session = Depends(get_db)):
    """List all mentors."""
    return db.query(Mentor).all()


@router.post("/upload-profile-picture")
async def upload_profile_picture(file: UploadFile = File(...)):
    """Upload mentor profile picture."""
    file_bytes = await file.read()
    file_name = media_service.upload_file(file_bytes, file.filename.split('.')[-1])
    url = media_service.generate_presigned_url(file_name)
    return {"file_name": file_name, "url": url}


@router.post("/upload-portfolio")
async def upload_portfolio(file: UploadFile = File(...)):
    """Upload mentor portfolio file."""
    file_bytes = await file.read()
    file_name = media_service.upload_file(file_bytes, file.filename.split('.')[-1])
    url = media_service.generate_presigned_url(file_name)
    return {"file_name": file_name, "url": url}
