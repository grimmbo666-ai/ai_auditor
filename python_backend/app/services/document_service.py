from pathlib import Path
import shutil
import uuid

from fastapi import HTTPException, UploadFile

from app.core.constants import ALLOWED_EXTENSIONS

UPLOADS_DIR = Path(__file__).resolve().parents[2] / "uploads"

class DocumentService:

    @staticmethod
    def save(file: UploadFile) -> Path:

        extension = Path(file.filename).suffix.lower()

        if extension not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type: {extension}"
            )

        unique_name = f"{uuid.uuid4().hex}_{file.filename}"

        UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        destination = UPLOADS_DIR / unique_name

        with destination.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        return destination
