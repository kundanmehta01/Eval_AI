"""
OCR Service
===========
Extracts text from PDFs and images, including handwritten content.

Priority chain:
  1. Embedded text  (PyMuPDF – instant, perfect)
  2. Gemini Vision  (Google Gemini 2.5 Flash – excellent handwriting)
  3. EasyOCR        (local fallback – mediocre on handwriting but always available)

Set GOOGLE_API_KEY in your .env to enable Gemini Vision.
"""
import logging
from pathlib import Path

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# ── Lazy-loaded EasyOCR reader (fallback) ────────────────────────
_ocr_reader = None


def _get_ocr_reader():
    global _ocr_reader
    if _ocr_reader is None:
        try:
            import easyocr
            logger.info("Loading EasyOCR model (fallback mode)...")
            _ocr_reader = easyocr.Reader(["en"], gpu=False)
            logger.info("EasyOCR model loaded.")
        except ImportError:
            logger.warning("EasyOCR not installed – local OCR fallback unavailable.")
    return _ocr_reader


# ── Gemini Vision OCR ─────────────────────────────────────────────

def _gemini_ocr_images(images_pil: list) -> str | None:
    """
    Send page images to Gemini and transcribe handwritten text.
    Uses the google.genai SDK. Tries models in order of preference.
    Returns transcription string or None on failure.
    """
    # Read from pydantic Settings (which loads .env) — NOT os.getenv()
    api_key = get_settings().google_api_key.strip()
    if not api_key or api_key == "your-google-api-key-here":
        logger.info("GOOGLE_API_KEY not configured – skipping Gemini Vision OCR.")
        return None

    try:
        from google import genai
        from google.genai import types
        import io

        client = genai.Client(api_key=api_key)

        prompt = (
            "You are an expert transcription assistant. "
            "The image(s) below are pages from a handwritten student exam answer script. "
            "Transcribe ALL handwritten text exactly as written, preserving line breaks. "
            "Do NOT add commentary, corrections, or explanations — output only the raw transcribed text. "
            "If a word is ambiguous, make your best guess."
        )

        # Build content: [prompt_text_part, image_part1, image_part2, ...]
        content_parts = [types.Part.from_text(text=prompt)]
        for img in images_pil:
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            content_parts.append(
                types.Part.from_bytes(data=buf.getvalue(), mime_type="image/png")
            )

        # Try models in order of preference.
        # gemini-2.5-flash: confirmed available on this API key, excellent quality
        # gemini-2.5-flash-lite / gemini-flash-latest: lightweight alternatives
        # gemini-2.0-flash: fallback (may have quota limits on some keys)
        for model_name in (
            "gemini-2.5-flash",
            "gemini-2.5-flash-lite",
            "gemini-flash-latest",
            "gemini-2.0-flash",
        ):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=content_parts,
                )
                text = response.text.strip() if response.text else ""
                logger.info(
                    f"Gemini Vision OCR succeeded [{model_name}]: {len(text)} chars. "
                    f"Preview: {text[:150]!r}"
                )
                return text if len(text) > 5 else None
            except Exception as model_err:
                logger.warning(f"Model {model_name} failed: {model_err}. Trying next...")
                continue

        logger.error("All Gemini models exhausted – no quota available.")
        return None

    except Exception as e:
        logger.error(f"Gemini Vision OCR FAILED (falling back to EasyOCR): {e}", exc_info=True)
        return None


# ── EasyOCR fallback with preprocessing ──────────────────────────

def _preprocess_for_handwriting(img):
    """
    Preprocess image for better EasyOCR handwriting accuracy:
    grayscale → contrast boost → sharpen → adaptive threshold → denoise
    """
    import numpy as np
    from PIL import Image, ImageFilter, ImageEnhance

    if isinstance(img, np.ndarray):
        img = Image.fromarray(img)

    # 1. Grayscale
    gray = img.convert("L")

    # 2. Boost contrast
    gray = ImageEnhance.Contrast(gray).enhance(2.5)

    # 3. Sharpen twice
    gray = gray.filter(ImageFilter.SHARPEN).filter(ImageFilter.SHARPEN)

    # 4. Adaptive local-mean threshold
    arr = np.array(gray, dtype=np.float32)
    blurred = np.array(gray.filter(ImageFilter.GaussianBlur(radius=15)), dtype=np.float32)
    binary = np.where(arr < blurred - 8, 0, 255).astype(np.uint8)

    # 5. Median denoise
    result = Image.fromarray(binary, mode="L").filter(ImageFilter.MedianFilter(size=3))

    return np.array(result.convert("RGB"))


def _easyocr_images(images_pil: list) -> str:
    """Run EasyOCR on a list of PIL images with handwriting preprocessing."""
    reader = _get_ocr_reader()
    if reader is None:
        return ""

    import numpy as np
    all_text = []
    for img in images_pil:
        processed = _preprocess_for_handwriting(img)
        results = reader.readtext(
            processed,
            detail=0,
            paragraph=True,
            contrast_ths=0.25,
            adjust_contrast=0.7,
            text_threshold=0.4,
            low_text=0.3,
            width_ths=1.5,
            height_ths=1.0,
        )
        all_text.extend(results)

    return "\n".join(all_text).strip()


# ── PDF page → PIL image ──────────────────────────────────────────

def _pdf_to_images(file_path: str, scale: float = 3.0) -> list:
    """Render each PDF page to a PIL Image at `scale` × resolution."""
    import fitz
    from PIL import Image

    doc = fitz.open(file_path)
    images = []
    mat = fitz.Matrix(scale, scale)
    for page in doc:
        pix = page.get_pixmap(matrix=mat)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        images.append(img)
    doc.close()
    return images


# ── Main extraction functions ─────────────────────────────────────

def extract_text_from_pdf(file_path: str) -> dict:
    """
    Extract text from a PDF using the best available method.

    Strategy:
      1. Try PyMuPDF embedded text extraction (instant).
      2. If scanned/handwritten → try Gemini Vision.
      3. If Gemini unavailable → try EasyOCR with preprocessing.
      4. If all fail → return needs_ocr=True with clear message.
    """
    try:
        import fitz
    except ImportError:
        return {"text": None, "needs_ocr": False, "page_count": 0,
                "message": "PyMuPDF not installed."}

    try:
        doc = fitz.open(file_path)
        page_count = doc.page_count
        full_text = ""
        for page in doc:
            full_text += page.get_text("text")
        doc.close()

        cleaned = full_text.strip()
        # Heuristic: < 50 chars/page → likely scanned/handwritten
        is_scanned = len(cleaned) < (page_count * 50)

        if not is_scanned and cleaned:
            return {
                "text": cleaned,
                "needs_ocr": False,
                "page_count": page_count,
                "message": f"Extracted embedded text from {page_count} page(s).",
            }

        # ── Scanned / handwritten path ────────────────────────────
        logger.info(f"Scanned PDF detected ({file_path}). Rendering pages for OCR...")
        images = _pdf_to_images(file_path, scale=3.0)

        # Try Gemini first (best for handwriting)
        text = _gemini_ocr_images(images)
        method = "Gemini Vision"

        # Fallback to EasyOCR
        if not text or len(text.strip()) < 10:
            logger.info("Gemini Vision unavailable/insufficient – falling back to EasyOCR.")
            text = _easyocr_images(images)
            method = "EasyOCR"

        if text and len(text.strip()) > 10:
            return {
                "text": text.strip(),
                "needs_ocr": False,
                "page_count": page_count,
                "message": f"Handwriting extracted via {method} from {page_count} page(s).",
            }

        return {
            "text": None,
            "needs_ocr": True,
            "page_count": page_count,
            "message": (
                "Could not extract readable text from this PDF. "
                "For best results: set GOOGLE_API_KEY in backend/.env to enable "
                "Gemini Vision (excellent handwriting support), "
                "or paste the answer text manually."
            ),
        }

    except Exception as e:
        logger.exception(f"PDF extraction failed for {file_path}: {e}")
        return {"text": None, "needs_ocr": False, "page_count": 0,
                "message": f"PDF extraction error: {str(e)}"}


def extract_text_from_file(file_path: str) -> dict:
    """Unified entry point. Handles .pdf, .txt, .md, and image files."""
    path = Path(file_path)
    ext = path.suffix.lower()

    if ext == ".pdf":
        return extract_text_from_pdf(file_path)

    if ext in {".txt", ".md"}:
        try:
            text = path.read_text(encoding="utf-8")
            return {"text": text.strip(), "needs_ocr": False, "page_count": 1,
                    "message": "Text file read successfully."}
        except Exception as e:
            return {"text": None, "needs_ocr": False, "page_count": 0,
                    "message": f"Text file read error: {str(e)}"}

    if ext in {".png", ".jpg", ".jpeg", ".tiff", ".bmp"}:
        try:
            from PIL import Image
            img = Image.open(file_path).convert("RGB")

            # Try Gemini first
            text = _gemini_ocr_images([img])
            method = "Gemini Vision"

            if not text or len(text.strip()) < 5:
                text = _easyocr_images([img])
                method = "EasyOCR"

            if text and len(text.strip()) > 5:
                return {"text": text.strip(), "needs_ocr": False, "page_count": 1,
                        "message": f"OCR extracted text via {method}."}
            return {"text": None, "needs_ocr": True, "page_count": 1,
                    "message": "OCR could not extract readable text from this image."}
        except Exception as e:
            return {"text": None, "needs_ocr": True, "page_count": 1,
                    "message": f"Image OCR error: {str(e)}"}

    return {"text": None, "needs_ocr": False, "page_count": 0,
            "message": f"Unsupported file type: {ext}"}
