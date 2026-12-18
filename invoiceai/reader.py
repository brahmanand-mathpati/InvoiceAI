"""Turn an uploaded PDF / JPG / PNG into plain text.

* Digital PDFs: the text is already inside the file, PyMuPDF reads it directly.
* Scans and photos: Tesseract OCR reads the pixels. We first fix the rotation
  (big turns of 90/180/270 degrees with Tesseract's OSD, small tilts with a
  simple deskew search) because OCR accuracy drops fast on tilted pages.

CPU only. No handwriting. English only.
"""
from __future__ import annotations

import io
import os
import shutil
from dataclasses import dataclass, field

import pymupdf as fitz  # PyMuPDF (the "fitz" name is deprecated)
import numpy as np
import pytesseract
from PIL import Image, ImageOps

SUPPORTED = {".pdf", ".jpg", ".jpeg", ".png"}
MAX_PAGES = 5            # invoices are short; protects free-tier CPU/time
OCR_DPI = 200            # good balance of accuracy and speed on CPU
MIN_DIGITAL_CHARS = 40   # fewer characters than this on a page => treat as a scan
POOR_SCAN_CONF = 60.0    # mean OCR confidence below this => "poor scan" flag


class ReadError(Exception):
    """Raised when a file cannot be read at all (corrupt, empty, wrong type)."""


@dataclass
class ReadResult:
    text: str
    method: str                      # "digital", "ocr" or "mixed"
    pages: int
    ocr_confidence: float | None = None   # 0-100, None for digital text
    rotated_pages: int = 0
    warnings: list[str] = field(default_factory=list)


def _find_tesseract() -> str | None:
    """Locate tesseract.exe: PATH first, then the usual Windows install folders."""
    found = shutil.which("tesseract")
    if found:
        return found
    for path in (
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
    ):
        if os.path.exists(path):
            return path
    return None


_TESSERACT = _find_tesseract()
if _TESSERACT:
    pytesseract.pytesseract.tesseract_cmd = _TESSERACT


def tesseract_available() -> bool:
    return _TESSERACT is not None


# --------------------------------------------------------------------------
# Rotation fixing
# --------------------------------------------------------------------------
def _fix_big_rotation(img: Image.Image) -> tuple[Image.Image, bool]:
    """Use Tesseract OSD to detect 90/180/270 degree turns and undo them."""
    try:
        osd = pytesseract.image_to_osd(img, output_type=pytesseract.Output.DICT)
        angle = int(osd.get("rotate", 0))
        conf = float(osd.get("orientation_conf", 0))
    except Exception:
        return img, False  # OSD fails on near-empty pages; just carry on
    if angle and conf >= 1.5:
        # 'rotate' is how many degrees clockwise we must turn to make it upright.
        return img.rotate(-angle, expand=True, fillcolor=255), True
    return img, False


def _deskew_angle(gray: Image.Image, max_angle: float = 6.0) -> float:
    """Estimate a small tilt (degrees) by finding the angle with the sharpest text rows."""
    small = gray.copy()
    small.thumbnail((700, 700))
    arr = np.asarray(small, dtype=np.uint8)
    # Dark pixels = ink. Use a threshold relative to the page, not a fixed one.
    ink = (arr < max(60, int(arr.mean() * 0.75))).astype(np.uint8) * 255
    ink_img = Image.fromarray(ink)

    def score(angle: float) -> float:
        rotated = ink_img.rotate(angle, resample=Image.BILINEAR, fillcolor=0)
        profile = np.asarray(rotated, dtype=np.float32).sum(axis=1)
        return float(np.var(profile))

    coarse = np.arange(-max_angle, max_angle + 0.01, 1.0)
    best = max(coarse, key=score)
    fine = np.arange(best - 0.9, best + 0.91, 0.3)
    return float(max(fine, key=score))


def _deskew(img: Image.Image) -> tuple[Image.Image, bool]:
    angle = _deskew_angle(img)
    if abs(angle) < 0.4:
        return img, False
    return img.rotate(angle, resample=Image.BICUBIC, expand=True, fillcolor=255), True


def prepare_for_ocr(img: Image.Image) -> tuple[Image.Image, bool]:
    """Greyscale, fix EXIF orientation, fix big turns, then fix small tilts."""
    img = ImageOps.exif_transpose(img)
    img = ImageOps.grayscale(img)
    img = ImageOps.autocontrast(img)
    img, turned = _fix_big_rotation(img)
    img, tilted = _deskew(img)
    return img, (turned or tilted)


# --------------------------------------------------------------------------
# OCR
# --------------------------------------------------------------------------
def _ocr(img: Image.Image) -> tuple[str, float]:
    """Run Tesseract; return (text, mean word confidence 0-100)."""
    data = pytesseract.image_to_data(
        img, lang="eng", config="--psm 6", output_type=pytesseract.Output.DICT
    )
    words, confs = [], []
    for word, conf in zip(data["text"], data["conf"]):
        if word.strip():
            words.append(word)
            c = float(conf)
            if c >= 0:
                confs.append(c)
    text = pytesseract.image_to_string(img, lang="eng", config="--psm 6")
    mean_conf = float(np.mean(confs)) if confs else 0.0
    return text, mean_conf


def _ocr_image(img: Image.Image) -> tuple[str, float, bool]:
    prepared, rotated = prepare_for_ocr(img)
    text, conf = _ocr(prepared)
    return text, conf, rotated


# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------
def _ext(filename: str) -> str:
    return os.path.splitext(filename)[1].lower()


def read_document(data: bytes, filename: str) -> ReadResult:
    """Read one uploaded file. Raises ReadError if it cannot be read."""
    ext = _ext(filename)
    if ext not in SUPPORTED:
        raise ReadError(f"Unsupported file type '{ext}'. Use PDF, JPG or PNG.")
    if not data:
        raise ReadError("The file is empty.")

    if ext == ".pdf":
        return _read_pdf(data)
    return _read_image(data)


def _read_pdf(data: bytes) -> ReadResult:
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise ReadError(f"Could not open PDF: {exc}") from exc
    if doc.needs_pass:
        raise ReadError("The PDF is password protected.")
    if doc.page_count == 0:
        raise ReadError("The PDF has no pages.")

    warnings: list[str] = []
    n_pages = min(doc.page_count, MAX_PAGES)
    if doc.page_count > MAX_PAGES:
        warnings.append(f"Only the first {MAX_PAGES} of {doc.page_count} pages were read.")

    texts: list[str] = []
    confs: list[float] = []
    used_digital = used_ocr = False
    rotated_pages = 0

    for i in range(n_pages):
        page = doc[i]
        digital = page.get_text("text").strip()
        if len(digital) >= MIN_DIGITAL_CHARS:
            texts.append(digital)
            used_digital = True
            continue
        # Scanned page: render it to an image and OCR it.
        if not tesseract_available():
            raise ReadError(
                "This looks like a scanned PDF but Tesseract OCR is not installed."
            )
        pix = page.get_pixmap(dpi=OCR_DPI)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        text, conf, rotated = _ocr_image(img)
        texts.append(text)
        confs.append(conf)
        rotated_pages += int(rotated)
        used_ocr = True

    method = "mixed" if (used_digital and used_ocr) else ("ocr" if used_ocr else "digital")
    return ReadResult(
        text="\n\n".join(texts).strip(),
        method=method,
        pages=n_pages,
        ocr_confidence=float(np.mean(confs)) if confs else None,
        rotated_pages=rotated_pages,
        warnings=warnings,
    )


def _read_image(data: bytes) -> ReadResult:
    if not tesseract_available():
        raise ReadError("Tesseract OCR is not installed, so images cannot be read.")
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception as exc:
        raise ReadError(f"Could not open image: {exc}") from exc
    text, conf, rotated = _ocr_image(img)
    return ReadResult(
        text=text.strip(),
        method="ocr",
        pages=1,
        ocr_confidence=conf,
        rotated_pages=int(rotated),
    )


def render_preview(data: bytes, filename: str, max_pages: int = 3, dpi: int = 110) -> list[bytes]:
    """PNG bytes of the first pages, for the review screen's left-hand side."""
    ext = _ext(filename)
    try:
        if ext == ".pdf":
            doc = fitz.open(stream=data, filetype="pdf")
            return [
                doc[i].get_pixmap(dpi=dpi).tobytes("png")
                for i in range(min(doc.page_count, max_pages))
            ]
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return [buf.getvalue()]
    except Exception:
        return []
