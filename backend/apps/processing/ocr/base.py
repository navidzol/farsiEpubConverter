from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from PIL import Image


@dataclass
class OCRPageResult:
    """Result of OCR processing for a single page."""

    text: str
    confidence: float
    engine_name: str
    bbox_data: list[dict[str, Any]] = field(default_factory=list)


class OCREngine(ABC):
    """Abstract base class for OCR engines."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Return the name of this OCR engine."""
        ...

    @abstractmethod
    def recognize_page(self, image: Image.Image) -> OCRPageResult:
        """
        Run OCR on a single page image.

        Args:
            image: PIL Image of the page to process.

        Returns:
            OCRPageResult with extracted text, confidence, and bounding boxes.
        """
        ...
