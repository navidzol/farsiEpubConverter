import uuid

from django.conf import settings
from django.db import models


class Job(models.Model):
    STATUS_CHOICES = [
        ("queued", "Queued"),
        ("processing", "Processing"),
        ("succeeded", "Succeeded"),
        ("failed", "Failed"),
        ("cancelled", "Cancelled"),
    ]

    QUALITY_CHOICES = [
        ("fast", "Fast"),
        ("balanced", "Balanced"),
        ("best", "Best"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="jobs",
    )
    file = models.ForeignKey(
        "files.FileAsset",
        on_delete=models.CASCADE,
        related_name="jobs",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="queued")
    progress_percent = models.IntegerField(default=0)
    current_stage = models.CharField(max_length=64, blank=True, default="")
    quality_mode = models.CharField(
        max_length=20, choices=QUALITY_CHOICES, default="balanced"
    )
    ocr_engine = models.CharField(max_length=64, blank=True, null=True)
    error_message = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(blank=True, null=True)
    completed_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Job {self.id} ({self.status})"


class PageResult(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("processing", "Processing"),
        ("succeeded", "Succeeded"),
        ("failed", "Failed"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="pages")
    page_number = models.IntegerField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    raw_text = models.TextField(blank=True, null=True)
    normalized_text = models.TextField(blank=True, null=True)
    cleaned_text = models.TextField(blank=True, null=True)
    confidence = models.FloatField(blank=True, null=True)
    engine_used = models.CharField(max_length=64, blank=True, null=True)
    processing_ms = models.IntegerField(blank=True, null=True)

    class Meta:
        ordering = ["page_number"]
        unique_together = [("job", "page_number")]

    def __str__(self) -> str:
        return f"Page {self.page_number} of Job {self.job_id}"


class ExportAsset(models.Model):
    FORMAT_CHOICES = [
        ("epub", "EPUB"),
        ("txt", "TXT"),
        ("html", "HTML"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="exports")
    format = models.CharField(max_length=10, choices=FORMAT_CHOICES)
    storage_key = models.CharField(max_length=1024)
    size_bytes = models.BigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.format} export for Job {self.job_id}"
