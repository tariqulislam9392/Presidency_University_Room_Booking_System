
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models.booking import Booking
from app.core.dependencies import get_db, get_current_admin
from app.models.room import Room
from app.models.room_image import RoomImage
from app.models.user import User
from app.schemas.room import RoomCreate, RoomUpdate, RoomResponse
from app.services.storage_service import upload_image, delete_image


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


@router.get("/admin/all", response_model=list[RoomResponse])
def get_all_rooms_for_admin(
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    return db.query(Room).order_by(Room.id).all()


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



@router.post("/{room_id}/cover-image")
async def upload_room_cover_image(
    room_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    room = db.query(Room).filter(Room.id == room_id).first()

    if room is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Room not found",
        )

    old_image_url = room.cover_image_url

    new_image_url = await upload_image(
        file=file,
        bucket="room-images",
        folder="covers",
    )

    room.cover_image_url = new_image_url

    try:
        db.commit()
        db.refresh(room)
    except Exception:
        db.rollback()
        await delete_image(new_image_url, "room-images")
        raise

    if old_image_url:
        await delete_image(old_image_url, "room-images")

    return {
        "message": "Room cover image uploaded successfully",
        "room_id": room.id,
        "cover_image_url": room.cover_image_url,
    }


@router.get("/{room_id}/gallery")
def get_room_gallery(
    room_id: int,
    db: Session = Depends(get_db),
):
    room = db.query(Room).filter(Room.id == room_id).first()

    if room is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Room not found",
        )

    images = (
        db.query(RoomImage)
        .filter(RoomImage.room_id == room_id)
        .order_by(RoomImage.id.desc())
        .all()
    )

    return {
        "room_id": room.id,
        "images": [
            {
                "id": image.id,
                "image_url": image.image_url,
                "created_at": image.created_at,
            }
            for image in images
        ],
    }


@router.post("/{room_id}/gallery", status_code=status.HTTP_201_CREATED)
async def upload_room_gallery_image(
    room_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    room = db.query(Room).filter(Room.id == room_id).first()

    if room is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Room not found",
        )

    image_url = await upload_image(
        file=file,
        bucket="room-images",
        folder="gallery",
    )

    new_image = RoomImage(
        room_id=room_id,
        image_url=image_url,
    )

    try:
        db.add(new_image)
        db.commit()
        db.refresh(new_image)
    except Exception:
        db.rollback()
        await delete_image(image_url, "room-images")
        raise

    return {
        "message": "Gallery image uploaded successfully",
        "image": {
            "id": new_image.id,
            "room_id": new_image.room_id,
            "image_url": new_image.image_url,
            "created_at": new_image.created_at,
        },
    }


@router.delete("/{room_id}/gallery/{image_id}")
async def delete_room_gallery_image(
    room_id: int,
    image_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    image = (
        db.query(RoomImage)
        .filter(
            RoomImage.id == image_id,
            RoomImage.room_id == room_id,
        )
        .first()
    )

    if image is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Gallery image not found",
        )

    await delete_image(image.image_url, "room-images")

    db.delete(image)
    db.commit()

    return {
        "message": "Gallery image deleted successfully",
        "image_id": image_id,
    }
