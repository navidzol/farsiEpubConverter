from rest_framework import serializers

from apps.files.serializers import FileAssetSerializer
from .models import BenchmarkRun, ExportAsset, Job, PageResult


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
            "layout_data",
            "quality_grade",
            "user_edited_text",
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
            "preprocess_profile",
            "llm_provider",
        ]
        read_only_fields = fields


class JobCreateSerializer(serializers.Serializer):
    file_id = serializers.UUIDField()
    quality_mode = serializers.ChoiceField(
        choices=["fast", "balanced", "best"],
        default="balanced",
    )
    preprocess_profile = serializers.ChoiceField(
        choices=["auto", "light", "aggressive", "book_scan"],
        default="auto",
    )
    llm_provider = serializers.ChoiceField(
        choices=["", "anthropic", "openai", "ollama"],
        default="",
        required=False,
        allow_blank=True,
    )


class PageEditSerializer(serializers.Serializer):
    user_edited_text = serializers.CharField()


class QualityReportSerializer(serializers.Serializer):
    total_pages = serializers.IntegerField()
    processed_pages = serializers.IntegerField()
    failed_pages = serializers.IntegerField()
    avg_confidence = serializers.FloatField()
    total_chars = serializers.IntegerField()
    total_words = serializers.IntegerField()
    avg_persian_ratio = serializers.FloatField()
    pages_good = serializers.IntegerField()
    pages_fair = serializers.IntegerField()
    pages_poor = serializers.IntegerField()
    pages_empty = serializers.IntegerField()
    processing_time_ms = serializers.IntegerField()
    page_reports = serializers.ListField(child=serializers.DictField())


class BenchmarkRunSerializer(serializers.ModelSerializer):
    class Meta:
        model = BenchmarkRun
        fields = ["id", "page_number", "engine_name", "text", "confidence",
                  "processing_ms", "cer", "wer", "created_at"]
        read_only_fields = fields
