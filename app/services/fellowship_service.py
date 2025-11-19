from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from app.db.models.fellowship import (
    Fellowship, FellowshipStatus, FellowshipApplication, ApplicationStatus
)


class FellowshipService:

    @staticmethod
    def update_fellowship_status(
        db: Session,
        fellowship_id: str,
        new_status: FellowshipStatus
    ):
        # Fetch the fellowship
        fellowship = db.query(Fellowship).filter(
            Fellowship.id == fellowship_id).first()
        if not fellowship:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Fellowship not found")

        # Allowed transitions
        allowed_transitions = {
            FellowshipStatus.OPEN: [FellowshipStatus.ONGOING,
                                    FellowshipStatus.CLOSED],
            FellowshipStatus.ONGOING: [FellowshipStatus.COMPLETED],
            FellowshipStatus.COMPLETED: [FellowshipStatus.CLOSED],
            FellowshipStatus.CLOSED: []
        }

        # Validate transition
        if FellowshipStatus(new_status) not in allowed_transitions[
            fellowship.status]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot transition from {fellowship.status.value} to "
                    "{new_status.value}"
            )

        # Apply new status
        fellowship.status = FellowshipStatus(new_status)

        # Optional: Auto-update related applications
        if fellowship.status == FellowshipStatus.ONGOING:
            # Mark all approved applications as active
            db.query(FellowshipApplication).filter(
                FellowshipApplication.fellowship_id == fellowship.id,
                FellowshipApplication.status == ApplicationStatus.APPROVED
            ).update({
                FellowshipApplication.status: ApplicationStatus.UNDER_REVIEW})

        elif fellowship.status == FellowshipStatus.COMPLETED:
            # When completed, mark all pending as rejected
            db.query(FellowshipApplication).filter(
                FellowshipApplication.fellowship_id == fellowship.id,
                FellowshipApplication.status == ApplicationStatus.PENDING
            ).update({
                FellowshipApplication.status: ApplicationStatus.REJECTED})

        elif fellowship.status == FellowshipStatus.CLOSED:
            # Archive logic could go here (optional)
            pass

        db.commit()
        db.refresh(fellowship)
        return fellowship
