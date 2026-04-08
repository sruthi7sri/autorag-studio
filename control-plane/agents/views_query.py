import json
import os
import time
import uuid
from urllib import error as urllib_error
from urllib import request as urllib_request

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import QueryFeedback, QueryLog
from .authentication import AgentAPIKeyAuthentication
from .serializers import QueryFeedbackRequestSerializer, QueryFeedbackSerializer, QueryHistorySerializer
from .services.metrics import AgentMetricsService


class SecureAgentQueryView(APIView):
    authentication_classes = [AgentAPIKeyAuthentication]
    permission_classes = []

    def post(self, request):
        start_time = time.time()

        agent = request.agent
        query_text = (request.data.get("query") or "").strip()
        top_k = request.data.get("top_k", 5)
        model_name = (request.data.get("model") or "").strip()

        if not query_text:
            return Response({"error": "Query text required"}, status=400)

        try:
            top_k = max(1, min(int(top_k), 20))
        except (TypeError, ValueError):
            top_k = 5

        runtime_url = os.getenv("AUTORAG_RAG_QUERY_URL", "http://localhost:8001/api/v1/query")
        timeout_seconds = float(os.getenv("AUTORAG_RAG_TIMEOUT_SECONDS", "90"))
        runtime_payload = json.dumps(
            {
                "query": query_text,
                "top_k": top_k,
                "model": model_name or None,
            }
        ).encode("utf-8")
        runtime_request = urllib_request.Request(
            runtime_url,
            data=runtime_payload,
            headers={
                "Content-Type": "application/json",
                "X-Agent-Key": request.headers.get("X-Agent-Key", ""),
            },
            method="POST",
        )

        try:
            with urllib_request.urlopen(runtime_request, timeout=timeout_seconds) as runtime_response:
                runtime_body = runtime_response.read().decode("utf-8") if runtime_response else "{}"
            response_payload = json.loads(runtime_body or "{}")
        except urllib_error.HTTPError as exc:
            details = {"detail": "Runtime query failed."}
            try:
                error_payload = json.loads(exc.read().decode("utf-8"))
                if isinstance(error_payload, dict):
                    details.update(error_payload)
            except Exception:
                details["upstream_status"] = exc.code
            return Response(details, status=exc.code)
        except Exception as exc:
            return Response(
                {"detail": f"Unable to reach runtime query service: {exc}"},
                status=503,
            )

        result = response_payload.get("result", {}) if isinstance(response_payload, dict) else {}
        retrieved_chunks = result.get("retrieved_chunks", []) if isinstance(result, dict) else []
        retrieved_ids = [
            str(chunk.get("document_id"))
            for chunk in retrieved_chunks
            if isinstance(chunk, dict) and chunk.get("document_id")
        ]

        answer = result.get("answer", "") if isinstance(result, dict) else ""
        latency = (
            (result.get("latency") or {}).get("total_ms")
            if isinstance(result, dict)
            else None
        )
        if latency is None:
            latency = result.get("retrieval_latency_ms", 0) if isinstance(result, dict) else 0
        try:
            latency = int(latency)
        except (TypeError, ValueError):
            latency = int((time.time() - start_time) * 1000)

        generation = result.get("generation", {}) if isinstance(result, dict) else {}
        log = QueryLog.objects.create(
            owner=agent.owner,
            agent=agent,
            query_text=query_text,
            retrieved_document_ids=retrieved_ids,
            output_text=answer,
            latency_ms=latency,
            model_name=(generation.get("model") if isinstance(generation, dict) else "") or model_name,
            token_usage=generation if isinstance(generation, dict) else {},
            success=True,
            error_message=None,
            ip_address=request.META.get("REMOTE_ADDR"),
            trace_id=str(uuid.uuid4()),
        )

        if not isinstance(response_payload, dict):
            response_payload = {"result": result}
        response_payload["query_log_id"] = str(log.id)
        return Response(response_payload)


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
