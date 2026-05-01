import logging

import numpy as np
from PIL import Image

from .base import OCREngine, OCRPageResult

logger = logging.getLogger(__name__)


class PaddleOCREngine(OCREngine):
    """OCR engine using PaddleOCR with Persian/Arabic support."""

    def __init__(self, lang: str = "fa"):
        try:
            from paddleocr import PaddleOCR
        except ImportError:
            raise ImportError(
                "PaddleOCR is not installed. Install it with: "
                "pip install paddlepaddle paddleocr"
            )

        self._lang = lang
        # Try initializing with the requested language; fall back to 'ar'
        # since Arabic shares the same script as Farsi and is always available.
        try:
            self._ocr = PaddleOCR(use_angle_cls=True, lang=lang, show_log=False)
        except Exception:
            logger.warning(
                "PaddleOCR lang='%s' not available, falling back to 'ar'", lang
            )
            self._lang = "ar"
            self._ocr = PaddleOCR(use_angle_cls=True, lang="ar", show_log=False)

    @property
    def name(self) -> str:
        return "paddleocr"

    def recognize_page(self, image: Image.Image) -> OCRPageResult:
        """Run PaddleOCR on a single page image.

        PaddleOCR returns results in the format::

            [
                [  # page
                    [bbox_polygon, (text, confidence)],
                    ...
                ]
            ]

        where ``bbox_polygon`` is a list of four ``[x, y]`` corner points.
        """
        img_array = np.array(image)

        try:
            result = self._ocr.ocr(img_array, cls=True)
        except Exception:
            logger.exception("PaddleOCR recognition failed")
            return OCRPageResult(
                text="", confidence=0.0, engine_name=self.name
            )

        # PaddleOCR can return None or an empty list when nothing is detected.
        if not result:
            return OCRPageResult(
                text="", confidence=0.0, engine_name=self.name
            )

        # result is a list of pages; we process only the first page.
        page_lines = result[0]
        if not page_lines:
            return OCRPageResult(
                text="", confidence=0.0, engine_name=self.name
            )

        texts: list[str] = []
        confidences: list[float] = []
        bbox_data: list[dict] = []

        for line in page_lines:
            if not line or len(line) < 2:
                continue

            bbox_polygon = line[0]
            text_conf = line[1]

            # text_conf is (text, confidence)
            if not text_conf or not isinstance(text_conf, (list, tuple)):
                continue

            text = str(text_conf[0])
            confidence = float(text_conf[1])

            texts.append(text)
            confidences.append(confidence)

            # Convert 4-point polygon [[x1,y1],[x2,y2],[x3,y3],[x4,y4]]
            # to a bounding rectangle (x1, y1, x2, y2) using min/max.
            try:
                xs = [pt[0] for pt in bbox_polygon]
                ys = [pt[1] for pt in bbox_polygon]
                bbox_data.append(
                    {
                        "text": text,
                        "confidence": confidence,
                        "x1": min(xs),
                        "y1": min(ys),
                        "x2": max(xs),
                        "y2": max(ys),
                        "polygon": bbox_polygon,
                    }
                )
            except (TypeError, IndexError):
                bbox_data.append(
                    {
                        "text": text,
                        "confidence": confidence,
                    }
                )

        full_text = "\n".join(texts)
        avg_confidence = (
            sum(confidences) / len(confidences) if confidences else 0.0
        )

        return OCRPageResult(
            text=full_text,
            confidence=avg_confidence,
            engine_name=self.name,
            bbox_data=bbox_data,
        )
