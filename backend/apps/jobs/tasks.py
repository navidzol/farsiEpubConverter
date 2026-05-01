import io
import json
import logging
import time
import traceback

import fitz  # PyMuPDF
import numpy as np
from PIL import Image

from celery import shared_task
from django.utils import timezone

logger = logging.getLogger(__name__)

DPI = 300


def _download_file_bytes(storage_key):
    """Download file from S3/MinIO into memory."""
    from apps.files.storage import get_s3_client
    from django.conf import settings

    client = get_s3_client()
    response = client.get_object(
        Bucket=settings.S3_BUCKET_NAME,
        Key=storage_key,
    )
    return response["Body"].read()


def _render_pdf_page(pdf_bytes, page_number, dpi=DPI):
    """Render a single PDF page to a PIL Image."""
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    page = doc[page_number - 1]  # 0-indexed
    mat = fitz.Matrix(dpi / 72, dpi / 72)
    pix = page.get_pixmap(matrix=mat)
    img = Image.open(io.BytesIO(pix.tobytes("png")))
    doc.close()
    return img


def _extract_pdf_text(pdf_bytes, page_number):
    """Try to extract embedded text from a PDF page."""
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    page = doc[page_number - 1]
    text = page.get_text("text")
    doc.close()
    return text.strip()


def _has_meaningful_text(text):
    """Check if extracted text is meaningful (not garbage)."""
    if not text or len(text) < 10:
        return False
    # Check Persian character ratio
    persian_chars = sum(1 for c in text if "\u0600" <= c <= "\u06FF" or "\uFB50" <= c <= "\uFDFF" or "\uFE70" <= c <= "\uFEFF")
    alpha_chars = sum(1 for c in text if c.isalpha())
    if alpha_chars == 0:
        return False
    return persian_chars / alpha_chars > 0.3 or len(text) > 50


def _get_ocr_engine(quality_mode: str):
    """Get the appropriate OCR engine based on quality mode."""
    from apps.processing.ocr.tesseract_engine import TesseractEngine

    if quality_mode == "best":
        # Try PaddleOCR first, fall back to Tesseract
        try:
            from apps.processing.ocr.paddle_engine import PaddleOCREngine
            return PaddleOCREngine()
        except Exception as e:
            logger.warning("PaddleOCR unavailable, falling back to Tesseract: %s", e)
            return TesseractEngine()
    elif quality_mode == "balanced":
        # Try PaddleOCR, fall back to Tesseract
        try:
            from apps.processing.ocr.paddle_engine import PaddleOCREngine
            return PaddleOCREngine()
        except Exception:
            return TesseractEngine()
    else:
        # "fast" mode — Tesseract is fastest
        return TesseractEngine()


def _serialize_layout(layout):
    """Convert PageLayout dataclass to JSON-serializable dict."""
    return {
        "page_number": layout.page_number,
        "blocks": [
            {
                "type": block.type,
                "text": block.text,
                "bbox": list(block.bbox),
                "confidence": block.confidence,
                "reading_order": block.reading_order,
                "font_size_estimate": block.font_size_estimate,
            }
            for block in layout.blocks
        ],
    }


@shared_task(bind=True, max_retries=2, default_retry_delay=60)
def process_document(self, job_id: str):
    """
    Main Celery task that orchestrates the full document processing pipeline.

    Steps:
      1. Intake — validate file, detect pages
      2. Preprocessing — OpenCV deskew, denoise, contrast enhancement
      3. OCR — extract text (embedded or via OCR engine) per page
      4. Normalization — normalize Persian text
      5. Layout analysis — reconstruct reading order and block types
      6. LLM cleanup — clean low-confidence pages (if provider configured)
      7. Quality grading — compute per-page quality metrics
      8. Export — generate EPUB
    """
    from apps.jobs.models import Job, PageResult
    from apps.processing.intake import validate_file
    from apps.processing.persian.normalization import normalize_persian
    from apps.processing.preprocess.pipeline import preprocess_page
    from apps.processing.layout.analyzer import analyze_layout
    from apps.processing.quality.metrics import compute_page_quality
    from apps.processing.export.epub import generate_epub

    try:
        job = Job.objects.get(id=job_id)
    except Job.DoesNotExist:
        logger.error("Job %s not found", job_id)
        return

    job.status = "processing"
    job.started_at = timezone.now()
    job.current_stage = "intake"
    job.progress_percent = 0
    job.save()

    try:
        # ---- Step 1: Intake ----
        logger.info("Job %s: starting intake for %s", job_id, job.file.original_filename)
        metadata = validate_file(job.file.storage_key)

        page_count = metadata.get("page_count", 1)
        is_pdf = job.file.source_type == "pdf"
        job.file.page_count = page_count
        job.file.save()

        for page_num in range(1, page_count + 1):
            PageResult.objects.create(job=job, page_number=page_num)

        job.progress_percent = 5
        job.current_stage = "preprocessing"
        job.save()

        # Download file once
        logger.info("Job %s: downloading file from storage", job_id)
        file_bytes = _download_file_bytes(job.file.storage_key)

        # Get OCR engine based on quality mode
        engine = _get_ocr_engine(job.quality_mode)
        logger.info("Job %s: using OCR engine: %s (quality_mode=%s)", job_id, engine.name, job.quality_mode)

        # ---- Step 2 & 3: Preprocess + OCR per page ----
        preprocess_profile = job.preprocess_profile or "auto"
        logger.info("Job %s: starting preprocessing + OCR (%d pages, profile=%s)", job_id, page_count, preprocess_profile)

        for page_result in job.pages.all().order_by("page_number"):
            page_result.status = "processing"
            page_result.save()
            start_ms = int(time.time() * 1000)

            try:
                text = ""
                bbox_data = []
                confidence = 0.0
                engine_used = ""

                if is_pdf:
                    # Try embedded text first (searchable PDF fast path)
                    embedded_text = _extract_pdf_text(file_bytes, page_result.page_number)
                    if _has_meaningful_text(embedded_text):
                        text = embedded_text
                        engine_used = "embedded"
                        confidence = 99.0
                        logger.info(
                            "Job %s: page %d used embedded text (%d chars)",
                            job_id, page_result.page_number, len(text),
                        )
                    else:
                        # Render page to image
                        logger.info("Job %s: page %d rendering for OCR", job_id, page_result.page_number)
                        page_image = _render_pdf_page(file_bytes, page_result.page_number)

                        # Apply preprocessing
                        try:
                            page_image = preprocess_page(page_image, profile=preprocess_profile)
                            logger.debug("Job %s: page %d preprocessed (profile=%s)", job_id, page_result.page_number, preprocess_profile)
                        except Exception as preprocess_err:
                            logger.warning("Job %s: page %d preprocessing failed, using raw image: %s", job_id, page_result.page_number, preprocess_err)

                        # OCR
                        result = engine.recognize_page(page_image)
                        text = result.text
                        confidence = result.confidence
                        engine_used = result.engine_name
                        bbox_data = result.bbox_data
                        logger.info(
                            "Job %s: page %d OCR done (%d chars, %.1f%% conf, engine=%s)",
                            job_id, page_result.page_number, len(text), confidence, engine_used,
                        )
                else:
                    # Image file — single page OCR
                    page_image = Image.open(io.BytesIO(file_bytes))

                    # Apply preprocessing
                    try:
                        page_image = preprocess_page(page_image, profile=preprocess_profile)
                        logger.debug("Job %s: image preprocessed (profile=%s)", job_id, preprocess_profile)
                    except Exception as preprocess_err:
                        logger.warning("Job %s: image preprocessing failed, using raw: %s", job_id, preprocess_err)

                    result = engine.recognize_page(page_image)
                    text = result.text
                    confidence = result.confidence
                    engine_used = result.engine_name
                    bbox_data = result.bbox_data
                    logger.info(
                        "Job %s: image OCR done (%d chars, %.1f%% conf, engine=%s)",
                        job_id, len(text), confidence, engine_used,
                    )

                page_result.raw_text = text
                page_result.confidence = confidence
                page_result.engine_used = engine_used
                page_result.status = "succeeded"
                page_result.processing_ms = int(time.time() * 1000) - start_ms

                # ---- Step 5: Layout analysis (per page, inline) ----
                if bbox_data and engine_used != "embedded":
                    try:
                        if is_pdf:
                            # Get page dimensions from PDF
                            doc = fitz.open(stream=file_bytes, filetype="pdf")
                            pdf_page = doc[page_result.page_number - 1]
                            pw = int(pdf_page.rect.width * DPI / 72)
                            ph = int(pdf_page.rect.height * DPI / 72)
                            doc.close()
                        else:
                            img_for_size = Image.open(io.BytesIO(file_bytes))
                            pw, ph = img_for_size.size

                        layout = analyze_layout(bbox_data, pw, ph, page_result.page_number)
                        page_result.layout_data = _serialize_layout(layout)
                        logger.debug("Job %s: page %d layout: %d blocks", job_id, page_result.page_number, len(layout.blocks))
                    except Exception as layout_err:
                        logger.warning("Job %s: page %d layout analysis failed: %s", job_id, page_result.page_number, layout_err)

            except Exception as page_err:
                logger.error(
                    "Job %s: OCR failed on page %d: %s",
                    job_id, page_result.page_number, page_err,
                )
                page_result.status = "failed"
                page_result.processing_ms = int(time.time() * 1000) - start_ms

            page_result.save()

            progress = 5 + int(50 * page_result.page_number / page_count)
            job.progress_percent = min(progress, 55)
            job.current_stage = "ocr"
            job.save()

        # ---- Step 4: Normalization ----
        logger.info("Job %s: starting normalization", job_id)
        job.current_stage = "normalization"
        job.progress_percent = 60
        job.save()

        for page_result in job.pages.filter(status="succeeded"):
            if page_result.raw_text:
                page_result.normalized_text = normalize_persian(page_result.raw_text)
                page_result.save(update_fields=["normalized_text"])

        # ---- Step 6: LLM Cleanup (if provider configured) ----
        llm_provider = job.llm_provider
        if llm_provider:
            logger.info("Job %s: starting LLM cleanup (provider=%s)", job_id, llm_provider)
            job.current_stage = "llm_cleanup"
            job.progress_percent = 65
            job.save()

            from apps.processing.cleanup.llm_cleanup import cleanup_page_blocks, should_cleanup

            succeeded_pages = list(job.pages.filter(status="succeeded").order_by("page_number"))
            for i, page_result in enumerate(succeeded_pages):
                page_confidence = page_result.confidence or 0.0
                source_text = page_result.normalized_text or page_result.raw_text or ""

                if source_text and should_cleanup(page_confidence):
                    try:
                        cleaned = cleanup_page_blocks(source_text, provider=llm_provider)
                        page_result.cleaned_text = cleaned
                        page_result.save(update_fields=["cleaned_text"])
                        logger.info(
                            "Job %s: page %d LLM cleaned (%d→%d chars)",
                            job_id, page_result.page_number, len(source_text), len(cleaned),
                        )
                    except Exception as llm_err:
                        logger.warning(
                            "Job %s: page %d LLM cleanup failed: %s",
                            job_id, page_result.page_number, llm_err,
                        )
                        # Fall back to normalized text
                        page_result.cleaned_text = source_text
                        page_result.save(update_fields=["cleaned_text"])
                else:
                    # No cleanup needed — use normalized text as cleaned
                    page_result.cleaned_text = source_text
                    page_result.save(update_fields=["cleaned_text"])

                progress = 65 + int(10 * (i + 1) / len(succeeded_pages))
                job.progress_percent = min(progress, 75)
                job.save()
        else:
            # No LLM cleanup — copy normalized to cleaned
            for page_result in job.pages.filter(status="succeeded"):
                source_text = page_result.normalized_text or page_result.raw_text or ""
                page_result.cleaned_text = source_text
                page_result.save(update_fields=["cleaned_text"])

        job.progress_percent = 75
        job.save()

        # ---- Step 7: Quality grading ----
        logger.info("Job %s: computing quality grades", job_id)
        job.current_stage = "quality"
        job.save()

        for page_result in job.pages.filter(status="succeeded"):
            text_for_quality = page_result.cleaned_text or page_result.normalized_text or page_result.raw_text or ""
            page_confidence = page_result.confidence or 0.0

            quality_report = compute_page_quality(
                page_number=page_result.page_number,
                text=text_for_quality,
                confidence=page_confidence,
            )
            page_result.quality_grade = quality_report.quality_grade
            page_result.save(update_fields=["quality_grade"])

        job.progress_percent = 85
        job.save()

        # ---- Step 8: EPUB generation ----
        logger.info("Job %s: generating EPUB", job_id)
        job.current_stage = "export"
        job.save()

        generate_epub(str(job.id))

        job.progress_percent = 100
        job.current_stage = "done"
        job.status = "succeeded"
        job.completed_at = timezone.now()
        job.save()

        logger.info("Job %s: completed successfully", job_id)

    except Exception as exc:
        logger.error("Job %s failed: %s\n%s", job_id, exc, traceback.format_exc())
        job.status = "failed"
        job.error_message = str(exc)
        job.completed_at = timezone.now()
        job.save()
