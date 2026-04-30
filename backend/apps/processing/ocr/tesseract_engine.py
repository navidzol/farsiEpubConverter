import logging

import pytesseract
from PIL import Image

from .base import OCREngine, OCRPageResult

logger = logging.getLogger(__name__)


class TesseractEngine(OCREngine):
    """OCR engine using Tesseract with Farsi (fas) language support."""

    def __init__(self, lang: str = "fas", config: str = ""):
        self._lang = lang
        self._config = config

    @property
    def name(self) -> str:
        return "tesseract"

    def recognize_page(self, image: Image.Image) -> OCRPageResult:
        """
        Run Tesseract OCR on a single page image.

        Args:
            image: PIL Image of the page.

        Returns:
            OCRPageResult with extracted Farsi text.
        """
        # Extract text
        text = pytesseract.image_to_string(
            image,
            lang=self._lang,
            config=self._config,
        )

        # Extract detailed data for confidence and bounding boxes
        data = pytesseract.image_to_data(
            image,
            lang=self._lang,
            config=self._config,
            output_type=pytesseract.Output.DICT,
        )

        # Calculate average confidence (ignoring -1 values which mean no text)
        confidences = [
            c for c in data.get("conf", []) if isinstance(c, (int, float)) and c >= 0
        ]
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0

        # Build bounding box data
        bbox_data = []
        num_entries = len(data.get("text", []))
        for i in range(num_entries):
            word = data["text"][i].strip()
            if word:
                bbox_data.append(
                    {
                        "text": word,
                        "left": data["left"][i],
                        "top": data["top"][i],
                        "width": data["width"][i],
                        "height": data["height"][i],
                        "conf": data["conf"][i],
                        "block_num": data["block_num"][i],
                        "line_num": data["line_num"][i],
                    }
                )

        logger.info(
            "Tesseract OCR: extracted %d chars, avg confidence=%.1f%%",
            len(text),
            avg_confidence,
        )

        return OCRPageResult(
            text=text.strip(),
            confidence=avg_confidence,
            engine_name=self.name,
            bbox_data=bbox_data,
        )
