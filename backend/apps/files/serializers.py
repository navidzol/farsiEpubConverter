from rest_framework import serializers

from .models import FileAsset


class FileAssetSerializer(serializers.ModelSerializer):
    class Meta:
        model = FileAsset
        fields = [
            "id",
            "original_filename",
            "storage_key",
            "mime_type",
            "size_bytes",
            "sha256",
            "page_count",
            "source_type",
            "upload_complete",
            "created_at",
        ]
        read_only_fields = fields


class PresignUploadSerializer(serializers.Serializer):
    original_filename = serializers.CharField(max_length=512)
    mime_type = serializers.CharField(max_length=128)
    size_bytes = serializers.IntegerField(min_value=1)

    def validate_mime_type(self, value):
        allowed = [
            "application/pdf",
            "image/png",
            "image/jpeg",
            "image/tiff",
            "image/webp",
        ]
        if value not in allowed:
            raise serializers.ValidationError(
                f"Unsupported mime type. Allowed: {', '.join(allowed)}"
            )
        return value


class CompleteUploadSerializer(serializers.Serializer):
    file_id = serializers.UUIDField()
    sha256 = serializers.CharField(max_length=64, required=False, default="")
