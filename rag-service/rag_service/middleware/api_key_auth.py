import json
import urllib.error
import urllib.request

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from rag_service.utils.config import get_settings


class AgentAPIKeyMiddleware(BaseHTTPMiddleware):
    """Protect query endpoints with control-plane validated agent API keys."""

    def __init__(self, app):
        super().__init__(app)
        self.settings = get_settings()

    async def dispatch(self, request, call_next):
        protected_prefixes = (
            f"{self.settings.api_prefix}/query",
            f"{self.settings.api_prefix}/retrieve",
        )
        if not request.url.path.startswith(protected_prefixes):
            return await call_next(request)

        # Let CORS middleware handle browser preflight requests before auth checks.
        if request.method.upper() == "OPTIONS":
            return await call_next(request)

        raw_key = request.headers.get(self.settings.api_key_header)
        if not raw_key:
            return JSONResponse(
                {"detail": "Agent API key required"},
                status_code=401,
            )

        agent_payload = self._validate_with_control_plane(raw_key)
        if not agent_payload or agent_payload.get("status") != "ok":
            return JSONResponse(
                {"detail": "Invalid API key"},
                status_code=401,
            )

        request.state.agent = agent_payload
        return await call_next(request)

    def _validate_with_control_plane(self, raw_key: str) -> dict | None:
        req = urllib.request.Request(
            self.settings.control_plane_validate_url,
            data=b"{}",
            headers={
                "Content-Type": "application/json",
                self.settings.api_key_header: raw_key,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as response:
                if response.status != 200:
                    return None
                body = response.read().decode("utf-8")
                return json.loads(body)
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError):
            return None
