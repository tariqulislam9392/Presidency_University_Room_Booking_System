
from uuid import uuid4
from pathlib import Path

import httpx
from fastapi import HTTPException, UploadFile, status

from app.core.config import settings


ALLOWED_CONTENT_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}

MAX_FILE_SIZE = 5 * 1024 * 1024


def detect_image_type(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"

    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"

    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"

    return None


def get_storage_timeout():
    return httpx.Timeout(
        connect=15.0,
        write=60.0,
        read=60.0,
        pool=15.0,
    )


async def upload_image(
    file: UploadFile,
    bucket: str,
    folder: str,
) -> str:

    # Validate image content type
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only JPEG, PNG and WEBP images are allowed.",
        )

    # Read file with size limit
    content = await file.read(MAX_FILE_SIZE + 1)

    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Empty image file.",
        )

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image size cannot exceed 5 MB.",
        )

    # Validate actual image file signature
    real_type = detect_image_type(content)

    if real_type is None or real_type != file.content_type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image file.",
        )

    # Generate unique filename
    extension = ALLOWED_CONTENT_TYPES[file.content_type]
    filename = f"{uuid4().hex}{extension}"

    folder = folder.strip("/")
    file_path = f"{folder}/{filename}"

    # Supabase upload URL
    upload_url = (
        f"{settings.SUPABASE_URL.rstrip('/')}"
        f"/storage/v1/object/{bucket}/{file_path}"
    )

    headers = {
        "Authorization": (
            f"Bearer {settings.SUPABASE_SERVICE_ROLE_KEY}"
        ),
        "apikey": settings.SUPABASE_SERVICE_ROLE_KEY,
        "Content-Type": file.content_type,
        "x-upsert": "false",
    }

    try:
        async with httpx.AsyncClient(
            timeout=get_storage_timeout(),
            trust_env=False,
        ) as client:

            response = await client.post(
                upload_url,
                headers=headers,
                content=content,
            )

        if response.status_code not in (200, 201):

            print(
                "SUPABASE UPLOAD STATUS:",
                response.status_code,
            )

            print(
                "SUPABASE UPLOAD RESPONSE:",
                response.text,
            )

            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Image upload failed.",
            )

    except httpx.RequestError as exc:

        print("SUPABASE CONNECTION ERROR:", repr(exc))

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not connect to image storage.",
        )

    # Generate public image URL
    public_url = (
        f"{settings.SUPABASE_URL.rstrip('/')}"
        f"/storage/v1/object/public/{bucket}/{file_path}"
    )

    return public_url


async def delete_image(
    image_url: str,
    bucket: str,
) -> None:

    # Validate image URL
    prefix = (
        f"{settings.SUPABASE_URL.rstrip('/')}"
        f"/storage/v1/object/public/{bucket}/"
    )

    if not image_url.startswith(prefix):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image URL.",
        )

    file_path = image_url[len(prefix):]

    if (
        not file_path
        or ".." in Path(file_path).parts
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image path.",
        )

    # Supabase delete URL
    delete_url = (
        f"{settings.SUPABASE_URL.rstrip('/')}"
        f"/storage/v1/object/{bucket}/{file_path}"
    )

    headers = {
        "Authorization": (
            f"Bearer {settings.SUPABASE_SERVICE_ROLE_KEY}"
        ),
        "apikey": settings.SUPABASE_SERVICE_ROLE_KEY,
    }

    try:
        async with httpx.AsyncClient(
            timeout=get_storage_timeout(),
            trust_env=False,
        ) as client:

            response = await client.delete(
                delete_url,
                headers=headers,
            )

        if response.status_code not in (200, 204):

            print(
                "SUPABASE DELETE STATUS:",
                response.status_code,
            )

            print(
                "SUPABASE DELETE RESPONSE:",
                response.text,
            )

            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Image deletion failed.",
            )

    except httpx.RequestError as exc:

        print(
            "SUPABASE DELETE CONNECTION ERROR:",
            repr(exc),
        )

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not connect to image storage.",
        )
