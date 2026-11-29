
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.booking import Booking
from app.models.room import Room


def create_booking(
    db: Session,
    user_id: int,
    room_id: int,
    start_time: datetime,
    end_time: datetime,
    purpose: str,
) -> Booking:

    # Check whether the room exists
    room = db.query(Room).filter(
        Room.id == room_id
    ).first()

    if room is None:
        raise ValueError("Room not found")

    if not room.is_available:
        raise ValueError("Room is not available")

    # Check booking time conflicts
    conflicting_booking = db.query(Booking).filter(
        Booking.room_id == room_id,
        Booking.status.in_(["pending", "approved"]),
        Booking.start_time < end_time,
        Booking.end_time > start_time,
    ).first()

    if conflicting_booking:
        raise ValueError(
            "Room is already booked for this time"
        )

    # Create new booking
    new_booking = Booking(
        user_id=user_id,
        room_id=room_id,
        start_time=start_time,
        end_time=end_time,
        purpose=purpose,
        status="pending",
    )

    db.add(new_booking)
    db.commit()
    db.refresh(new_booking)

    return new_booking
