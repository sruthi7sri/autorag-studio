import uuid
import secrets
import hashlib

from django.conf import settings
from django.db import models
from django.utils import timezone


# -----------------------------
# User extension
# -----------------------------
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


# -----------------------------
# Agent
# -----------------------------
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

    # 🔐 API KEY (HASHED)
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

    # -----------------------------
    # API KEY METHODS
    # -----------------------------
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


# -----------------------------
# Document
# -----------------------------
class Document(models.Model):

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
        Agent,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="documents",
    )

    source = models.CharField(
        max_length=16,
        choices=SourceType.choices,
        default=SourceType.UPLOAD,
    )

    source_uri = models.TextField(blank=True, null=True)
    title = models.CharField(max_length=255, blank=True)

    content_hash = models.CharField(max_length=128, db_index=True)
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
    )

    file = models.FileField(upload_to="documents/", blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["owner", "created_at"]),
            models.Index(fields=["agent", "status"]),
            models.Index(fields=["content_hash"]),
        ]

    def __str__(self):
        return self.title or str(self.id)


# -----------------------------
# QueryLog
# -----------------------------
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

    document_ids = models.JSONField(default=list, blank=True)
    input_text = models.TextField()
    output_text = models.TextField(blank=True)

    model = models.CharField(max_length=128, blank=True)
    latency_ms = models.IntegerField(default=0)
    token_usage = models.JSONField(default=dict, blank=True)

    trace_id = models.CharField(max_length=128, blank=True, db_index=True)
    safety_flags = models.JSONField(default=dict, blank=True)
    is_sensitive = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"QueryLog({self.agent.name})"
