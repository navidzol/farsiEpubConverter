from django.urls import path

from . import views

urlpatterns = [
    path("presign-upload/", views.PresignUploadView.as_view(), name="file-presign-upload"),
    path("complete-upload/", views.CompleteUploadView.as_view(), name="file-complete-upload"),
    path("", views.FileAssetListView.as_view(), name="file-list"),
    path("<uuid:pk>/", views.FileAssetDetailView.as_view(), name="file-detail"),
]
