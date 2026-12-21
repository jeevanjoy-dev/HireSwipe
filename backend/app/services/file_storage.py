
from io import BytesIO
from pathlib import PurePosixPath
from uuid import uuid4
from zipfile import ZipFile, BadZipFile
import os

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from fastapi import HTTPException, UploadFile, status


# --------------------------------------------------
# BACKBLAZE B2 CONFIGURATION
# --------------------------------------------------

B2_ENDPOINT_URL = os.getenv("B2_ENDPOINT_URL")
B2_REGION = os.getenv("B2_REGION")
B2_ACCESS_KEY_ID = os.getenv("B2_ACCESS_KEY_ID")
B2_SECRET_ACCESS_KEY = os.getenv("B2_SECRET_ACCESS_KEY")
B2_BUCKET_NAME = os.getenv("B2_BUCKET_NAME")


def get_b2_client():
    """Create an S3-compatible Backblaze B2 client."""

    required_settings = [
        B2_ENDPOINT_URL,
        B2_REGION,
        B2_ACCESS_KEY_ID,
        B2_SECRET_ACCESS_KEY,
        B2_BUCKET_NAME,
    ]

    if not all(required_settings):
        raise RuntimeError("Backblaze B2 configuration is incomplete.")

    return boto3.client(
        "s3",
        endpoint_url=B2_ENDPOINT_URL,
        aws_access_key_id=B2_ACCESS_KEY_ID,
        aws_secret_access_key=B2_SECRET_ACCESS_KEY,
        region_name=B2_REGION,
    )


# --------------------------------------------------
# FILE VALIDATION CONFIGURATION
# --------------------------------------------------

ALLOWED_RESUME_EXTENSIONS = {".pdf", ".docx"}

ALLOWED_PHOTO_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
}

MAX_RESUME_SIZE = 5 * 1024 * 1024
MAX_PHOTO_SIZE = 2 * 1024 * 1024

ALLOWED_CATEGORIES = {
    "candidate_resumes",
    "application_resumes",
    "candidate_profile_photos",
    "recruiter_profile_photos",
    "company_admin_profile_photos",
    "company_verification_documents",
    "company_logos",
}


# --------------------------------------------------
# FILE CONTENT VALIDATION
# --------------------------------------------------

def validate_file_content(content: bytes, extension: str) -> bool:
    """Validate uploaded files using their actual file signatures."""

    if extension == ".pdf":
        return content.startswith(b"%PDF-")

    if extension == ".docx":
        try:
            with ZipFile(BytesIO(content)) as archive:
                return (
                    "word/document.xml" in archive.namelist()
                    and "[Content_Types].xml" in archive.namelist()
                )
        except (BadZipFile, OSError):
            return False

    if extension in {".jpg", ".jpeg"}:
        return content.startswith(b"\xff\xd8\xff")

    if extension == ".png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")

    if extension == ".webp":
        return (
            len(content) >= 12
            and content.startswith(b"RIFF")
            and content[8:12] == b"WEBP"
        )

    return False


# --------------------------------------------------
# STORAGE KEY VALIDATION
# --------------------------------------------------

def validate_storage_key(storage_key: str) -> None:
    """Validate a B2 object key and prevent path traversal."""

    if not storage_key or "\\" in storage_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file reference.",
        )

    path = PurePosixPath(storage_key)

    if (
        path.is_absolute()
        or ".." in path.parts
        or len(path.parts) != 2
        or path.parts[0] not in ALLOWED_CATEGORIES
        or path.name in {"", ".", ".."}
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file reference.",
        )


# --------------------------------------------------
# SAVE UPLOADED FILE TO B2
# --------------------------------------------------

async def save_upload(
    upload: UploadFile,
    category: str,
    allowed_extensions: set[str],
    max_size: int,
) -> str:
    """Validate and upload a file to Backblaze B2."""

    if category not in ALLOWED_CATEGORIES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid storage category.",
        )

    extension = PurePosixPath(upload.filename or "").suffix.lower()

    if extension not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file extension.",
        )

    content = await upload.read(max_size + 1)

    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    if len(content) > max_size:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File exceeds the maximum allowed size.",
        )

    if not validate_file_content(content, extension):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file content.",
        )

    filename = f"{uuid4().hex}{extension}"
    storage_key = f"{category}/{filename}"

    try:
        client = get_b2_client()

        client.put_object(
            Bucket=B2_BUCKET_NAME,
            Key=storage_key,
            Body=content,
            ContentType=(
                upload.content_type or "application/octet-stream"
            ),
        )

    except (BotoCoreError, ClientError, RuntimeError):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not save uploaded file.",
        )

    return storage_key


# --------------------------------------------------
# GET STORED FILE FROM B2
# --------------------------------------------------

def get_stored_file(storage_key: str) -> bytes:
    """Download a stored file from Backblaze B2."""

    validate_storage_key(storage_key)

    try:
        client = get_b2_client()

        response = client.get_object(
            Bucket=B2_BUCKET_NAME,
            Key=storage_key,
        )

        return response["Body"].read()

    except (BotoCoreError, ClientError, RuntimeError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found.",
        )


# --------------------------------------------------
# DELETE STORED FILE FROM B2
# --------------------------------------------------

def delete_stored_file(storage_key: str | None) -> None:
    """Delete a stored file from Backblaze B2."""

    if not storage_key:
        return

    validate_storage_key(storage_key)

    try:
        client = get_b2_client()

        client.delete_object(
            Bucket=B2_BUCKET_NAME,
            Key=storage_key,
        )

    except (BotoCoreError, ClientError, RuntimeError):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not delete stored file.",
        )
