"""PDF upload and text extraction endpoint."""

from fastapi import APIRouter, File, HTTPException, UploadFile, status

from backend.schemas.upload import PDFExtractionResponse
from backend.services.pdf_extractor import (
    PDFExtractionResult,
    PDFExtractionError,
    PDFValidationError,
    extract_pdf_pages,
)

router = APIRouter(tags=["documents"])
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
READ_CHUNK_BYTES = 1024 * 1024


async def _read_upload_limited(upload: UploadFile) -> bytes:
    """Read at most the configured upload limit plus one byte."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(min(READ_CHUNK_BYTES, MAX_UPLOAD_BYTES + 1 - total))
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="PDF exceeds the 20 MB upload limit.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


async def extract_uploaded_pdf(file: UploadFile) -> tuple[str, PDFExtractionResult]:
    """Validate and extract one uploaded PDF for upload and analysis routes."""
    filename = file.filename or ""
    if not filename.lower().endswith(".pdf"):
        await file.close()
        raise HTTPException(status_code=415, detail="Only PDF files are accepted.")
    if file.content_type not in {"application/pdf", "application/octet-stream"}:
        await file.close()
        raise HTTPException(status_code=415, detail="Only PDF files are accepted.")

    try:
        data = await _read_upload_limited(file)
        result = extract_pdf_pages(data)
        return filename, result
    except PDFValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except PDFExtractionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        await file.close()


@router.post("/upload", response_model=PDFExtractionResponse)
async def upload_pdf(file: UploadFile = File(...)) -> PDFExtractionResponse:
    """Validate an uploaded PDF and return extracted text grouped by page."""
    filename, result = await extract_uploaded_pdf(file)

    return PDFExtractionResponse(
        filename=filename,
        page_count=result.page_count,
        pages=result.pages,
        warnings=result.warnings,
    )
