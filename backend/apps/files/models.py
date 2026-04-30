import uuid

from django.conf import settings
from django.db import models


class FileAsset(models.Model):
    SOURCE_TYPE_CHOICES = [
        ("pdf", "PDF"),
        ("image", "Image"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="files",
    )
    original_filename = models.CharField(max_length=512)
    storage_key = models.CharField(max_length=1024)
    mime_type = models.CharField(max_length=128)
    size_bytes = models.BigIntegerField()
    sha256 = models.CharField(max_length=64, blank=True, default="")
    page_count = models.IntegerField(null=True, blank=True)
    source_type = models.CharField(max_length=10, choices=SOURCE_TYPE_CHOICES)
    upload_complete = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.original_filename} ({self.id})"
