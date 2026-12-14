from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from PIL import Image

from app.ai import tesseract_engine


class TesseractEngineTests(TestCase):
    def test_explicit_command_takes_precedence_over_path(self):
        with patch.dict("os.environ", {"TESSERACT_CMD": "custom-tesseract"}), patch(
            "app.ai.tesseract_engine.shutil.which", return_value="path-tesseract"
        ):
            self.assertEqual(tesseract_engine._tesseract_command(), "custom-tesseract")

    def test_path_takes_precedence_over_the_windows_default(self):
        with patch.dict("os.environ", {"TESSERACT_CMD": ""}), patch(
            "app.ai.tesseract_engine.shutil.which", return_value="path-tesseract"
        ):
            self.assertEqual(tesseract_engine._tesseract_command(), "path-tesseract")

    def test_extract_image_with_decimal_confidence_and_sentinel_rows(self):
        with TemporaryDirectory() as directory:
            image_path = Path(directory) / "synthetic.png"
            Image.new("RGB", (32, 32), "white").save(image_path)
            with patch(
                "app.ai.tesseract_engine.pytesseract.image_to_data",
                return_value={"conf": [-1, "-1", "80.50", 99.5]},
            ), patch(
                "app.ai.tesseract_engine.pytesseract.image_to_string",
                return_value="Synthetic OCR fixture",
            ):
                text, confidence = tesseract_engine.extract_text(str(image_path))
            self.assertEqual(text, "Synthetic OCR fixture")
            self.assertAlmostEqual(confidence, 0.9)
