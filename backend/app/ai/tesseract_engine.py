import os
import shutil
import sys
from pathlib import Path

from PIL import Image
import pytesseract

def _tesseract_command() -> str:
    configured = os.environ.get("TESSERACT_CMD", "").strip()
    if configured:
        return configured
    executable = shutil.which("tesseract")
    if executable:
        return executable
    windows_default = Path("C:/Program Files/Tesseract-OCR/tesseract.exe")
    if sys.platform == "win32" and windows_default.is_file():
        return str(windows_default)
    return "tesseract"


pytesseract.pytesseract.tesseract_cmd = _tesseract_command()


def extract_text(file_path: str) -> tuple[str, float]:
    """
    Extract text from an image using Tesseract OCR.

    Returns:
        (text, confidence)
    """

    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    with Image.open(path) as image:
        data = pytesseract.image_to_data(
            image, output_type=pytesseract.Output.DICT
        )
        text = pytesseract.image_to_string(image)

    confidences = [float(value) for value in data["conf"]]
    confidences = [value for value in confidences if 0 <= value <= 100]
    confidence = sum(confidences) / len(confidences) / 100 if confidences else 0.0
    return text, confidence
