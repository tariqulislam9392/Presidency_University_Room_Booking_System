from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_admin, get_db
from app.models.booking import Booking
from app.models.user import User
from app.schemas.auth import UserResponse


router = APIRouter(
    prefix="/admin/users",
    tags=["Admin Users"],
)


@router.get("", response_model=list[UserResponse])
def list_users(
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    return db.query(User).order_by(
        User.created_at.desc(),
        User.id.desc(),
    ).all()


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    if user_id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You cannot delete your own account.",
        )

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    if user.role == "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Other administrator accounts cannot be deleted.",
        )

    has_bookings = db.query(Booking.id).filter(
        Booking.user_id == user_id,
    ).first()
    if has_bookings:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "This user has booking records and cannot be deleted. "
                "No bookings were deleted."
            ),
        )

    db.delete(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "This user has related records and cannot be deleted. "
                "No related records were deleted."
            ),
        ) from exc

    return Response(status_code=status.HTTP_204_NO_CONTENT)
