from django.contrib import admin

from .models import BenchmarkRun, ExportAsset, Job, PageResult


class PageResultInline(admin.TabularInline):
    model = PageResult
    extra = 0
    readonly_fields = ["id", "page_number", "status", "confidence", "engine_used", "processing_ms", "quality_grade"]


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
    list_display = ["id", "job", "page_number", "status", "confidence", "engine_used", "quality_grade"]
    list_filter = ["status", "quality_grade"]


@admin.register(ExportAsset)
class ExportAssetAdmin(admin.ModelAdmin):
    list_display = ["id", "job", "format", "size_bytes", "created_at"]
    list_filter = ["format"]


@admin.register(BenchmarkRun)
class BenchmarkRunAdmin(admin.ModelAdmin):
    list_display = ["id", "job", "page_number", "engine_name", "confidence", "processing_ms", "cer", "wer"]
    list_filter = ["engine_name"]
    search_fields = ["job__id"]
