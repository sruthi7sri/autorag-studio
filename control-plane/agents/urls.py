from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .views import AgentViewSet
from .views_documents import DocumentListView, DocumentUploadView
from .views_query import SecureAgentQueryView

router = DefaultRouter()
router.register("agents", AgentViewSet, basename="agent")

urlpatterns = [
    path("documents/", DocumentUploadView.as_view(), name="document-upload"),
    path("documents/list/", DocumentListView.as_view(), name="document-list"),
    path("", include(router.urls)),
    path("query/", SecureAgentQueryView.as_view()),
]
