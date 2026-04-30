from rest_framework import serializers

from apps.files.serializers import FileAssetSerializer
from .models import ExportAsset, Job, PageResult


class PageResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = PageResult
        fields = [
            "id",
            "page_number",
            "status",
            "raw_text",
            "normalized_text",
            "cleaned_text",
            "confidence",
            "engine_used",
            "processing_ms",
        ]
        read_only_fields = fields


class ExportAssetSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExportAsset
        fields = ["id", "format", "storage_key", "size_bytes", "created_at"]
        read_only_fields = fields


class JobSerializer(serializers.ModelSerializer):
    file = FileAssetSerializer(read_only=True)
    exports = ExportAssetSerializer(many=True, read_only=True)

    class Meta:
        model = Job
        fields = [
            "id",
            "file",
            "status",
            "progress_percent",
            "current_stage",
            "quality_mode",
            "ocr_engine",
            "error_message",
            "created_at",
            "started_at",
            "completed_at",
            "exports",
        ]
        read_only_fields = fields


class JobCreateSerializer(serializers.Serializer):
    file_id = serializers.UUIDField()
    quality_mode = serializers.ChoiceField(
        choices=["fast", "balanced", "best"],
        default="balanced",
    )
