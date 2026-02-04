import uuid
from django.conf import settings
from django.db import models


# -----------------------------
# User extension
# -----------------------------
class UserProfile(models.Model):
    """
    Extends Django's built-in User without replacing auth.
    WHY: keeps auth stable, adds platform-specific metadata.
    """
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )

    org_id = models.CharField(
        max_length=64,
        blank=True,
        null=True,
        db_index=True,
        help_text="Future org/tenant identifier (optional for now).",
    )

    role = models.CharField(
        max_length=32,
        default="analyst",
        help_text="RBAC role (admin/operator/analyst).",
    )

    is_platform_admin = models.BooleanField(
        default=False,
        help_text="Extra privileges for internal ops staff.",
    )

    mfa_enabled = models.BooleanField(
        default=False,
        help_text="Security posture flag (future integration).",
    )

    last_login_ip = models.GenericIPAddressField(
        blank=True,
        null=True,
        help_text="Audit/anomaly detection for privileged accounts.",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"Profile({self.user.username})"


# -----------------------------
# Agent
# -----------------------------
class Agent(models.Model):
    """
    Agent = logical AI unit (tenant scoped).
    """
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

    org_id = models.CharField(
        max_length=64,
        blank=True,
        null=True,
        db_index=True,
        help_text="Optional org scope for future multi-tenant org support.",
    )

    is_active = models.BooleanField(default=True)

    visibility = models.CharField(
        max_length=16,
        choices=Visibility.choices,
        default=Visibility.PRIVATE,
        help_text="Sharing scope without copying data.",
    )

    allowed_tools = models.JSONField(
        default=list,
        blank=True,
        help_text="Whitelisted tool names this agent can call.",
    )

    data_access_tags = models.JSONField(
        default=list,
        blank=True,
        help_text="Tags used to restrict what docs can be retrieved.",
    )

    safety_level = models.CharField(
        max_length=8,
        choices=SafetyLevel.choices,
        default=SafetyLevel.MED,
        help_text="Risk profile for governance / alerts.",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["owner", "created_at"]),
            models.Index(fields=["org_id"]),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.owner.username})"


# -----------------------------
# Document
# -----------------------------
class Document(models.Model):
    """
    Document = source material to ingest and retrieve from.
    """
    class SourceType(models.TextChoices):
        UPLOAD = "upload", "Upload"
        S3 = "s3", "S3"
        URL = "url", "URL"
        DB = "db", "Database"

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        PROCESSED = "processed", "Processed"
        FAILED = "failed", "Failed"

    class Classification(models.TextChoices):
        PUBLIC = "public", "Public"
        INTERNAL = "internal", "Internal"
        CONFIDENTIAL = "confidential", "Confidential"
        RESTRICTED = "restricted", "Restricted"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="documents",
    )

    agent = models.ForeignKey(
        "Agent",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="documents",
        help_text="Optional: document scoped to a single agent.",
    )

    source = models.CharField(
        max_length=16,
        choices=SourceType.choices,
        default=SourceType.UPLOAD,
    )

    source_uri = models.TextField(
        blank=True,
        null=True,
        help_text="Provenance pointer (S3 URI / URL / DB reference).",
    )

    title = models.CharField(max_length=255, blank=True)
    content_hash = models.CharField(
        max_length=128,
        db_index=True,
        help_text="Deduplication + integrity check (sha256 recommended).",
    )

    mime_type = models.CharField(max_length=128, blank=True)
    size_bytes = models.BigIntegerField(default=0)

    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.QUEUED,
        db_index=True,
    )

    classification = models.CharField(
        max_length=16,
        choices=Classification.choices,
        default=Classification.INTERNAL,
        db_index=True,
        help_text="Security policy enforcement / access control.",
    )

    retention_until = models.DateField(
        blank=True,
        null=True,
        help_text="Optional retention policy: auto-delete after this date.",
    )

    # Optional RAG metadata (safe to add now)
    vector_index_id = models.CharField(max_length=128, blank=True, null=True)
    chunk_count = models.IntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    file = models.FileField(upload_to="documents/", blank=True, null=True)


    class Meta:
        indexes = [
            models.Index(fields=["owner", "created_at"]),
            models.Index(fields=["agent", "status"]),
            models.Index(fields=["content_hash"]),
        ]

    def __str__(self) -> str:
        label = self.title or str(self.id)
        return f"Document({label})"


# -----------------------------
# QueryLog
# -----------------------------
class QueryLog(models.Model):
    """
    QueryLog = per-request observability and provenance for RAG.
    """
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

    document_ids = models.JSONField(
        default=list,
        blank=True,
        help_text="Retrieved doc IDs/chunk IDs for explainability.",
    )

    input_text = models.TextField()
    output_text = models.TextField(blank=True)

    model = models.CharField(
        max_length=128,
        blank=True,
        help_text="LLM model name/version used for this response.",
    )

    latency_ms = models.IntegerField(default=0)
    token_usage = models.JSONField(
        default=dict,
        blank=True,
        help_text="Token usage/cost metadata (prompt/completion/total).",
    )

    trace_id = models.CharField(
        max_length=128,
        blank=True,
        db_index=True,
        help_text="Correlates with logs across services.",
    )

    safety_flags = models.JSONField(
        default=dict,
        blank=True,
        help_text="Policy violations / content filters / warnings.",
    )

    is_sensitive = models.BooleanField(
        default=False,
        help_text="Mark if inputs/outputs contain sensitive text.",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["owner", "created_at"]),
            models.Index(fields=["agent", "created_at"]),
            models.Index(fields=["trace_id"]),
        ]

    def __str__(self) -> str:
        return f"QueryLog({self.agent.name}, {self.created_at})"
