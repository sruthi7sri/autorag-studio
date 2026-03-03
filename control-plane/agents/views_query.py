import time
import uuid
from rest_framework.views import APIView
from rest_framework.response import Response
from .models import Document, QueryLog
from .authentication import AgentAPIKeyAuthentication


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