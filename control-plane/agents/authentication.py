import hashlib
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from .models import Agent


class AgentAPIKeyAuthentication(BaseAuthentication):
    def authenticate(self, request):
        api_key = request.headers.get("X-Agent-Key")

        if not api_key:
            return None  # let other auth run

        hashed = hashlib.sha256(api_key.encode()).hexdigest()

        try:
            agent = Agent.objects.get(api_key_hash=hashed, is_active=True)
        except Agent.DoesNotExist:
            raise AuthenticationFailed("Invalid or inactive API key.")

        return (agent.owner, None)
