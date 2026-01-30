from django.urls import path
from .views_documents import DocumentUploadView, DocumentListView

urlpatterns = [
    path("documents/", DocumentUploadView.as_view(), name="document-upload"),
    path("documents/list/", DocumentListView.as_view(), name="document-list"),
]
