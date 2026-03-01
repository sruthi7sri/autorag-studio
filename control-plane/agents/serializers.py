import hashlib
from rest_framework import serializers
from .models import Agent, Document

class AgentSerializer(serializers.ModelSerializer):
    owner = serializers.StringRelatedField(read_only=True)

    allowed_tools = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        allow_empty=True,
        default=list,
    )

    data_access_tags = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        allow_empty=True,
        default=list,
    )
    class Meta:
        model = Agent
        fields = [
            "id",
            "name",
            "description",
            "owner",
            "org_id",
            "is_active",
            "visibility",
            "allowed_tools",
            "data_access_tags",
            "safety_level",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "owner", "created_at", "updated_at"]


class DocumentUploadSerializer(serializers.ModelSerializer):
    """
    Handles document upload.
    Security rule: owner must be server-assigned.
    """
    file = serializers.FileField(write_only=True, required=True)
    agent_id = serializers.UUIDField(write_only=True, required=False)

    class Meta:
        model = Document
        fields = [
            "id",
            "title",
            "classification",
            "agent_id",
            "file",
            "status",
            "created_at",
        ]
        read_only_fields = ["id", "status", "created_at"]

    def validate_agent_id(self, value):
        request = self.context["request"]
        if not Agent.objects.filter(id=value, owner=request.user).exists():
            raise serializers.ValidationError("Invalid agent_id or not owned by user.")
        return value

    def create(self, validated_data):
        request = self.context["request"]
        uploaded_file = validated_data.pop("file")
        agent_id = validated_data.pop("agent_id", None)

        # Compute content hash for dedupe/integrity (sha256)
        hasher = hashlib.sha256()
        for chunk in uploaded_file.chunks():
            hasher.update(chunk)
        content_hash = hasher.hexdigest()

        # Reset file pointer (important because we read chunks above)
        uploaded_file.seek(0)

        doc = Document(
            owner=request.user,
            title=validated_data.get("title", "") or uploaded_file.name,
            classification=validated_data.get("classification", Document.Classification.INTERNAL),
            status=Document.Status.QUEUED,
            source=Document.SourceType.UPLOAD,
            content_hash=content_hash,
            mime_type=getattr(uploaded_file, "content_type", "") or "",
            size_bytes=uploaded_file.size or 0,
        )

        if agent_id:
            doc.agent_id = agent_id

        # Save first to get ID
        doc.save()

        # Store file using Django storage
        doc.file.save(uploaded_file.name, uploaded_file, save=True)

        # Store source_uri for provenance (optional but useful)
        doc.source_uri = doc.file.url  # e.g. /media/documents/abc.pdf
        doc.save(update_fields=["source_uri"])

        return doc


class DocumentListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Document
        fields = [
            "id",
            "title",
            "status",
            "classification",
            "source",
            "source_uri",
            "created_at",
            "updated_at",
        ]

class AgentAPIKeySerializer(serializers.Serializer):
    api_key = serializers.CharField(read_only=True)