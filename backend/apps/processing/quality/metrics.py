import logging
import re
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

# Unicode ranges for Persian/Arabic characters
_PERSIAN_PATTERN = re.compile(
    "[\u0600-\u06ff\u0750-\u077f\ufb50-\ufdfb\ufe70-\ufeff]"
)

# Characters considered garbage (control chars, replacement char, etc.)
_GARBAGE_PATTERN = re.compile(
    "[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\ufffd\ufffe\uffff]"
)


@dataclass
class PageQualityReport:
    page_number: int
    char_count: int
    word_count: int
    persian_char_ratio: float
    avg_confidence: float
    low_confidence_words: int
    total_words: int
    garbage_ratio: float  # ratio of non-printable/garbage characters
    empty: bool
    quality_grade: str  # "good", "fair", "poor", "empty"


@dataclass
class JobQualityReport:
    total_pages: int
    processed_pages: int
    failed_pages: int
    avg_confidence: float
    total_chars: int
    total_words: int
    avg_persian_ratio: float
    pages_good: int
    pages_fair: int
    pages_poor: int
    pages_empty: int
    processing_time_ms: int
    page_reports: list[PageQualityReport] = field(default_factory=list)


def compute_page_quality(
    page_number: int,
    text: str,
    confidence: float,
    bbox_data: list[dict] | None = None,
) -> PageQualityReport:
    """Compute quality metrics for a single page."""
    if not text or not text.strip():
        return PageQualityReport(
            page_number=page_number,
            char_count=0,
            word_count=0,
            persian_char_ratio=0.0,
            avg_confidence=confidence,
            low_confidence_words=0,
            total_words=0,
            garbage_ratio=0.0,
            empty=True,
            quality_grade="empty",
        )

    char_count = len(text)
    words = text.split()
    word_count = len(words)

    # Persian character ratio
    persian_chars = len(_PERSIAN_PATTERN.findall(text))
    persian_ratio = persian_chars / char_count if char_count > 0 else 0.0

    # Garbage character ratio
    garbage_chars = len(_GARBAGE_PATTERN.findall(text))
    garbage_ratio = garbage_chars / char_count if char_count > 0 else 0.0

    # Count low-confidence words from bbox data
    low_confidence_words = 0
    total_words_bbox = 0
    if bbox_data:
        for word_info in bbox_data:
            conf = word_info.get("conf", 0)
            if conf > 0:  # -1 means no confidence data
                total_words_bbox += 1
                if conf < 60:
                    low_confidence_words += 1
    else:
        total_words_bbox = word_count

    # Quality grading
    if char_count == 0:
        grade = "empty"
    elif confidence >= 80 and persian_ratio >= 0.5 and garbage_ratio < 0.05:
        grade = "good"
    elif confidence >= 50 and persian_ratio >= 0.3 and garbage_ratio < 0.15:
        grade = "fair"
    else:
        grade = "poor"

    return PageQualityReport(
        page_number=page_number,
        char_count=char_count,
        word_count=word_count,
        persian_char_ratio=persian_ratio,
        avg_confidence=confidence,
        low_confidence_words=low_confidence_words,
        total_words=total_words_bbox,
        garbage_ratio=garbage_ratio,
        empty=False,
        quality_grade=grade,
    )


def compute_job_quality(
    page_results: list[dict],
    total_pages: int = 0,
    failed_pages: int = 0,
    processing_time_ms: int = 0,
) -> JobQualityReport:
    """
    Compute aggregate quality metrics for an entire job.

    Args:
        page_results: List of dicts with keys: page_number, text, confidence,
                      bbox_data (optional).
        total_pages: Total number of pages in the document.
        failed_pages: Number of pages that failed processing.
        processing_time_ms: Total processing time in milliseconds.

    Returns:
        JobQualityReport with per-page and aggregate metrics.
    """
    page_reports = []
    for pr in page_results:
        report = compute_page_quality(
            page_number=pr.get("page_number", 0),
            text=pr.get("text", ""),
            confidence=pr.get("confidence", 0.0),
            bbox_data=pr.get("bbox_data"),
        )
        page_reports.append(report)

    processed_pages = len(page_reports)
    if total_pages == 0:
        total_pages = processed_pages + failed_pages

    # Aggregate stats
    total_chars = sum(r.char_count for r in page_reports)
    total_words = sum(r.word_count for r in page_reports)

    non_empty = [r for r in page_reports if not r.empty]
    avg_confidence = (
        sum(r.avg_confidence for r in non_empty) / len(non_empty)
        if non_empty
        else 0.0
    )
    avg_persian_ratio = (
        sum(r.persian_char_ratio for r in non_empty) / len(non_empty)
        if non_empty
        else 0.0
    )

    pages_good = sum(1 for r in page_reports if r.quality_grade == "good")
    pages_fair = sum(1 for r in page_reports if r.quality_grade == "fair")
    pages_poor = sum(1 for r in page_reports if r.quality_grade == "poor")
    pages_empty = sum(1 for r in page_reports if r.quality_grade == "empty")

    return JobQualityReport(
        total_pages=total_pages,
        processed_pages=processed_pages,
        failed_pages=failed_pages,
        avg_confidence=avg_confidence,
        total_chars=total_chars,
        total_words=total_words,
        avg_persian_ratio=avg_persian_ratio,
        pages_good=pages_good,
        pages_fair=pages_fair,
        pages_poor=pages_poor,
        pages_empty=pages_empty,
        processing_time_ms=processing_time_ms,
        page_reports=page_reports,
    )


def compute_cer(reference: str, hypothesis: str) -> float:
    """Character Error Rate using Levenshtein distance.

    CER = edit_distance(ref, hyp) / len(ref)

    Returns a float >= 0. A value of 0 means perfect match.
    Values > 1.0 are possible if hypothesis is much longer than reference.
    """
    if not reference:
        return 0.0 if not hypothesis else 1.0

    distance = _levenshtein_distance(list(reference), list(hypothesis))
    return distance / len(reference)


def compute_wer(reference: str, hypothesis: str) -> float:
    """Word Error Rate using Levenshtein distance on words.

    WER = edit_distance(ref_words, hyp_words) / len(ref_words)
    """
    ref_words = reference.split()
    hyp_words = hypothesis.split()

    if not ref_words:
        return 0.0 if not hyp_words else 1.0

    distance = _levenshtein_distance(ref_words, hyp_words)
    return distance / len(ref_words)


def _levenshtein_distance(s1: list, s2: list) -> int:
    """Compute Levenshtein edit distance between two sequences.

    Standard dynamic programming implementation with O(min(m,n)) space.
    """
    # Ensure s1 is the shorter sequence for space optimization
    if len(s1) > len(s2):
        s1, s2 = s2, s1

    m = len(s1)
    n = len(s2)

    if m == 0:
        return n

    # Only need two rows: previous and current
    prev_row = list(range(m + 1))
    curr_row = [0] * (m + 1)

    for j in range(1, n + 1):
        curr_row[0] = j
        for i in range(1, m + 1):
            if s1[i - 1] == s2[j - 1]:
                cost = 0
            else:
                cost = 1
            curr_row[i] = min(
                curr_row[i - 1] + 1,       # insertion
                prev_row[i] + 1,            # deletion
                prev_row[i - 1] + cost,     # substitution
            )
        prev_row, curr_row = curr_row, prev_row

    return prev_row[m]
