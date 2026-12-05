from io import BytesIO

import pymupdf as fitz


def _ocr_page(page):
    """Read a scanned page with Tesseract. Raises if OCR is not installed."""
    import pytesseract
    from PIL import Image

    pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
    image = Image.open(BytesIO(pixmap.tobytes("png")))
    return pytesseract.image_to_string(image).strip()


def extract_pdf(data: bytes, filename: str, *, ocr: bool = True, min_text_chars: int = 25) -> list[dict]:
    """Extract the text of every page.

    Pages with almost no text (scans, diagrams) are sent to OCR when Tesseract is
    installed. Pages that stay empty are skipped; the upload only fails when the
    whole file has no readable text.
    """
    try:
        document = fitz.open(stream=data, filetype="pdf")
    except (fitz.FileDataError, RuntimeError, ValueError) as exc:
        raise ValueError(f"{filename} is not a valid or readable PDF.") from exc

    pages: list[dict] = []
    ocr_available = ocr
    needed_ocr = False

    try:
        if document.needs_pass:
            raise ValueError(f"{filename} is password protected. Remove the password and upload it again.")

        for number, page in enumerate(document, start=1):
            text = (page.get_text("text") or "").strip()

            if len(text) < min_text_chars:
                needed_ocr = True
                if ocr_available:
                    try:
                        recognized = _ocr_page(page)
                        if len(recognized) > len(text):
                            text = recognized
                    except Exception:
                        # Tesseract missing or failed: stop trying for the other pages.
                        ocr_available = False

            if text:
                pages.append({"document_name": filename, "page_number": number, "text": text})
    finally:
        document.close()

    if not pages:
        if needed_ocr and not ocr_available:
            raise ValueError(
                f"{filename} looks like a scanned PDF. Install Tesseract OCR on the server, "
                "or upload a PDF whose text can be selected."
            )
        raise ValueError(f"No readable text was found in {filename}.")
    return pages
