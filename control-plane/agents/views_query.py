import time
import uuid
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import Document, QueryLog
from .authentication import AgentAPIKeyAuthentication
from .serializers import QueryHistorySerializer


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
