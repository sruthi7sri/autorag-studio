from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from .models import Document
from .serializers import DocumentUploadSerializer, DocumentListSerializer


class DocumentUploadView(APIView):
    """
    Secure document upload.
    - Requires authentication
    - Owner is ALWAYS request.user
    - Agent ownership validated in serializer
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = DocumentUploadSerializer(
            data=request.data,
            context={"request": request},
        )

        serializer.is_valid(raise_exception=True)

        # 🔐 Force owner from server side (never trust client)
        document = serializer.save(owner=request.user)

        return Response(
            {
                "id": str(document.id),
                "status": document.status,
                "created_at": document.created_at,
            },
            status=status.HTTP_201_CREATED,
        )


class DocumentListView(APIView):
    """
    Returns ONLY documents owned by the authenticated user.
    Strict multi-tenant isolation.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        documents = (
            Document.objects
            .filter(owner=request.user)
            .order_by("-created_at")
        )

        serializer = DocumentListSerializer(documents, many=True)

        return Response(serializer.data, status=status.HTTP_200_OK)
