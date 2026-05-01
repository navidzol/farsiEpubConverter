import logging

from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.files.models import FileAsset
from apps.files.storage import generate_presigned_download_url

from .models import ExportAsset, Job, PageResult
from .serializers import (
    JobCreateSerializer,
    JobSerializer,
    PageEditSerializer,
    PageResultSerializer,
    QualityReportSerializer,
)
from .tasks import process_document

logger = logging.getLogger(__name__)


class JobCreateListView(APIView):
    """POST to create a new job, GET to list all jobs."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        jobs = Job.objects.filter(user=request.user)
        serializer = JobSerializer(jobs, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = JobCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # Validate file ownership
        try:
            file_asset = FileAsset.objects.get(
                id=data["file_id"],
                user=request.user,
                upload_complete=True,
            )
        except FileAsset.DoesNotExist:
            logger.warning(
                "Job create: file %s not found or not complete for user %s",
                data["file_id"], request.user.email,
            )
            return Response(
                {"detail": "File not found or upload not complete."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Create job
        job = Job.objects.create(
            user=request.user,
            file=file_asset,
            quality_mode=data["quality_mode"],
            preprocess_profile=data["preprocess_profile"],
            llm_provider=data.get("llm_provider", ""),
        )

        logger.info(
            "Job created: job_id=%s, file=%s, quality=%s, user=%s",
            job.id, file_asset.original_filename, data["quality_mode"], request.user.email,
        )

        # Dispatch Celery task
        try:
            process_document.delay(str(job.id))
            logger.info("Celery task dispatched for job %s", job.id)
        except Exception as exc:
            logger.error("Failed to dispatch Celery task for job %s: %s", job.id, exc)
            job.status = "failed"
            job.error_message = f"Failed to queue processing: {exc}"
            job.save()
            return Response(
                {"detail": f"Job created but failed to queue: {exc}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return Response(JobSerializer(job).data, status=status.HTTP_201_CREATED)


class JobDetailView(generics.RetrieveAPIView):
    """Get details and progress of a single job."""

    serializer_class = JobSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Job.objects.filter(user=self.request.user)


class JobCancelView(APIView):
    """Cancel a queued or processing job."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        try:
            job = Job.objects.get(id=pk, user=request.user)
        except Job.DoesNotExist:
            return Response(
                {"detail": "Job not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if job.status not in ("queued", "processing"):
            return Response(
                {"detail": "Job cannot be cancelled in its current state."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        job.status = "cancelled"
        job.save()
        logger.info("Job cancelled: job_id=%s, user=%s", pk, request.user.email)

        return Response(JobSerializer(job).data)


class JobPagesView(generics.ListAPIView):
    """List page results for a specific job."""

    serializer_class = PageResultSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return PageResult.objects.filter(
            job__id=self.kwargs["pk"],
            job__user=self.request.user,
        )


class JobDownloadView(APIView):
    """Get a presigned download URL for the job's EPUB export."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        try:
            job = Job.objects.get(id=pk, user=request.user)
        except Job.DoesNotExist:
            return Response(
                {"detail": "Job not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        export = ExportAsset.objects.filter(job=job, format="epub").first()
        if not export:
            return Response(
                {"detail": "No EPUB export available for this job."},
                status=status.HTTP_404_NOT_FOUND,
            )

        download_url = generate_presigned_download_url(export.storage_key)

        return Response(
            {
                "download_url": download_url,
                "format": export.format,
                "size_bytes": export.size_bytes,
            }
        )


class PageEditView(APIView):
    """Allow user to edit/correct page text before EPUB generation."""
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, job_pk, page_pk):
        try:
            page = PageResult.objects.get(
                id=page_pk, job__id=job_pk, job__user=request.user
            )
        except PageResult.DoesNotExist:
            return Response({"detail": "Page not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = PageEditSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        page.user_edited_text = serializer.validated_data["user_edited_text"]
        page.save(update_fields=["user_edited_text"])
        logger.info("Page %s edited by user %s", page_pk, request.user.email)
        return Response(PageResultSerializer(page).data)


class JobRegenerateEpubView(APIView):
    """Regenerate EPUB after user edits pages."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        try:
            job = Job.objects.get(id=pk, user=request.user)
        except Job.DoesNotExist:
            return Response({"detail": "Job not found."}, status=status.HTTP_404_NOT_FOUND)

        if job.status != "succeeded":
            return Response(
                {"detail": "Job must be in succeeded state to regenerate."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Delete old exports
        ExportAsset.objects.filter(job=job).delete()

        from apps.processing.export.epub import generate_epub
        try:
            generate_epub(str(job.id))
            logger.info("EPUB regenerated for job %s", pk)
            return Response(JobSerializer(job).data)
        except Exception as exc:
            logger.error("EPUB regeneration failed for job %s: %s", pk, exc)
            return Response(
                {"detail": f"Regeneration failed: {exc}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class JobQualityReportView(APIView):
    """Get quality report for a completed job."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        try:
            job = Job.objects.get(id=pk, user=request.user)
        except Job.DoesNotExist:
            return Response({"detail": "Job not found."}, status=status.HTTP_404_NOT_FOUND)

        from apps.processing.quality.metrics import compute_job_quality

        # Build page_results list for compute_job_quality
        pages = job.pages.all().order_by("page_number")
        page_results = []
        for p in pages:
            text = p.cleaned_text or p.normalized_text or p.raw_text or ""
            page_results.append({
                "page_number": p.page_number,
                "text": text,
                "confidence": p.confidence or 0.0,
            })
        failed_count = pages.filter(status="failed").count()
        total_time = sum(p.processing_ms or 0 for p in pages)

        report = compute_job_quality(
            page_results=page_results,
            total_pages=pages.count(),
            failed_pages=failed_count,
            processing_time_ms=total_time,
        )

        # Convert dataclass to dict
        report_dict = {
            "total_pages": report.total_pages,
            "processed_pages": report.processed_pages,
            "failed_pages": report.failed_pages,
            "avg_confidence": report.avg_confidence,
            "total_chars": report.total_chars,
            "total_words": report.total_words,
            "avg_persian_ratio": report.avg_persian_ratio,
            "pages_good": report.pages_good,
            "pages_fair": report.pages_fair,
            "pages_poor": report.pages_poor,
            "pages_empty": report.pages_empty,
            "processing_time_ms": report.processing_time_ms,
            "page_reports": [
                {
                    "page_number": pr.page_number,
                    "char_count": pr.char_count,
                    "word_count": pr.word_count,
                    "persian_char_ratio": pr.persian_char_ratio,
                    "avg_confidence": pr.avg_confidence,
                    "garbage_ratio": pr.garbage_ratio,
                    "quality_grade": pr.quality_grade,
                    "empty": pr.empty,
                }
                for pr in report.page_reports
            ],
        }
        return Response(report_dict)


class JobPreviewView(APIView):
    """Get preview data for all pages (for the text correction editor)."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        try:
            job = Job.objects.get(id=pk, user=request.user)
        except Job.DoesNotExist:
            return Response({"detail": "Job not found."}, status=status.HTTP_404_NOT_FOUND)

        pages = job.pages.filter(status="succeeded").order_by("page_number")
        preview_data = []
        for page in pages:
            preview_data.append({
                "id": str(page.id),
                "page_number": page.page_number,
                "text": page.user_edited_text or page.cleaned_text or page.normalized_text or page.raw_text or "",
                "raw_text": page.raw_text or "",
                "confidence": page.confidence,
                "quality_grade": page.quality_grade,
                "engine_used": page.engine_used,
                "has_user_edit": bool(page.user_edited_text),
            })
        return Response(preview_data)
