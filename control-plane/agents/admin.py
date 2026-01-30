from django.contrib import admin
from .models import UserProfile, Agent, Document, QueryLog


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "org_id", "role", "is_platform_admin", "mfa_enabled", "created_at")
    list_filter = ("role", "is_platform_admin", "mfa_enabled")
    search_fields = ("user__username", "user__email", "org_id")


@admin.register(Agent)
class AgentAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "visibility", "safety_level", "is_active", "created_at")
    list_filter = ("visibility", "safety_level", "is_active")
    search_fields = ("name", "owner__username", "org_id")


@admin.register(QueryLog)
class QueryLogAdmin(admin.ModelAdmin):
    list_display = ("agent", "owner", "model", "latency_ms", "is_sensitive", "created_at")
    list_filter = ("is_sensitive", "model")
    search_fields = ("agent__name", "owner__username", "trace_id")

@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "agent", "status", "classification", "size_bytes", "created_at")
    list_filter = ("status", "classification", "source")
    search_fields = ("title", "source_uri", "content_hash", "owner__username")
    readonly_fields = ("content_hash", "source_uri", "size_bytes", "mime_type", "created_at", "updated_at")