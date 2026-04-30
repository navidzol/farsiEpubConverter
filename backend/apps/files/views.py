import logging
import uuid as _uuid

from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import FileAsset
from .serializers import (
    CompleteUploadSerializer,
    FileAssetSerializer,
    PresignUploadSerializer,
)
from .storage import generate_presigned_upload_url, get_s3_client

from django.conf import settings

logger = logging.getLogger(__name__)


class PresignUploadView(APIView):
    """Generate a presigned PUT URL so the client can upload directly to S3."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = PresignUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # Determine source type from mime
        source_type = "pdf" if data["mime_type"] == "application/pdf" else "image"

        # Build storage key
        file_id = _uuid.uuid4()
        ext = data["original_filename"].rsplit(".", 1)[-1] if "." in data["original_filename"] else "bin"
        storage_key = f"uploads/{request.user.id}/{file_id}.{ext}"

        # Create DB record
        file_asset = FileAsset.objects.create(
            id=file_id,
            user=request.user,
            original_filename=data["original_filename"],
            storage_key=storage_key,
            mime_type=data["mime_type"],
            size_bytes=data["size_bytes"],
            source_type=source_type,
        )

        # Generate presigned URL
        presigned_url = generate_presigned_upload_url(
            key=storage_key,
            content_type=data["mime_type"],
        )

        logger.info(
            "Presigned upload URL generated: file_id=%s, user=%s, filename=%s",
            file_asset.id, request.user.email, data["original_filename"],
        )

        return Response(
            {
                "file_id": str(file_asset.id),
                "storage_key": storage_key,
                "upload_url": presigned_url,
            },
            status=status.HTTP_201_CREATED,
        )


class CompleteUploadView(APIView):
    """Mark an upload as complete after the client has uploaded the file."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = CompleteUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            file_asset = FileAsset.objects.get(
                id=data["file_id"],
                user=request.user,
            )
        except FileAsset.DoesNotExist:
            logger.warning("Complete upload: file %s not found for user %s", data["file_id"], request.user.email)
            return Response(
                {"detail": "File not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Verify the object exists in S3
        try:
            client = get_s3_client()
            client.head_object(
                Bucket=settings.S3_BUCKET_NAME,
                Key=file_asset.storage_key,
            )
        except Exception as exc:
            logger.error(
                "Complete upload: file %s not found in storage (key=%s): %s",
                file_asset.id, file_asset.storage_key, exc,
            )
            return Response(
                {"detail": "File not found in storage. Upload may have failed."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if data.get("sha256"):
            file_asset.sha256 = data["sha256"]

        file_asset.upload_complete = True
        file_asset.save()

        logger.info("Upload completed: file_id=%s, key=%s", file_asset.id, file_asset.storage_key)

        return Response(FileAssetSerializer(file_asset).data)


class FileAssetListView(generics.ListAPIView):
    """List all files for the authenticated user."""

    serializer_class = FileAssetSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return FileAsset.objects.filter(user=self.request.user, upload_complete=True)


class FileAssetDetailView(generics.RetrieveDestroyAPIView):
    """Retrieve or delete a single file asset."""

    serializer_class = FileAssetSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return FileAsset.objects.filter(user=self.request.user)
