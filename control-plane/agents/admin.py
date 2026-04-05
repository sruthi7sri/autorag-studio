from django.contrib import admin
from .models import Agent, Document, EmbeddingRebuildAuditLog, QueryFeedback, QueryLog, UserProfile


# -----------------------------
# UserProfile Admin
# -----------------------------
@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "org_id", "role", "is_platform_admin", "mfa_enabled", "created_at")
    list_filter = ("role", "is_platform_admin", "mfa_enabled")
    search_fields = ("user__username", "user__email", "org_id")


# -----------------------------
# Agent Admin
# -----------------------------
@admin.register(Agent)
class AgentAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "visibility", "safety_level", "is_active", "created_at")
    list_filter = ("visibility", "safety_level", "is_active")
    search_fields = ("name", "owner__username", "org_id")


# -----------------------------
# Document Admin (UPDATED FOR DAY 4 MODEL)
# -----------------------------
@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "title",
        "owner",
        "agent",
        "status",
        "chunk_count",
        "embedding_dimension",
        "size_bytes",
        "text_extracted_at",
        "created_at",
    )
    list_filter = ("status", "agent")
    search_fields = ("title", "content_hash", "owner__username")
    readonly_fields = (
        "content_hash",
        "size_bytes",
        "extracted_text",
        "text_extracted_at",
        "chunk_count",
        "embedding_model",
        "embedding_dimension",
        "embeddings_generated_at",
        "processing_error",
        "created_at",
        "updated_at",
    )


# -----------------------------
# QueryLog Admin (UPDATED FOR DAY 4 MODEL)
# -----------------------------
@admin.register(QueryLog)
class QueryLogAdmin(admin.ModelAdmin):
    list_display = ("id", "agent", "owner", "latency_ms", "success", "created_at")
    list_filter = ("success", "agent")
    search_fields = ("agent__name", "owner__username", "query_text", "trace_id")


@admin.register(QueryFeedback)
class QueryFeedbackAdmin(admin.ModelAdmin):
    list_display = ("id", "query_log", "owner", "rating", "created_at", "updated_at")
    list_filter = ("rating",)
    search_fields = ("query_log__query_text", "owner__username", "comment")


@admin.register(EmbeddingRebuildAuditLog)
class EmbeddingRebuildAuditLogAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "agent",
        "owner",
        "trigger_source",
        "idempotency_key",
        "status",
        "document_count",
        "embedding_count",
        "started_at",
        "completed_at",
    )
    list_filter = ("status", "trigger_source", "agent")
    search_fields = ("agent__name", "owner__username", "error_message", "idempotency_key")
    readonly_fields = ("started_at", "completed_at", "created_at")
