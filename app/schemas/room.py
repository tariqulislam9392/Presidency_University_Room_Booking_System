from pydantic import BaseModel, ConfigDict, Field


class RoomCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)

    room_number: str = Field(
        min_length=1,
        max_length=30,
    )

    room_type: str = Field(
        pattern=r"^(classroom|lab|seminar)$",
    )

    capacity: int = Field(
        ge=1,
        le=1000,
    )

    location: str = Field(
        min_length=2,
        max_length=150,
    )

    description: str | None = Field(
        default=None,
        max_length=500,
    )


class RoomUpdate(BaseModel):
    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=100,
    )

    room_number: str | None = Field(
        default=None,
        min_length=1,
        max_length=30,
    )

    room_type: str | None = Field(
        default=None,
        pattern=r"^(classroom|lab|seminar)$",
    )

    capacity: int | None = Field(
        default=None,
        ge=1,
        le=1000,
    )

    location: str | None = Field(
        default=None,
        min_length=2,
        max_length=150,
    )

    description: str | None = Field(
        default=None,
        max_length=500,
    )

    is_available: bool | None = None


class RoomResponse(BaseModel):
    id: int
    name: str
    room_number: str
    room_type: str
    capacity: int
    location: str
    description: str | None
    cover_image_url: str | None
    is_available: bool

    model_config = ConfigDict(from_attributes=True)
