from django.urls import path

from . import views

urlpatterns = [
    path("", views.JobCreateListView.as_view(), name="job-list-create"),
    path("<uuid:pk>/", views.JobDetailView.as_view(), name="job-detail"),
    path("<uuid:pk>/cancel/", views.JobCancelView.as_view(), name="job-cancel"),
    path("<uuid:pk>/pages/", views.JobPagesView.as_view(), name="job-pages"),
    path("<uuid:pk>/download/", views.JobDownloadView.as_view(), name="job-download"),
    path("<uuid:pk>/preview/", views.JobPreviewView.as_view(), name="job-preview"),
    path("<uuid:pk>/quality/", views.JobQualityReportView.as_view(), name="job-quality"),
    path("<uuid:pk>/regenerate-epub/", views.JobRegenerateEpubView.as_view(), name="job-regenerate"),
    path("<uuid:job_pk>/pages/<uuid:page_pk>/edit/", views.PageEditView.as_view(), name="page-edit"),
]
