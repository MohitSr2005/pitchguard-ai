"""Safe, text-only extraction from uploaded PDF bytes."""

from dataclasses import dataclass
import re

import pymupdf as fitz

from backend.schemas.upload import ExtractedPage


class PDFValidationError(ValueError):
    """Raised when an upload is not a readable, supported PDF."""


class PDFExtractionError(RuntimeError):
    """Raised when a valid PDF cannot be read for text extraction."""


@dataclass(frozen=True)
class PDFExtractionResult:
    """Page-level extraction result and user-facing processing warnings."""

    page_count: int
    pages: list[ExtractedPage]
    warnings: list[str]


MINIMUM_EXTRACTABLE_CHARACTERS = 20


def _clean_page_text(text: str) -> str:
    """Trim extraction noise while retaining line breaks and table spacing."""
    cleaned_lines: list[str] = []
    previous_was_blank = False
    for raw_line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        # Remove control characters but retain ordinary spaces and tabs because
        # column spacing can carry useful table relationships.
        line = "".join(char for char in raw_line if char in "\t " or char.isprintable())
        line = line.strip()
        if not line:
            if cleaned_lines and not previous_was_blank:
                cleaned_lines.append("")
            previous_was_blank = True
            continue
        # Tabs are layout noise in plain text; spaces and all financial tokens
        # (including %, currency marks, and units) remain untouched.
        line = re.sub(r"\t+", " ", line)
        cleaned_lines.append(line)
        previous_was_blank = False
    while cleaned_lines and not cleaned_lines[-1]:
        cleaned_lines.pop()
    return "\n".join(cleaned_lines)


def extract_pdf_pages(data: bytes) -> PDFExtractionResult:
    """Extract plain text from each page without interpreting embedded content."""
    if not data:
        raise PDFValidationError("The uploaded PDF is empty.")

    try:
        document = fitz.open(stream=data, filetype="pdf")
    except (fitz.FileDataError, RuntimeError, ValueError) as exc:
        raise PDFValidationError("The file is not a readable PDF or is corrupted.") from exc

    try:
        if not document.is_pdf:
            raise PDFValidationError("The uploaded file is not a PDF.")
        if document.needs_pass:
            raise PDFValidationError("Password-protected PDFs are not supported.")
        page_count = document.page_count
        if page_count == 0:
            raise PDFValidationError("The PDF contains no pages.")

        pages: list[ExtractedPage] = []
        text_page_count = 0
        try:
            for index in range(page_count):
                # Extract plain text only. PDF scripts, actions, annotations, and
                # other embedded objects are never executed or treated as directives.
                page = document.load_page(index)
                text = _clean_page_text(page.get_text("text"))
                meaningful_characters = len("".join(text.split()))
                if meaningful_characters >= MINIMUM_EXTRACTABLE_CHARACTERS:
                    text_page_count += 1
                if not text and page.get_images(full=True):
                    extraction_status = "insufficient_text"
                    warning = (
                        "This page contains image content but no selectable text. "
                        "OCR is not available."
                    )
                elif not text:
                    extraction_status = "empty"
                    warning = "No selectable text was found on this page."
                elif meaningful_characters < MINIMUM_EXTRACTABLE_CHARACTERS:
                    extraction_status = "insufficient_text"
                    warning = (
                        "Very little selectable text was found; this page may be scanned or image-only. "
                        "OCR is not available."
                    )
                else:
                    extraction_status = "ok"
                    warning = None
                pages.append(
                    ExtractedPage(
                        page_number=index + 1,
                        extracted_text=text,
                        extraction_status=extraction_status,
                        warning=warning,
                    )
                )
        except (RuntimeError, ValueError) as exc:
            raise PDFExtractionError("The PDF could not be fully read.") from exc

        warnings: list[str] = []
        if text_page_count == 0:
            warnings.append(
                "No pages contained sufficient selectable text. Scanned or image-only content may require OCR; OCR is not available."
            )
        elif text_page_count < page_count:
            warnings.append("Some pages contain no selectable text and may be scanned images.")

        return PDFExtractionResult(page_count=page_count, pages=pages, warnings=warnings)
    finally:
        document.close()
