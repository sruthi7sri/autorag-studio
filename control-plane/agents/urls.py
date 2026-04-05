from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .views import AgentViewSet, rebuild_embeddings_webhook, validate_agent_api_key
from .views_documents import DocumentListView, DocumentProcessView, DocumentUploadView
from .views_query import AgentMetricsView, QueryFeedbackView, QueryHistoryView, SecureAgentQueryView

router = DefaultRouter()
router.register("agents", AgentViewSet, basename="agent")

urlpatterns = [
    path("agents/validate-api-key/", validate_agent_api_key, name="validate-agent-api-key"),
    path("agents/rebuild-webhook/", rebuild_embeddings_webhook, name="rebuild-embeddings-webhook"),
    path("documents/", DocumentUploadView.as_view(), name="document-upload"),
    path("documents/list/", DocumentListView.as_view(), name="document-list"),
    path("documents/<uuid:document_id>/process/", DocumentProcessView.as_view(), name="document-process"),
    path("queries/history/", QueryHistoryView.as_view(), name="query-history"),
    path("queries/<uuid:query_log_id>/feedback/", QueryFeedbackView.as_view(), name="query-feedback"),
    path("metrics/agents/", AgentMetricsView.as_view(), name="agent-metrics"),
    path("", include(router.urls)),
    path("query/", SecureAgentQueryView.as_view()),
]
