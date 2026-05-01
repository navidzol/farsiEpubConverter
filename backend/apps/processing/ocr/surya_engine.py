import logging

import numpy as np
from PIL import Image

from .base import OCREngine, OCRPageResult

logger = logging.getLogger(__name__)


class SuryaEngine(OCREngine):
    """OCR engine using Surya with Persian language support."""

    def __init__(self, langs: list[str] | None = None):
        self._langs = langs or ["fa", "en"]
        self._rec_model = None
        self._rec_processor = None
        self._det_model = None
        self._det_processor = None
        self._initialized = False

        # Verify surya is importable at construction time so callers get
        # an immediate, clear error instead of a surprise at recognition time.
        try:
            import surya  # noqa: F401
        except ImportError:
            raise ImportError(
                "Surya is not installed. Install it with: pip install surya-ocr"
            )

    def _ensure_models(self) -> None:
        """Lazy-load detection and recognition models on first use."""
        if self._initialized:
            return

        try:
            from surya.model.detection.model import (
                load_model as load_det_model,
            )
            from surya.model.detection.processor import (
                load_processor as load_det_processor,
            )
            from surya.model.recognition.model import (
                load_model as load_rec_model,
            )
            from surya.model.recognition.processor import (
                load_processor as load_rec_processor,
            )

            logger.info("Loading Surya models...")
            self._det_model = load_det_model()
            self._det_processor = load_det_processor()
            self._rec_model = load_rec_model()
            self._rec_processor = load_rec_processor()
            self._initialized = True
            logger.info("Surya models loaded successfully")
        except Exception as exc:
            logger.error("Failed to load Surya models: %s", exc)
            raise

    @property
    def name(self) -> str:
        return "surya"

    # ------------------------------------------------------------------
    # Pipeline helpers
    # ------------------------------------------------------------------

    def _run_via_pipeline(self, image: Image.Image) -> OCRPageResult:
        """Try the high-level ``surya.pipeline`` API (newer Surya versions).

        Returns an ``OCRPageResult`` on success or raises an exception so that
        the caller can fall back to the legacy code path.
        """
        from surya.pipeline import run_ocr  # type: ignore[import-untyped]

        results = run_ocr(
            images=[image],
            langs=[self._langs],
            det_model=self._det_model,
            det_processor=self._det_processor,
            rec_model=self._rec_model,
            rec_processor=self._rec_processor,
        )

        if not results:
            return OCRPageResult(
                text="", confidence=0.0, engine_name=self.name
            )

        page_result = results[0]
        return self._parse_surya_page(page_result)

    def _run_via_separate_steps(self, image: Image.Image) -> OCRPageResult:
        """Use separate detection + recognition calls (older Surya versions)."""
        from surya.detection import run_detection  # type: ignore[import-untyped]
        from surya.recognition import run_recognition  # type: ignore[import-untyped]

        # Step 1: detect text lines
        det_results = run_detection(
            images=[image],
            model=self._det_model,
            processor=self._det_processor,
        )

        if not det_results:
            return OCRPageResult(
                text="", confidence=0.0, engine_name=self.name
            )

        # Step 2: recognize text in detected regions
        rec_results = run_recognition(
            images=[image],
            langs=[self._langs],
            model=self._rec_model,
            processor=self._rec_processor,
            bboxes=[det_results[0]],
        )

        if not rec_results:
            return OCRPageResult(
                text="", confidence=0.0, engine_name=self.name
            )

        page_result = rec_results[0]
        return self._parse_surya_page(page_result)

    # ------------------------------------------------------------------
    # Result parsing
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_lines(page_result: object) -> list[dict]:
        """Normalise a Surya page result into a list of line dicts.

        Surya results expose lines either as ``text_lines`` (common) or
        ``lines``.  Each line object may be a dict or a dataclass with
        attributes.  This helper smooths over those differences.
        """
        raw_lines = getattr(page_result, "text_lines", None)
        if raw_lines is None:
            raw_lines = getattr(page_result, "lines", None)
        if raw_lines is None and isinstance(page_result, dict):
            raw_lines = page_result.get("text_lines") or page_result.get("lines")
        if not raw_lines:
            return []

        normalised: list[dict] = []
        for line in raw_lines:
            if isinstance(line, dict):
                normalised.append(line)
            else:
                entry: dict = {}
                entry["text"] = getattr(line, "text", "")
                entry["confidence"] = getattr(line, "confidence", 0.0)
                bbox = getattr(line, "bbox", None)
                if bbox is None:
                    bbox = getattr(line, "polygon", None)
                entry["bbox"] = bbox
                normalised.append(entry)
        return normalised

    def _parse_surya_page(self, page_result: object) -> OCRPageResult:
        """Convert a raw Surya page result into an ``OCRPageResult``."""
        lines = self._extract_lines(page_result)

        if not lines:
            return OCRPageResult(
                text="", confidence=0.0, engine_name=self.name
            )

        texts: list[str] = []
        confidences: list[float] = []
        bbox_data: list[dict] = []

        for line in lines:
            text = str(line.get("text", ""))
            confidence = float(line.get("confidence", 0.0))

            texts.append(text)
            confidences.append(confidence)

            bbox = line.get("bbox")
            entry: dict = {"text": text, "confidence": confidence}

            if bbox is not None:
                try:
                    # bbox can be [x1, y1, x2, y2] or a polygon of points.
                    if (
                        isinstance(bbox, (list, tuple))
                        and len(bbox) == 4
                        and not isinstance(bbox[0], (list, tuple))
                    ):
                        entry["x1"] = float(bbox[0])
                        entry["y1"] = float(bbox[1])
                        entry["x2"] = float(bbox[2])
                        entry["y2"] = float(bbox[3])
                    elif isinstance(bbox, (list, tuple)):
                        xs = [pt[0] for pt in bbox]
                        ys = [pt[1] for pt in bbox]
                        entry["x1"] = float(min(xs))
                        entry["y1"] = float(min(ys))
                        entry["x2"] = float(max(xs))
                        entry["y2"] = float(max(ys))
                        entry["polygon"] = bbox
                except (TypeError, IndexError, ValueError):
                    pass

            bbox_data.append(entry)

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

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def recognize_page(self, image: Image.Image) -> OCRPageResult:
        """Run Surya OCR on a page image.

        Attempts the newer ``surya.pipeline`` API first, then falls back to
        calling detection and recognition separately.  If both paths fail the
        method returns an empty result instead of raising.
        """
        try:
            self._ensure_models()
        except Exception:
            logger.exception("Could not load Surya models")
            return OCRPageResult(
                text="", confidence=0.0, engine_name=self.name
            )

        # Primary path: high-level pipeline (newer Surya versions).
        try:
            return self._run_via_pipeline(image)
        except Exception:
            logger.debug(
                "surya.pipeline not available or failed, "
                "falling back to separate detection + recognition"
            )

        # Fallback path: separate detection then recognition.
        try:
            return self._run_via_separate_steps(image)
        except Exception:
            logger.exception("Surya OCR failed on both code paths")
            return OCRPageResult(
                text="", confidence=0.0, engine_name=self.name
            )
