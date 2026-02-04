from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from .models import Document
from .serializers import DocumentUploadSerializer, DocumentListSerializer


class DocumentUploadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = DocumentUploadSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        doc = serializer.save()
        return Response(
            {
                "id": str(doc.id),
                "status": doc.status,
                "created_at": doc.created_at,
            },
            status=status.HTTP_201_CREATED,
        )


class DocumentListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        qs = Document.objects.filter(owner=request.user).order_by("-created_at")
        data = DocumentListSerializer(qs, many=True).data
        return Response(data, status=status.HTTP_200_OK)
