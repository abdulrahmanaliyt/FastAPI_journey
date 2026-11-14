import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile, status


UPLOAD_ROOT = Path(__file__).resolve().parents[2] / "uploads"

MAX_FILE_SIZE = 5 * 1024 * 1024

ALLOWED_TYPES = {
    ".pdf": {
        "content_type": "application/pdf",
        "signature": b"%PDF-"
    },
    ".jpg": {
        "content_type": "image/jpeg",
        "signature": b"\xff\xd8\xff"
    },
    ".jpeg": {
        "content_type": "image/jpeg",
        "signature": b"\xff\xd8\xff"
    },
    ".png": {
        "content_type": "image/png",
        "signature": b"\x89PNG\r\n\x1a\n"
    }
}


def save_student_document(user_id: int, file: UploadFile):
    extension = Path(file.filename or "").suffix.lower()

    if extension not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF, JPG, JPEG, and PNG files are allowed"
        )

    file_data = file.file.read(MAX_FILE_SIZE + 1)

    if not file_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty"
        )

    if len(file_data) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File size cannot exceed 5 MB"
        )

    expected_signature = ALLOWED_TYPES[extension]["signature"]

    if not file_data.startswith(expected_signature):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File content does not match its extension"
        )

    user_directory = UPLOAD_ROOT / str(user_id)
    user_directory.mkdir(parents=True, exist_ok=True)

    file_id = uuid.uuid4().hex
    stored_filename = f"{file_id}{extension}"

    file_path = user_directory / stored_filename
    file_path.write_bytes(file_data)

    return {
        "file_id": file_id,
        "original_filename": Path(file.filename).name,
        "size": len(file_data),
        "content_type": ALLOWED_TYPES[extension]["content_type"]
    }


def get_student_document(user_id: int, file_id: str):
    if len(file_id) != 32 or any(
        character not in "0123456789abcdef"
        for character in file_id
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )

    user_directory = UPLOAD_ROOT / str(user_id)

    for extension, details in ALLOWED_TYPES.items():
        file_path = user_directory / f"{file_id}{extension}"

        if file_path.is_file():
            return file_path, details["content_type"]

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Document not found"
    )