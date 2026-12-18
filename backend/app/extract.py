"""Text extraction from untrusted documents. Output is DATA for user review; it is never executed,
never treated as instructions, and never auto-committed to financial records.
PyMuPDF and Tesseract are imported lazily so the rest of the app works without them."""
import io, re

INJECTION_HINTS = re.compile(r"(ignore (all|previous) instructions|system prompt|you are now)", re.I)


def extract_pdf_text(data: bytes) -> dict:
    try:
        import fitz  # PyMuPDF
    except ImportError as e:
        raise RuntimeError("PyMuPDF not installed (pip install pymupdf)") from e
    pages = []
    with fitz.open(stream=data, filetype="pdf") as doc:
        for p in doc:
            pages.append(p.get_text())
    text = "\n".join(pages)
    return {"method": "pdf_text" if text.strip() else "empty", "text": text, "pages": len(pages),
            "needs_ocr": not text.strip(), "flags": flag_text(text)}


def ocr_image(data: bytes) -> dict:
    try:
        import pytesseract
        from PIL import Image
    except ImportError as e:
        raise RuntimeError("pytesseract/Pillow not installed") from e
    text = pytesseract.image_to_string(Image.open(io.BytesIO(data)))
    return {"method": "ocr", "text": text, "flags": flag_text(text)}


def flag_text(text: str) -> list[str]:
    return ["contains instruction-like text; treated as data only"] if INJECTION_HINTS.search(text) else []


def classify_document(text: str, filename: str = "") -> str:
    t = (text + " " + filename).lower()
    for label, words in (("T5008", ("t5008",)), ("T3", ("t3 ", "statement of trust income")), ("T5", ("t5 ", "statement of investment income")),
                         ("T4", ("t4 ", "statement of remuneration")), ("mortgage_statement", ("mortgage statement", "mortgage renewal")),
                         ("bank_statement", ("account statement", "statement of account", "chequing")),
                         ("brokerage_statement", ("trade confirmation", "account activity", "holdings"))):
        if any(w in t for w in words):
            return label
    return "unclassified"
