
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import (
    get_db,
    get_current_user,
    get_current_admin,
)
from app.models.booking import Booking
from app.models.user import User
from app.schemas.booking import (
    BookingCreate,
    BookingResponse,
    BookingStatusUpdate,
)
from app.services.booking_service import create_booking


router = APIRouter(
    prefix="/bookings",
    tags=["Bookings"],
)


# User creates a booking
@router.post(
    "/",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
)
def request_booking(
    booking_data: BookingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        booking = create_booking(
            db=db,
            user_id=current_user.id,
            room_id=booking_data.room_id,
            start_time=booking_data.start_time,
            end_time=booking_data.end_time,
            purpose=booking_data.purpose,
        )
        return booking

    except ValueError as error:
        if str(error) == "Room not found":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=str(error),
            )

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        )


# User sees their own bookings
@router.get("/my", response_model=list[BookingResponse])
def get_my_bookings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return db.query(Booking).filter(
        Booking.user_id == current_user.id
    ).order_by(Booking.created_at.desc()).all()


# User cancels their own booking
@router.patch(
    "/{booking_id}/cancel",
    response_model=BookingResponse,
)
def cancel_booking(
    booking_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    booking = db.query(Booking).filter(
        Booking.id == booking_id,
        Booking.user_id == current_user.id,
    ).first()

    if booking is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found",
        )

    if booking.status not in ("pending", "approved"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Booking cannot be cancelled",
        )

    booking.status = "cancelled"

    db.commit()
    db.refresh(booking)

    return booking


# Admin sees all bookings
@router.get("/admin", response_model=list[BookingResponse])
def get_all_bookings(
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    return db.query(Booking).order_by(
        Booking.created_at.desc()
    ).all()


# Admin approves or rejects a booking
@router.patch(
    "/{booking_id}/status",
    response_model=BookingResponse,
)
def update_booking_status(
    booking_id: int,
    status_data: BookingStatusUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    booking = db.query(Booking).filter(
        Booking.id == booking_id
    ).first()

    if booking is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found",
        )

    if booking.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only pending bookings can be updated",
        )

    # Check conflicts before approving
    if status_data.status == "approved":
        conflicting_booking = db.query(Booking).filter(
            Booking.room_id == booking.room_id,
            Booking.id != booking.id,
            Booking.status.in_(["pending", "approved"]),
            Booking.start_time < booking.end_time,
            Booking.end_time > booking.start_time,
        ).first()

        if conflicting_booking:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Room is already booked for this time",
            )

    booking.status = status_data.status
    booking.admin_note = status_data.admin_note

    db.commit()
    db.refresh(booking)

    return booking
