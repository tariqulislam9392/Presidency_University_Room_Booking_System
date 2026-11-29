
from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field, model_validator


class BookingCreate(BaseModel):
    room_id: int = Field(gt=0)

    start_time: datetime

    end_time: datetime

    purpose: str = Field(
        min_length=5,
        max_length=255,
    )

    @model_validator(mode="after")
    def validate_booking_time(self):
        if self.start_time.tzinfo is None or self.end_time.tzinfo is None:
            raise ValueError("Booking times must include a timezone")

        if self.start_time <= datetime.now(timezone.utc):
            raise ValueError("Start time must be in the future")

        if self.start_time >= self.end_time:
            raise ValueError("End time must be after start time")

        return self


class BookingResponse(BaseModel):
    id: int
    user_id: int
    room_id: int
    start_time: datetime
    end_time: datetime
    purpose: str
    status: str
    admin_note: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BookingStatusUpdate(BaseModel):
    status: str = Field(
        pattern=r"^(approved|rejected)$",
    )

    admin_note: str | None = Field(
        default=None,
        max_length=500,
    )
