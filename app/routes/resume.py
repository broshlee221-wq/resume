from fastapi import APIRouter, File, HTTPException, UploadFile
import shutil
import os

from app.services.file_parser import extract_text
from app.services.extractor import (
    ResumeExtractionConfigError,
    ResumeExtractionQuotaError,
    ResumeExtractionServiceError,
    extract_resume_data,
)

router = APIRouter()

UPLOAD_DIR = "uploads"

os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.post("/upload")
async def upload_resume(file: UploadFile = File(...)):
    file_path = f"{UPLOAD_DIR}/{file.filename}"

    # save file
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # extract raw text
    try:
        text = extract_text(file_path, file.filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    # extract structured data
    try:
        structured_data = extract_resume_data(text)
    except ResumeExtractionConfigError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except ResumeExtractionQuotaError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ResumeExtractionServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return {
        "filename": file.filename,
        "parsed_data": structured_data
    }
