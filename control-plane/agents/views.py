import hashlib
from django.contrib.auth import get_user_model

from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework import viewsets, status

from .models import Agent
from .serializers import AgentSerializer, EmbeddingRebuildRequestSerializer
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
        )
        return Response(result, status=status.HTTP_200_OK)
