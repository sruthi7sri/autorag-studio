import hashlib
from rest_framework import serializers
from .models import Agent, Document, QueryFeedback, QueryLog
from .services.storage import upload_document_to_s3


# -------------------------------------------------
# Agent Serializer
# -------------------------------------------------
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


# -------------------------------------------------
# Document Upload Serializer
# -------------------------------------------------
class DocumentUploadSerializer(serializers.ModelSerializer):
    """
    Secure document upload.
    - Owner is ALWAYS request.user
    - Agent must belong to user
    """

    file = serializers.FileField(write_only=True, required=True)
    agent_id = serializers.UUIDField(write_only=True, required=True)

    class Meta:
        model = Document
        fields = [
            "id",
            "title",
            "agent_id",
            "file",
            "status",
            "created_at",
        ]
        read_only_fields = ["id", "status", "created_at"]

    # 🔐 Validate agent ownership
    def validate_agent_id(self, value):
        request = self.context["request"]

        if not Agent.objects.filter(
            id=value,
            owner=request.user
        ).exists():
            raise serializers.ValidationError(
                "You cannot attach a document to an agent you do not own."
            )

        return value

    # 🔐 Global validation hook (extra safety)
    def validate(self, attrs):
        request = self.context["request"]

        if not request.user or not request.user.is_authenticated:
            raise serializers.ValidationError("Authentication required.")

        return attrs

    def create(self, validated_data):
        request = self.context["request"]
        uploaded_file = validated_data.pop("file")
        agent_id = validated_data.pop("agent_id", None)

        # -------------------------------------------------
        # Compute SHA256 content hash
        # -------------------------------------------------
        hasher = hashlib.sha256()
        for chunk in uploaded_file.chunks():
            hasher.update(chunk)

        content_hash = hasher.hexdigest()

        # Reset pointer after reading chunks
        uploaded_file.seek(0)

        # -------------------------------------------------
        # Create document (owner always server-assigned)
        # -------------------------------------------------
        document = Document.objects.create(
            owner=request.user,
            agent_id=agent_id,
            title=validated_data.get("title") or uploaded_file.name,
            status=Document.Status.UPLOADED,
            content_hash=content_hash,
            mime_type=getattr(uploaded_file, "content_type", "") or "",
            size_bytes=uploaded_file.size or 0,
            file=f"pending/{uploaded_file.name}",
        )

        # -------------------------------------------------
        # Upload to LocalStack S3 and persist metadata in DB
        # -------------------------------------------------
        try:
            bucket, key, _ = upload_document_to_s3(
                agent_id=str(document.agent_id),
                document_id=str(document.id),
                uploaded_file=uploaded_file,
            )
        except serializers.ValidationError:
            document.status = Document.Status.FAILED
            document.save(update_fields=["status", "updated_at"])
            raise

        document.file = f"{bucket}/{key}"
        document.status = Document.Status.UPLOADED
        document.save(update_fields=["file", "status", "updated_at"])

        return document


# -------------------------------------------------
# Document List Serializer
# -------------------------------------------------
class DocumentListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Document
        fields = [
            "id",
            "title",
            "status",
            "file",
            "text_extracted_at",
            "chunk_count",
            "embedding_model",
            "embedding_dimension",
            "embeddings_generated_at",
            "processing_error",
            "created_at",
            "updated_at",
        ]


# -------------------------------------------------
# API Key Serializer
# -------------------------------------------------
class AgentAPIKeySerializer(serializers.Serializer):
    api_key = serializers.CharField(read_only=True)


class EmbeddingRebuildRequestSerializer(serializers.Serializer):
    trigger_source = serializers.ChoiceField(
        choices=("manual", "automation"),
        default="manual",
        required=False,
    )
    idempotency_key = serializers.CharField(
        required=False,
        allow_blank=False,
        max_length=255,
    )


class WebhookEmbeddingRebuildSerializer(serializers.Serializer):
    agent_id = serializers.UUIDField(required=True)
    idempotency_key = serializers.CharField(required=True, allow_blank=False, max_length=255)


class QueryHistorySerializer(serializers.ModelSerializer):
    agent_name = serializers.CharField(source="agent.name", read_only=True)
    feedback_rating = serializers.CharField(source="feedback.rating", read_only=True)
    feedback_comment = serializers.CharField(source="feedback.comment", read_only=True)

    class Meta:
        model = QueryLog
        fields = [
            "id",
            "agent_name",
            "query_text",
            "success",
            "latency_ms",
            "error_message",
            "trace_id",
            "feedback_rating",
            "feedback_comment",
            "created_at",
        ]


class QueryFeedbackSerializer(serializers.ModelSerializer):
    query_log_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = QueryFeedback
        fields = [
            "id",
            "query_log_id",
            "rating",
            "comment",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "query_log_id", "created_at", "updated_at"]


class QueryFeedbackRequestSerializer(serializers.Serializer):
    rating = serializers.ChoiceField(choices=QueryFeedback.Rating.choices)
    comment = serializers.CharField(required=False, allow_blank=True)
