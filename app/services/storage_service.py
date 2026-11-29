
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


async def upload_image(
    file: UploadFile,
    bucket: str,
    folder: str,
) -> str:
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only JPEG, PNG and WEBP images are allowed.",
        )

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

    extension = ALLOWED_CONTENT_TYPES[file.content_type]
    filename = f"{uuid4().hex}{extension}"
    file_path = f"{folder.strip('/')}/{filename}"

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
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                upload_url,
                headers=headers,
                content=content,
            )

        if response.status_code not in (200, 201):
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Image upload failed.",
            )

    except httpx.RequestError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not connect to image storage.",
        )

    public_url = (
        f"{settings.SUPABASE_URL.rstrip('/')}"
        f"/storage/v1/object/public/{bucket}/{file_path}"
    )

    return public_url


async def delete_image(image_url: str, bucket: str) -> None:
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

    if not file_path or ".." in Path(file_path).parts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image path.",
        )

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
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.delete(
                delete_url,
                headers=headers,
            )

        if response.status_code not in (200, 204):
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Image deletion failed.",
            )

    except httpx.RequestError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not connect to image storage.",
        )
