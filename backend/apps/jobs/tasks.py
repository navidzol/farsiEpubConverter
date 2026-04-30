import io
import logging
import time
import traceback

import fitz  # PyMuPDF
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


@shared_task(bind=True, max_retries=2, default_retry_delay=60)
def process_document(self, job_id: str):
    """
    Main Celery task that orchestrates the full document processing pipeline.

    Steps:
      1. Intake -- validate file, detect pages
      2. OCR -- extract text (embedded or via Tesseract) per page
      3. Normalization -- normalize Persian text
      4. Export -- generate EPUB
    """
    from apps.jobs.models import Job, PageResult
    from apps.processing.intake import validate_file
    from apps.processing.persian.normalization import normalize_persian
    from apps.processing.ocr.tesseract_engine import TesseractEngine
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

        job.progress_percent = 10
        job.current_stage = "ocr"
        job.save()

        # Download file once
        logger.info("Job %s: downloading file from storage", job_id)
        file_bytes = _download_file_bytes(job.file.storage_key)

        # ---- Step 2: OCR per page ----
        logger.info("Job %s: starting OCR (%d pages, type=%s)", job_id, page_count, job.file.source_type)
        engine = TesseractEngine()

        for page_result in job.pages.all().order_by("page_number"):
            page_result.status = "processing"
            page_result.save()
            start_ms = int(time.time() * 1000)

            try:
                text = ""

                if is_pdf:
                    # Try embedded text first (searchable PDF fast path)
                    embedded_text = _extract_pdf_text(file_bytes, page_result.page_number)
                    if _has_meaningful_text(embedded_text):
                        text = embedded_text
                        page_result.engine_used = "embedded"
                        page_result.confidence = 99.0
                        logger.info(
                            "Job %s: page %d used embedded text (%d chars)",
                            job_id, page_result.page_number, len(text),
                        )
                    else:
                        # Render page to image and OCR
                        logger.info("Job %s: page %d rendering for OCR", job_id, page_result.page_number)
                        page_image = _render_pdf_page(file_bytes, page_result.page_number)
                        result = engine.recognize_page(page_image)
                        text = result.text
                        page_result.confidence = result.confidence
                        page_result.engine_used = result.engine_name
                        logger.info(
                            "Job %s: page %d OCR done (%d chars, %.1f%% conf)",
                            job_id, page_result.page_number, len(text), result.confidence,
                        )
                else:
                    # Image file — single page OCR
                    page_image = Image.open(io.BytesIO(file_bytes))
                    result = engine.recognize_page(page_image)
                    text = result.text
                    page_result.confidence = result.confidence
                    page_result.engine_used = result.engine_name
                    logger.info(
                        "Job %s: image OCR done (%d chars, %.1f%% conf)",
                        job_id, len(text), result.confidence,
                    )

                page_result.raw_text = text
                page_result.status = "succeeded"
                page_result.processing_ms = int(time.time() * 1000) - start_ms

            except Exception as page_err:
                logger.error(
                    "Job %s: OCR failed on page %d: %s",
                    job_id, page_result.page_number, page_err,
                )
                page_result.status = "failed"
                page_result.processing_ms = int(time.time() * 1000) - start_ms

            page_result.save()

            progress = 10 + int(60 * page_result.page_number / page_count)
            job.progress_percent = min(progress, 70)
            job.save()

        # ---- Step 3: Normalization ----
        logger.info("Job %s: starting normalization", job_id)
        job.current_stage = "normalization"
        job.save()

        for page_result in job.pages.filter(status="succeeded"):
            if page_result.raw_text:
                page_result.normalized_text = normalize_persian(page_result.raw_text)
                page_result.cleaned_text = page_result.normalized_text
                page_result.save()

        job.progress_percent = 80
        job.save()

        # ---- Step 4: EPUB generation ----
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
