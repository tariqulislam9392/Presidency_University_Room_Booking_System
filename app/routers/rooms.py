
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models.booking import Booking
from app.core.dependencies import get_db, get_current_admin
from app.models.room import Room
from app.models.user import User
from app.schemas.room import RoomCreate, RoomUpdate, RoomResponse


router = APIRouter(
    prefix="/rooms",
    tags=["Rooms"],
)


@router.get("/", response_model=list[RoomResponse])
def get_rooms(
    room_type: str | None = None,
    min_capacity: int | None = None,
    db: Session = Depends(get_db),
):
    query = db.query(Room).filter(
        Room.is_available == True
    )

    if room_type:
        query = query.filter(Room.room_type == room_type)

    if min_capacity is not None:
        query = query.filter(Room.capacity >= min_capacity)

    return query.order_by(Room.id).all()


@router.get("/{room_id}", response_model=RoomResponse)
def get_room(
    room_id: int,
    db: Session = Depends(get_db),
):
    room = db.query(Room).filter(
        Room.id == room_id
    ).first()

    if room is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Room not found",
        )

    return room


@router.post(
    "/",
    response_model=RoomResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_room(
    room_data: RoomCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    new_room = Room(**room_data.model_dump())

    db.add(new_room)

    try:
        db.commit()
        db.refresh(new_room)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Room name or room number already exists",
        )

    return new_room


@router.patch("/{room_id}", response_model=RoomResponse)
def update_room(
    room_id: int,
    room_data: RoomUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    room = db.query(Room).filter(
        Room.id == room_id
    ).first()

    if room is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Room not found",
        )

    update_data = room_data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(room, field, value)

    try:
        db.commit()
        db.refresh(room)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Room name or room number already exists",
        )

    return room


@router.get("/{room_id}/booked-times")
def get_room_booked_times(
    room_id: int,
    db: Session = Depends(get_db),
):
    room = db.query(Room).filter(Room.id == room_id).first()

    if room is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Room not found",
        )

    bookings = (
        db.query(Booking)
        .filter(
            Booking.room_id == room_id,
            Booking.status.in_(["pending", "approved"]),
        )
        .order_by(Booking.start_time.asc())
        .all()
    )

    return {
        "room_id": room.id,
        "room_name": room.name,
        "booked_times": [
            {
                "booking_id": booking.id,
                "start_time": booking.start_time,
                "end_time": booking.end_time,
                "status": booking.status,
            }
            for booking in bookings
        ],
    }

