# app/extractor.py
"""
PDF -> text extractor with OCR fallback.

Workflow:
1. Try text extraction via pdfplumber (fast, for digital PDFs).
2. If text is too short or extraction fails, convert pages to images (pdf2image)
   and run pytesseract OCR on each image.
3. Return (full_text, ocr_used: bool)

Notes:
- Requires system tesseract binary installed (apt/brew/choco). pytesseract is a wrapper.
- pdf2image requires poppler (system package) for convert_from_bytes to work.
- Keep page_limit small for API safety; large scanned PDFs are slow.
"""

import io
import logging
from typing import Tuple

import pdfplumber

# optional OCR dependencies
try:
    from pdf2image import convert_from_bytes
    import pytesseract
    OCR_AVAILABLE = True
except Exception:
    OCR_AVAILABLE = False

# Configure logging
logger = logging.getLogger(__name__)

# Tunable constants
MIN_TEXT_LENGTH_FOR_NO_OCR = 120        # if extracted text shorter than this -> run OCR
OCR_PAGE_LIMIT = 8                      # maximum pages to OCR to avoid huge jobs
DPI = 300                                # image DPI for OCR quality; adjust for speed/accuracy

def _extract_text_pdfplumber(pdf_bytes: bytes) -> str:
    """Extract text from a PDF using pdfplumber (non-OCR)."""
    text_parts = []
    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            for page in pdf.pages:
                try:
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(page_text)
                except Exception as e:
                    logger.debug("pdfplumber page extract failed: %s", e)
                    continue
    except Exception as e:
        logger.debug("pdfplumber open failed: %s", e)
        return ""
    return "\n".join(text_parts).strip()


def _ocr_pdf_bytes(pdf_bytes: bytes, page_limit: int = OCR_PAGE_LIMIT, dpi: int = DPI) -> str:
    """Convert PDF to images and run pytesseract OCR. Returns combined text."""
    if not OCR_AVAILABLE:
        logger.warning("OCR requested but pdf2image/pytesseract not available.")
        return ""

    text_parts = []
    try:
        # convert_to_bytes returns a list of PIL.Image
        images = convert_from_bytes(pdf_bytes, dpi=dpi)
    except Exception as e:
        logger.exception("pdf2image convert_from_bytes failed: %s", e)
        return ""

    # optionally limit pages to OCR to avoid very long processing
    pages = images[:page_limit]
    for idx, img in enumerate(pages, start=1):
        try:
            # You can pass configuration options to tesseract here (lang, psm, oem)
            # Example: custom_oem_psm = r'--oem 1 --psm 3'
            ocr_text = pytesseract.image_to_string(img)
            if ocr_text and ocr_text.strip():
                text_parts.append(ocr_text)
        except Exception as e:
            logger.debug("pytesseract failed on page %d: %s", idx, e)
            continue
    return "\n".join(text_parts).strip()


def pdf_to_text_bytes(pdf_bytes: bytes,
                      use_ocr_fallback: bool = True,
                      min_text_len: int = MIN_TEXT_LENGTH_FOR_NO_OCR,
                      ocr_page_limit: int = OCR_PAGE_LIMIT,
                      dpi: int = DPI) -> Tuple[str, bool]:
    """
    High-level extractor to be used by API.

    Returns:
        (extracted_text: str, ocr_used: bool)

    Parameters:
    - use_ocr_fallback: whether to attempt OCR when pdfplumber yields little/no text.
    - min_text_len: threshold below which OCR is attempted.
    - ocr_page_limit: max number of pages to OCR (for performance).
    - dpi: resolution for rendered images during OCR.
    """
    # 1) try pdfplumber (fast for digital text PDFs)
    text = _extract_text_pdfplumber(pdf_bytes)
    if text and len(text.strip()) >= min_text_len:
        return text, False

    # 2) If no/low text and OCR allowed, attempt OCR
    if use_ocr_fallback:
        # If dependencies missing, skip gracefully
        if not OCR_AVAILABLE:
            logger.warning("OCR fallback requested but libraries missing; returning raw text (if any).")
            return text or "", False

        # Try OCR but be defensive about huge PDFs
        ocr_text = _ocr_pdf_bytes(pdf_bytes, page_limit=ocr_page_limit, dpi=dpi)
        if ocr_text and len(ocr_text.strip()) > 0:
            # combine original extracted text (if any) + OCR text for completeness
            combined = "\n".join(filter(None, [text, ocr_text])).strip()
            return combined, True

    # 3) Nothing extracted
    return text or "", False
