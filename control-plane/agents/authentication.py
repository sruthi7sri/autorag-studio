import hashlib
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from django.utils import timezone
from .models import Agent, QueryLog


class AgentAPIKeyAuthentication(BaseAuthentication):

    def authenticate(self, request):
        api_key = request.headers.get("X-Agent-Key")

        if not api_key:
            raise AuthenticationFailed("Agent API key required")

        hashed = hashlib.sha256(api_key.encode()).hexdigest()

        try:
            agent = Agent.objects.get(api_key_hash=hashed, is_active=True)
        except Agent.DoesNotExist:
            # 🔒 Log failed attempt safely
            QueryLog.objects.create(
                agent=Agent.objects.filter(is_active=False).first(),  # placeholder fallback
                owner=None,
                query_text="INVALID API KEY ATTEMPT",
                latency_ms=0,
                success=False,
                error_message="Invalid API key",
                trace_id="invalid_key",
            )

            raise AuthenticationFailed("Invalid API key")

        # Attach agent to request
        request.agent = agent

        return (agent.owner, None)