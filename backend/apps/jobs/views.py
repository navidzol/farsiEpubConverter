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
    PageResultSerializer,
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
