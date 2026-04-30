from django.contrib import admin

from .models import ExportAsset, Job, PageResult


class PageResultInline(admin.TabularInline):
    model = PageResult
    extra = 0
    readonly_fields = ["id", "page_number", "status", "confidence", "engine_used", "processing_ms"]


class ExportAssetInline(admin.TabularInline):
    model = ExportAsset
    extra = 0
    readonly_fields = ["id", "format", "storage_key", "size_bytes", "created_at"]


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "user",
        "file",
        "status",
        "progress_percent",
        "quality_mode",
        "created_at",
    ]
    list_filter = ["status", "quality_mode"]
    search_fields = ["id", "user__email"]
    readonly_fields = ["id", "created_at", "started_at", "completed_at"]
    inlines = [PageResultInline, ExportAssetInline]


@admin.register(PageResult)
class PageResultAdmin(admin.ModelAdmin):
    list_display = ["id", "job", "page_number", "status", "confidence", "engine_used"]
    list_filter = ["status"]


@admin.register(ExportAsset)
class ExportAssetAdmin(admin.ModelAdmin):
    list_display = ["id", "job", "format", "size_bytes", "created_at"]
    list_filter = ["format"]
