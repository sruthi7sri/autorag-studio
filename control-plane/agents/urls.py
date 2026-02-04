from django.urls import path
from .views import agents_list_create
from .views_documents import DocumentUploadView, DocumentListView


urlpatterns = [
    #Agent lifecycle
    path("", agents_list_create, name="agents-list-create"),

    # Document ingestion
    path("documents/", DocumentUploadView.as_view(), name="document-upload"),
    path("documents/list/", DocumentListView.as_view(), name="document-list"),
]
