from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.exceptions import ValidationError

from .models import Document
from .serializers import DocumentUploadSerializer, DocumentListSerializer
from .services.document_processing import DocumentProcessor, queue_document_processing

processor = DocumentProcessor()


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
        queue_document_processing(document.id)

        return Response(
            {
                "id": str(document.id),
                "status": document.status,
                "queued_for_processing": True,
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


class DocumentProcessView(APIView):
    """Trigger synchronous extraction/normalization for an uploaded document."""

    permission_classes = [IsAuthenticated]

    def post(self, request, document_id):
        document = Document.objects.filter(id=document_id, owner=request.user).first()
        if not document:
            return Response({"detail": "Document not found."}, status=status.HTTP_404_NOT_FOUND)

        try:
            result = processor.process(document)
        except ValidationError as exc:
            detail = processor._format_error(exc)
            return Response(
                {
                    "status": "failed",
                    "detail": detail,
                    "document_id": str(document.id),
                    "why_resilience": (
                        "Resilient AI systems need clear processing failures so operators know whether the "
                        "problem was missing content, embedding generation, or storage access."
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(result, status=status.HTTP_200_OK)
