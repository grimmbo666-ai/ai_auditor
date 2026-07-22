from fastapi import APIRouter, UploadFile, File

from app.core.logging import logger
from app.services.document_service import DocumentService

router = APIRouter(prefix="/documents", tags=["Documents"])

@router.get("/")
def get_documents():
    return {"message": "Documents API is ready"}

@router.post("/upload")
async def upload_document(file: UploadFile = File(...)):

    saved_file = DocumentService.save(file)

    logger.info(f"File saved: {saved_file}")

    return {
        "status": "success",
        "filename": file.filename,
        "saved_to": str(saved_file)
    }
