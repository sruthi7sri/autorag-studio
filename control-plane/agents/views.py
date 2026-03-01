from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework import viewsets, status

from .models import Agent
from .serializers import AgentSerializer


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


# -----------------------------
# Agent ViewSet
# -----------------------------
class AgentViewSet(viewsets.ModelViewSet):
    serializer_class = AgentSerializer
    permission_classes = [IsAuthenticated]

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
