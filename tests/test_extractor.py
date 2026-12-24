"""Temporary PDF fixture tests for page-by-page extraction."""

from io import BytesIO

import pymupdf as fitz
import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.services.pdf_extractor import PDFValidationError, extract_pdf_pages


@pytest.fixture
def make_pdf():
    """Build a disposable PDF from page text and optional image-only pages."""
    created_documents: list[fitz.Document] = []

    def _make_pdf(
        page_texts: list[str | None], *, password: str | None = None
    ) -> bytes:
        document = fitz.open()
        created_documents.append(document)
        for text in page_texts:
            page = document.new_page()
            if text:
                page.insert_text((72, 72), text, fontsize=12)
            elif text is None:
                pixmap = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 24, 24), 0)
                pixmap.clear_with(255)
                page.insert_image(fitz.Rect(72, 72, 120, 120), pixmap=pixmap)
        output = BytesIO()
        options: dict[str, object] = {}
        if password:
            options.update(
                encryption=fitz.PDF_ENCRYPT_AES_256,
                owner_pw="owner-password",
                user_pw=password,
            )
        document.save(output, **options)
        return output.getvalue()

    yield _make_pdf
    for document in created_documents:
        document.close()


def test_extracts_normal_text_and_cleans_outer_whitespace(make_pdf) -> None:
    data = make_pdf(["  Startup overview: customers, revenue, and growth  "])

    result = extract_pdf_pages(data)

    assert result.page_count == 1
    assert result.pages[0].page_number == 1
    assert result.pages[0].extraction_status == "ok"
    assert result.pages[0].extracted_text.startswith("Startup overview:")
    assert result.pages[0].warning is None


def test_extracts_multiple_pages_with_one_indexed_numbers(make_pdf) -> None:
    data = make_pdf(["Problem and market overview", "Traction and financial summary"])

    result = extract_pdf_pages(data)

    assert [page.page_number for page in result.pages] == [1, 2]
    assert "Problem" in result.pages[0].extracted_text
    assert "Traction" in result.pages[1].extracted_text


def test_empty_page_is_retained_and_flagged(make_pdf) -> None:
    result = extract_pdf_pages(make_pdf(["A page with enough selectable content", ""]))

    assert result.pages[1].page_number == 2
    assert result.pages[1].extracted_text == ""
    assert result.pages[1].extraction_status == "empty"
    assert result.pages[1].warning
    assert result.warnings


def test_rejects_corrupted_pdf() -> None:
    with pytest.raises(PDFValidationError, match="readable PDF"):
        extract_pdf_pages(b"%PDF-this is truncated and invalid")


def test_image_only_page_is_reported_as_insufficient_text(make_pdf) -> None:
    result = extract_pdf_pages(make_pdf([None]))

    assert result.pages[0].extraction_status == "insufficient_text"
    assert result.pages[0].warning
    assert "OCR is not available" in result.warnings[0]


def test_password_protected_pdf_is_rejected(make_pdf) -> None:
    with pytest.raises(PDFValidationError, match="Password-protected"):
        extract_pdf_pages(make_pdf(["Confidential investor summary"], password="secret"))


def test_preserves_financial_values_dates_units_and_table_lines(make_pdf) -> None:
    text = (
        "Revenue       $1,250,000\n"
        "Growth        18.5%\n"
        "ARR           $2.4M\n"
        "Reporting date 2026-12-24"
    )
    result = extract_pdf_pages(make_pdf([text]))
    extracted = result.pages[0].extracted_text

    for value in ("$1,250,000", "18.5%", "$2.4M", "2026-12-24"):
        assert value in extracted
    assert "Revenue" in extracted and "Growth" in extracted and "ARR" in extracted
    assert "\n" in extracted


def test_upload_endpoint_returns_structured_page_data(make_pdf) -> None:
    data = make_pdf(["Market, customers, and revenue opportunity details"])

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/upload",
            files={"file": ("deck.pdf", data, "application/pdf")},
        )

    assert response.status_code == 200
    page = response.json()["pages"][0]
    assert page["page_number"] == 1
    assert page["extraction_status"] == "ok"
    assert page["extracted_text"]
