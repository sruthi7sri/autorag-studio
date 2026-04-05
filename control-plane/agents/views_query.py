import time
import uuid
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import Document, QueryFeedback, QueryLog
from .authentication import AgentAPIKeyAuthentication
from .serializers import QueryFeedbackRequestSerializer, QueryFeedbackSerializer, QueryHistorySerializer
from .services.metrics import AgentMetricsService


class SecureAgentQueryView(APIView):
    authentication_classes = [AgentAPIKeyAuthentication]
    permission_classes = []

    def post(self, request):
        start_time = time.time()

        agent = request.agent
        query_text = request.data.get("query")

        if not query_text:
            return Response({"error": "Query text required"}, status=400)

        documents = Document.objects.filter(agent=agent)

        retrieved_ids = [str(doc.id) for doc in documents]

        answer = f"Mock answer for: {query_text}"

        latency = int((time.time() - start_time) * 1000)

        QueryLog.objects.create(
            owner=agent.owner,
            agent=agent,
            query_text=query_text,
            retrieved_document_ids=retrieved_ids,
            output_text=answer,
            latency_ms=latency,
            model_name="mock-model",
            token_usage={},
            success=True,
            error_message=None,
            ip_address=request.META.get("REMOTE_ADDR"),
            trace_id=str(uuid.uuid4()),
        )

        return Response({
            "answer": answer,
            "latency_ms": latency,
        })


class QueryHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        limit_raw = request.query_params.get("limit", "20")
        try:
            limit = max(1, min(int(limit_raw), 100))
        except ValueError:
            limit = 20

        logs = (
            QueryLog.objects.filter(owner=request.user)
            .select_related("agent")
            .order_by("-created_at")[:limit]
        )
        serializer = QueryHistorySerializer(logs, many=True)
        return Response(serializer.data)


class QueryFeedbackView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, query_log_id):
        query_log = (
            QueryLog.objects
            .filter(id=query_log_id, owner=request.user)
            .select_related("agent")
            .first()
        )
        if not query_log:
            return Response({"detail": "Query log not found."}, status=404)

        serializer = QueryFeedbackRequestSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)

        feedback, _created = QueryFeedback.objects.update_or_create(
            query_log=query_log,
            defaults={
                "owner": request.user,
                "rating": serializer.validated_data["rating"],
                "comment": serializer.validated_data.get("comment", ""),
            },
        )
        response_payload = QueryFeedbackSerializer(feedback).data
        response_payload["why_feedback"] = (
            "User feedback is valuable in evaluating RAG quality because it reveals whether retrieved "
            "evidence actually produced a helpful answer, which automatic metrics often miss."
        )
        return Response(response_payload, status=200)


class AgentMetricsView(APIView):
    permission_classes = [IsAuthenticated]
    metrics_service = AgentMetricsService()

    def get(self, request):
        return Response(self.metrics_service.list_metrics_for_owner(request.user))
