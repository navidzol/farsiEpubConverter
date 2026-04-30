from django.contrib import admin

from .models import FileAsset


@admin.register(FileAsset)
class FileAssetAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "original_filename",
        "user",
        "source_type",
        "size_bytes",
        "upload_complete",
        "created_at",
    ]
    list_filter = ["source_type", "upload_complete"]
    search_fields = ["original_filename", "storage_key"]
    readonly_fields = ["id", "created_at"]
