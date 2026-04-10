import hashlib
import hmac
import os
import time
from django.contrib.auth import get_user_model

from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework import viewsets, status

from .models import Agent
from .serializers import (
    AgentSerializer,
    EmbeddingRebuildRequestSerializer,
    WebhookEmbeddingRebuildSerializer,
)
from .services.embedding_rebuild import EmbeddingRebuildService


# -----------------------------
# Health Check (Public)
# -----------------------------
@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(request):
    return Response({
        "status": "ok",
        "service": "control-plane",
        "message": "AutoRAG control plane is running"
    })


@api_view(["POST"])
@permission_classes([AllowAny])
def validate_agent_api_key(request):
    raw_key = request.headers.get("X-Agent-Key")

    if not raw_key:
        return Response(
            {"detail": "Agent API key required"},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    hashed = hashlib.sha256(raw_key.encode()).hexdigest()
    agent = Agent.objects.filter(api_key_hash=hashed, is_active=True).first()
    if not agent:
        return Response(
            {"detail": "Invalid API key"},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    return Response(
        {
            "agent_id": str(agent.id),
            "agent_name": agent.name,
            "owner_id": agent.owner_id,
            "visibility": agent.visibility,
            "safety_level": agent.safety_level,
            "allowed_tools": agent.allowed_tools,
            "data_access_tags": agent.data_access_tags,
            "status": "ok",
        },
        status=status.HTTP_200_OK,
    )


def _get_active_agent_by_api_key(raw_key: str):
    if not raw_key:
        return None

    hashed = hashlib.sha256(raw_key.encode()).hexdigest()
    return Agent.objects.filter(api_key_hash=hashed, is_active=True).select_related("owner").first()


def _is_valid_webhook_signature(request, raw_body: bytes) -> bool:
    webhook_secret = os.getenv("AUTORAG_WEBHOOK_SECRET", "").strip()
    signature = request.headers.get("X-AutoRAG-Signature", "").strip()
    timestamp = request.headers.get("X-AutoRAG-Timestamp", "").strip()
    if not webhook_secret or not signature or not timestamp:
        return False

    try:
        timestamp_value = int(timestamp)
    except ValueError:
        return False

    max_age_seconds = int(os.getenv("AUTORAG_WEBHOOK_MAX_AGE_SECONDS", "300"))
    if abs(int(time.time()) - timestamp_value) > max_age_seconds:
        return False

    signed_payload = timestamp.encode("utf-8") + b"." + raw_body
    expected = "sha256=" + hmac.new(
        webhook_secret.encode("utf-8"),
        signed_payload,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(signature, expected)


@api_view(["POST"])
@permission_classes([AllowAny])
def rebuild_embeddings_webhook(request):
    raw_body = request.body
    signed_request = _is_valid_webhook_signature(request, raw_body)
    serializer = WebhookEmbeddingRebuildSerializer(data=request.data or {})
    if not serializer.is_valid():
        return Response(
            {
                "detail": "Invalid automation rebuild request.",
                "errors": serializer.errors,
                "why_webhook_security": (
                    "Automation endpoints must validate their inputs so malformed payloads cannot trigger "
                    "the wrong rebuild job or create hard-to-debug side effects."
                ),
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    agent_id = serializer.validated_data["agent_id"]
    idempotency_key = serializer.validated_data["idempotency_key"]

    agent_from_key = _get_active_agent_by_api_key(request.headers.get("X-Agent-Key", ""))
    if not signed_request and agent_from_key is None:
        has_signature_headers = bool(
            request.headers.get("X-AutoRAG-Signature") or request.headers.get("X-AutoRAG-Timestamp")
        )
        return Response(
            {
                "detail": (
                    "Webhook signature was invalid or expired."
                    if has_signature_headers
                    else "Webhook requests must include a valid signature or agent API key."
                ),
                "why_webhook_security": (
                    "Webhook endpoints must be locked down because an unauthenticated rebuild "
                    "endpoint could let attackers trigger expensive re-indexing jobs or target "
                    "the wrong tenant's data."
                ),
            },
            status=status.HTTP_401_UNAUTHORIZED,
        )

    agent = Agent.objects.filter(id=agent_id, is_active=True).select_related("owner").first()
    if agent is None:
        return Response({"detail": "Agent not found."}, status=status.HTTP_404_NOT_FOUND)

    if agent_from_key is not None and agent_from_key.id != agent.id:
        return Response(
            {
                "detail": "The provided agent API key is not allowed to trigger rebuilds for the wrong agent.",
                "why_webhook_security": (
                    "Webhook endpoints must be locked down because automation credentials should "
                    "only be able to trigger rebuilds for the intended agent."
                ),
            },
            status=status.HTTP_403_FORBIDDEN,
        )

    result = EmbeddingRebuildService().rebuild_agent_embeddings(
        agent=agent,
        owner=agent.owner,
        trigger_source="automation",
        idempotency_key=idempotency_key,
    )
    result["authentication_mode"] = (
        "signature+agent_key"
        if signed_request and agent_from_key is not None
        else "signature"
        if signed_request
        else "agent_key"
    )
    result["why_webhook_security"] = (
        "Webhook endpoints must require signatures or scoped credentials so outside systems "
        "cannot trigger rebuilds for the wrong agent or flood the platform with expensive jobs."
    )
    if result.get("status") == "failed":
        result["why_resilience"] = (
            "Resilient AI systems need graceful failure modes so automation can surface a concrete reason, "
            "stop safely, and retry only after the underlying issue is fixed."
        )
    return Response(
        result,
        status=(
            status.HTTP_202_ACCEPTED
            if result.get("rebuild_in_progress")
            else status.HTTP_400_BAD_REQUEST
            if result.get("status") == "failed"
            else status.HTTP_200_OK
        ),
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def signup_user(request):
    username = str(request.data.get("username", "")).strip()
    password = str(request.data.get("password", ""))
    email = str(request.data.get("email", "")).strip()
    first_name = str(request.data.get("first_name", "")).strip()
    last_name = str(request.data.get("last_name", "")).strip()

    if not username or not password:
        return Response(
            {"detail": "username and password are required."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if len(password) < 8:
        return Response(
            {"detail": "password must be at least 8 characters."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user_model = get_user_model()
    if user_model.objects.filter(username=username).exists():
        return Response(
            {"detail": "username already exists."},
            status=status.HTTP_409_CONFLICT,
        )

    if email and user_model.objects.filter(email=email).exists():
        return Response(
            {"detail": "email already exists."},
            status=status.HTTP_409_CONFLICT,
        )

    created_user = user_model.objects.create_user(
        username=username,
        password=password,
        email=email,
        first_name=first_name,
        last_name=last_name,
    )

    return Response(
        {
            "id": created_user.id,
            "username": created_user.username,
            "email": created_user.email,
            "message": "Account created successfully. You can now sign in.",
        },
        status=status.HTTP_201_CREATED,
    )


# -----------------------------
# Agent ViewSet
# -----------------------------
class AgentViewSet(viewsets.ModelViewSet):
    serializer_class = AgentSerializer
    permission_classes = [IsAuthenticated]
    rebuild_service = EmbeddingRebuildService()

    def get_queryset(self):
        # Multi-tenant isolation
        return Agent.objects.filter(owner=self.request.user).order_by("-created_at")

    def perform_create(self, serializer):
        # Enforce server-side ownership
        serializer.save(owner=self.request.user)

    # -----------------------------
    # Generate API Key
    # -----------------------------
    @action(detail=True, methods=["post"], url_path="generate-api-key")
    def generate_api_key(self, request, pk=None):
        agent = self.get_object()  # Ownership enforced via get_queryset
        raw_key = agent.generate_api_key()

        return Response(
            {"api_key": raw_key},
            status=status.HTTP_200_OK
        )

    # -----------------------------
    # Rotate API Key
    # -----------------------------
    @action(detail=True, methods=["post"], url_path="rotate-api-key")
    def rotate_api_key(self, request, pk=None):
        agent = self.get_object()
        raw_key = agent.generate_api_key()  # Overwrites existing hash

        return Response(
            {"api_key": raw_key},
            status=status.HTTP_200_OK
        )

    @action(detail=True, methods=["post"], url_path="rebuild-embeddings")
    def rebuild_embeddings(self, request, pk=None):
        agent = self.get_object()
        serializer = EmbeddingRebuildRequestSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)

        result = self.rebuild_service.rebuild_agent_embeddings(
            agent=agent,
            owner=request.user,
            trigger_source=serializer.validated_data["trigger_source"],
            idempotency_key=serializer.validated_data.get("idempotency_key", ""),
        )
        if result.get("status") == "failed":
            result["why_resilience"] = (
                "Resilient AI systems need graceful failure modes so operators can see whether the issue came "
                "from missing documents, embedding dependencies, or another recoverable indexing problem."
            )
        return Response(
            result,
            status=status.HTTP_400_BAD_REQUEST if result.get("status") == "failed" else status.HTTP_200_OK,
        )
