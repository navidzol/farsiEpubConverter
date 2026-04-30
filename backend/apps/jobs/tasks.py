import logging
import traceback

from celery import shared_task
from django.utils import timezone

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=2, default_retry_delay=60)
def process_document(self, job_id: str):
    """
    Main Celery task that orchestrates the full document processing pipeline.

    Steps:
      1. Intake -- validate file, extract pages
      2. OCR -- run OCR on each page
      3. Normalization -- normalize Persian text on each page
      4. Export -- generate EPUB output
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

    # ---- Step 0: Mark as processing ----
    job.status = "processing"
    job.started_at = timezone.now()
    job.current_stage = "intake"
    job.progress_percent = 0
    job.save()

    try:
        # ---- Step 1: Intake ----
        logger.info("Job %s: starting intake", job_id)
        metadata = validate_file(job.file.storage_key)

        page_count = metadata.get("page_count", 1)
        job.file.page_count = page_count
        job.file.save()

        # Create PageResult records
        for page_num in range(1, page_count + 1):
            PageResult.objects.create(job=job, page_number=page_num)

        job.progress_percent = 10
        job.current_stage = "ocr"
        job.save()

        # ---- Step 2: OCR per page ----
        logger.info("Job %s: starting OCR (%d pages)", job_id, page_count)
        engine = TesseractEngine()

        for page_result in job.pages.all():
            page_result.status = "processing"
            page_result.save()

            try:
                # In a full implementation, we would extract the page image
                # from the PDF and pass it to the engine. For now, this is
                # the integration point.
                import time

                start_ms = int(time.time() * 1000)

                # Placeholder: actual image extraction and OCR would go here
                # result = engine.recognize_page(page_image)
                # page_result.raw_text = result.text
                # page_result.confidence = result.confidence
                # page_result.engine_used = result.engine_name

                page_result.raw_text = ""
                page_result.confidence = 0.0
                page_result.engine_used = engine.name
                page_result.status = "succeeded"
                page_result.processing_ms = int(time.time() * 1000) - start_ms
            except Exception as page_err:
                logger.warning(
                    "Job %s: OCR failed on page %d: %s",
                    job_id,
                    page_result.page_number,
                    page_err,
                )
                page_result.status = "failed"

            page_result.save()

            # Update progress (10-70% range for OCR)
            progress = 10 + int(60 * page_result.page_number / page_count)
            job.progress_percent = min(progress, 70)
            job.save()

        # ---- Step 3: Normalization per page ----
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
