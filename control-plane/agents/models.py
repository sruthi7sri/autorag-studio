import uuid
import secrets
import hashlib
import os

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


# -------------------------------------------------
# Secure Multi-Tenant Storage Path
# -------------------------------------------------
def document_upload_path(instance, filename):
    ext = filename.split('.')[-1]
    new_filename = f"{uuid.uuid4()}.{ext}"

    org_id = None
    if hasattr(instance.owner, "profile"):
        org_id = instance.owner.profile.org_id

    org_part = f"org_{org_id}" if org_id else "org_unknown"
    user_part = f"user_{instance.owner.id}"
    agent_part = f"agent_{instance.agent.id}"

    return os.path.join(
        org_part,
        user_part,
        agent_part,
        "documents",
        new_filename
    )


# -------------------------------------------------
# UserProfile
# -------------------------------------------------
class UserProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )

    org_id = models.CharField(max_length=64, blank=True, null=True, db_index=True)
    role = models.CharField(max_length=32, default="analyst")
    is_platform_admin = models.BooleanField(default=False)
    mfa_enabled = models.BooleanField(default=False)
    last_login_ip = models.GenericIPAddressField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Profile({self.user.username})"


# -------------------------------------------------
# Agent
# -------------------------------------------------
class Agent(models.Model):

    class Visibility(models.TextChoices):
        PRIVATE = "private", "Private"
        TEAM = "team", "Team"
        ORG = "org", "Organization"

    class SafetyLevel(models.TextChoices):
        LOW = "low", "Low"
        MED = "med", "Medium"
        HIGH = "high", "High"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="agents",
    )

    org_id = models.CharField(max_length=64, blank=True, null=True, db_index=True)
    is_active = models.BooleanField(default=True)

    visibility = models.CharField(
        max_length=16,
        choices=Visibility.choices,
        default=Visibility.PRIVATE,
    )

    allowed_tools = models.JSONField(default=list, blank=True)
    data_access_tags = models.JSONField(default=list, blank=True)

    safety_level = models.CharField(
        max_length=8,
        choices=SafetyLevel.choices,
        default=SafetyLevel.MED,
    )

    api_key_hash = models.CharField(
        max_length=128,
        blank=True,
        null=True,
        unique=True,
    )

    api_key_created_at = models.DateTimeField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["owner", "created_at"]),
            models.Index(fields=["org_id"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.owner.username})"

    def generate_api_key(self) -> str:
        raw_key = secrets.token_urlsafe(32)
        hashed_key = hashlib.sha256(raw_key.encode()).hexdigest()

        self.api_key_hash = hashed_key
        self.api_key_created_at = timezone.now()
        self.save(update_fields=["api_key_hash", "api_key_created_at"])

        return raw_key

    def validate_api_key(self, raw_key: str) -> bool:
        hashed = hashlib.sha256(raw_key.encode()).hexdigest()
        return hashed == self.api_key_hash


# -------------------------------------------------
# Document (STRICT AGENT OWNERSHIP)
# -------------------------------------------------
class Document(models.Model):

    class Status(models.TextChoices):
        UPLOADED = "uploaded", "Uploaded"
        PROCESSING = "processing", "Processing"
        EMBEDDED = "embedded", "Embedded"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="documents",
    )

    # 🔒 STRICT: Document MUST belong to an agent
    agent = models.ForeignKey(
        Agent,
        on_delete=models.CASCADE,
        related_name="documents",
    )

    title = models.CharField(max_length=255, blank=True)

    content_hash = models.CharField(max_length=128, db_index=True)
    mime_type = models.CharField(max_length=128, blank=True)
    size_bytes = models.BigIntegerField(default=0)

    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.UPLOADED,
        db_index=True,
    )

    file = models.FileField(upload_to=document_upload_path)
    extracted_text = models.TextField(blank=True, default="")
    text_extracted_at = models.DateTimeField(blank=True, null=True)
    chunk_count = models.IntegerField(default=0)
    embedding_model = models.CharField(max_length=255, blank=True, default="")
    embedding_dimension = models.IntegerField(default=0)
    embeddings_generated_at = models.DateTimeField(blank=True, null=True)
    processing_error = models.TextField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["agent", "created_at"]),
            models.Index(fields=["agent", "status"]),
            models.Index(fields=["content_hash"]),
        ]

    def __str__(self):
        return self.title or str(self.id)


# -------------------------------------------------
# QueryLog (ENTERPRISE AUDIT READY)
# -------------------------------------------------
class QueryLog(models.Model):

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="query_logs",
    )

    agent = models.ForeignKey(
        Agent,
        on_delete=models.CASCADE,
        related_name="query_logs",
    )

    query_text = models.TextField()

    retrieved_document_ids = models.JSONField(default=list)

    output_text = models.TextField(blank=True)

    latency_ms = models.IntegerField(default=0)

    model_name = models.CharField(max_length=128, blank=True)

    token_usage = models.JSONField(default=dict, blank=True)

    success = models.BooleanField(default=True)
    error_message = models.TextField(blank=True, null=True)

    ip_address = models.GenericIPAddressField(blank=True, null=True)

    trace_id = models.CharField(max_length=128, db_index=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["agent", "created_at"]),
            models.Index(fields=["owner", "created_at"]),
        ]

    def __str__(self):
        return f"QueryLog({self.agent.name}, {self.created_at})"


class QueryFeedback(models.Model):

    class Rating(models.TextChoices):
        THUMBS_UP = "thumbs_up", "Thumbs Up"
        THUMBS_DOWN = "thumbs_down", "Thumbs Down"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="query_feedback",
    )
    query_log = models.OneToOneField(
        QueryLog,
        on_delete=models.CASCADE,
        related_name="feedback",
    )
    rating = models.CharField(max_length=16, choices=Rating.choices)
    comment = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["owner", "created_at"]),
            models.Index(fields=["rating", "created_at"]),
        ]

    def __str__(self):
        return f"QueryFeedback({self.query_log_id}, {self.rating})"


class EmbeddingRebuildAuditLog(models.Model):

    class TriggerSource(models.TextChoices):
        MANUAL = "manual", "Manual"
        AUTOMATION = "automation", "Automation"

    class Status(models.TextChoices):
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="embedding_rebuild_logs",
    )

    agent = models.ForeignKey(
        Agent,
        on_delete=models.CASCADE,
        related_name="embedding_rebuild_logs",
    )

    trigger_source = models.CharField(
        max_length=16,
        choices=TriggerSource.choices,
        default=TriggerSource.MANUAL,
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.RUNNING,
    )
    started_at = models.DateTimeField()
    completed_at = models.DateTimeField(blank=True, null=True)
    idempotency_key = models.CharField(max_length=255, blank=True, default="")
    document_count = models.IntegerField(default=0)
    embedding_count = models.IntegerField(default=0)
    error_message = models.TextField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["agent", "created_at"]),
            models.Index(fields=["owner", "created_at"]),
            models.Index(fields=["status", "created_at"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["agent", "idempotency_key"],
                condition=~Q(idempotency_key=""),
                name="agents_rebuild_unique_agent_idempotency_key",
            ),
        ]

    def __str__(self):
        return f"EmbeddingRebuildAuditLog({self.agent.name}, {self.status})"
