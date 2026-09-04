from pathlib import Path
from typing import Optional

from pypdf import PdfReader


class PDFReadError(Exception):
    """
    Custom exception used when a PDF cannot be read.
    """
    pass


def read_pdf_text(file_path: str) -> str:
    """
    Extract machine-readable text from a PDF.

    The text from all pages is combined into one string.
    """

    path = Path(file_path)

    if not path.exists():
        raise PDFReadError(
            f"PDF file does not exist: {file_path}"
        )

    if path.suffix.lower() != ".pdf":
        raise PDFReadError(
            f"Expected a PDF file, received: {path.suffix}"
        )

    try:
        reader = PdfReader(str(path))

    except Exception as exc:
        raise PDFReadError(
            f"Unable to open PDF: {exc}"
        ) from exc

    pages = []

    for page_number, page in enumerate(
        reader.pages,
        start=1
    ):
        try:
            text = page.extract_text() or ""

        except Exception:
            text = ""

        pages.append(
            f"\n--- PAGE {page_number} ---\n{text}"
        )

    combined_text = "\n".join(pages)

    return combined_text

def read_pdf_pages(file_path: str):
    """
    Extract text page by page from a PDF.

    Returns:
        [
            {
                "page_number": 1,
                "text": "..."
            },
            ...
        ]
    """

    path = Path(file_path)

    if not path.exists():
        raise PDFReadError(
            f"PDF file does not exist: {file_path}"
        )

    if path.suffix.lower() != ".pdf":
        raise PDFReadError(
            "The supplied document is not a PDF."
        )

    try:
        reader = PdfReader(str(path))

    except Exception as exc:
        raise PDFReadError(
            f"Unable to open PDF: {exc}"
        ) from exc

    pages = []

    for page_number, page in enumerate(
        reader.pages,
        start=1
    ):

        try:
            text = page.extract_text() or ""

        except Exception:
            text = ""

        pages.append({
            "page_number": page_number,
            "text": text
        })

    return pages

def pdf_has_extractable_text(
    file_path: str,
    minimum_characters: int = 100
) -> bool:
    """
    Check whether a PDF appears to contain
    machine-readable text.

    Useful later for deciding whether OCR is required.
    """

    text = read_pdf_text(file_path)

    cleaned_text = text.strip()

    return len(cleaned_text) >= minimum_characters


def get_pdf_page_count(
    file_path: str
) -> Optional[int]:
    """
    Return the number of pages in a PDF.

    Returns None if the PDF cannot be opened.
    """

    path = Path(file_path)

    if not path.exists():
        return None

    try:
        reader = PdfReader(str(path))
        return len(reader.pages)

    except Exception:
        return None