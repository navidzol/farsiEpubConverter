import logging
import time
from dataclasses import dataclass, field

from PIL import Image

from .base import OCREngine, OCRPageResult

logger = logging.getLogger(__name__)


@dataclass
class EngineResult:
    engine_name: str
    text: str
    confidence: float
    processing_ms: int
    char_count: int


@dataclass
class BenchmarkResult:
    page_identifier: str
    engine_results: list[EngineResult] = field(default_factory=list)
    reference_text: str = ""
    cer_scores: dict[str, float] = field(default_factory=dict)
    wer_scores: dict[str, float] = field(default_factory=dict)
    recommended_engine: str = ""


def benchmark_engines(
    image: Image.Image,
    engines: list[OCREngine],
    page_id: str = "",
    reference_text: str = "",
) -> BenchmarkResult:
    """
    Run multiple OCR engines on the same image and compare results.

    Args:
        image: PIL Image to process.
        engines: List of OCR engine instances.
        page_id: Identifier for this page.
        reference_text: Ground truth text for CER/WER calculation (optional).

    Returns:
        BenchmarkResult with per-engine results and a recommendation.
    """
    result = BenchmarkResult(page_identifier=page_id, reference_text=reference_text)

    for engine in engines:
        start = time.time()
        try:
            ocr_result = engine.recognize_page(image)
            elapsed_ms = int((time.time() - start) * 1000)

            er = EngineResult(
                engine_name=engine.name,
                text=ocr_result.text,
                confidence=ocr_result.confidence,
                processing_ms=elapsed_ms,
                char_count=len(ocr_result.text),
            )
            result.engine_results.append(er)
            logger.info(
                "Benchmark %s on %s: %d chars, %.1f%% conf, %dms",
                engine.name,
                page_id,
                len(ocr_result.text),
                ocr_result.confidence,
                elapsed_ms,
            )
        except Exception as e:
            logger.error("Benchmark %s failed on %s: %s", engine.name, page_id, e)

    # Compute CER/WER if reference text provided
    if reference_text:
        from apps.processing.quality.metrics import compute_cer, compute_wer

        for er in result.engine_results:
            result.cer_scores[er.engine_name] = compute_cer(reference_text, er.text)
            result.wer_scores[er.engine_name] = compute_wer(reference_text, er.text)

    # Recommend engine based on combined score
    if result.engine_results:

        def score(er: EngineResult) -> float:
            cer = result.cer_scores.get(er.engine_name, 1.0)
            # Weighted: 60% accuracy (inverse CER), 20% confidence, 20% speed
            speed_score = max(0.0, 1.0 - er.processing_ms / 10000.0)
            if reference_text:
                return (
                    0.6 * (1.0 - cer)
                    + 0.2 * (er.confidence / 100.0)
                    + 0.2 * speed_score
                )
            return 0.5 * (er.confidence / 100.0) + 0.5 * speed_score

        best = max(result.engine_results, key=score)
        result.recommended_engine = best.engine_name

    return result


def benchmark_summary(results: list[BenchmarkResult]) -> dict:
    """Aggregate benchmark results across multiple pages.

    Args:
        results: List of BenchmarkResult from individual pages.

    Returns:
        Dict mapping engine name to aggregate statistics.
    """
    engine_stats: dict[str, dict] = {}

    for br in results:
        for er in br.engine_results:
            if er.engine_name not in engine_stats:
                engine_stats[er.engine_name] = {
                    "total_chars": 0,
                    "total_ms": 0,
                    "total_confidence": 0.0,
                    "total_cer": 0.0,
                    "total_wer": 0.0,
                    "count": 0,
                    "cer_count": 0,
                }
            stats = engine_stats[er.engine_name]
            stats["total_chars"] += er.char_count
            stats["total_ms"] += er.processing_ms
            stats["total_confidence"] += er.confidence
            stats["count"] += 1

            if er.engine_name in br.cer_scores:
                stats["total_cer"] += br.cer_scores[er.engine_name]
                stats["total_wer"] += br.wer_scores[er.engine_name]
                stats["cer_count"] += 1

    summary = {}
    for name, stats in engine_stats.items():
        n = stats["count"]
        cer_n = stats["cer_count"]
        summary[name] = {
            "pages_tested": n,
            "avg_confidence": stats["total_confidence"] / n if n else 0,
            "avg_processing_ms": stats["total_ms"] / n if n else 0,
            "total_chars_extracted": stats["total_chars"],
            "avg_cer": stats["total_cer"] / cer_n if cer_n else None,
            "avg_wer": stats["total_wer"] / cer_n if cer_n else None,
        }

    return summary
