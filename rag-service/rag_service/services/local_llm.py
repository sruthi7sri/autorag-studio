from __future__ import annotations

import json
import urllib.error
import urllib.request

from rag_service.services.exceptions import LocalLLMConnectionError, LocalLLMResponseError
from rag_service.utils.config import get_settings


class OllamaGenerationService:
    """Minimal Ollama-compatible client for local answer generation."""

    def __init__(
        self,
        base_url: str | None = None,
        default_model: str | None = None,
        temperature: float | None = None,
    ) -> None:
        settings = get_settings()
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.default_model = default_model or settings.ollama_model
        self.temperature = settings.ollama_temperature if temperature is None else temperature

    def generate(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model_name: str | None = None,
    ) -> dict[str, object]:
        payload = json.dumps(
            {
                "model": model_name or self.default_model,
                "system": system_prompt,
                "prompt": user_prompt,
                "stream": False,
                "options": {
                    "temperature": self.temperature,
                },
            }
        ).encode("utf-8")

        request = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                body = response.read().decode("utf-8")
        except urllib.error.URLError as exc:
            raise LocalLLMConnectionError(
                "Unable to reach the local Ollama runtime. Start Ollama and verify the configured base URL."
            ) from exc
        except TimeoutError as exc:
            raise LocalLLMConnectionError(
                "The local Ollama runtime did not respond in time."
            ) from exc

        try:
            parsed = json.loads(body)
        except json.JSONDecodeError as exc:
            raise LocalLLMResponseError("The local LLM returned invalid JSON.") from exc

        answer_text = str(parsed.get("response", "")).strip()
        if not answer_text:
            raise LocalLLMResponseError("The local LLM returned an empty response.")

        return {
            "text": answer_text,
            "model": parsed.get("model") or model_name or self.default_model,
            "done": bool(parsed.get("done", False)),
            "done_reason": parsed.get("done_reason"),
            "prompt_eval_count": parsed.get("prompt_eval_count"),
            "eval_count": parsed.get("eval_count"),
            "total_duration": parsed.get("total_duration"),
            "load_duration": parsed.get("load_duration"),
            "prompt_eval_duration": parsed.get("prompt_eval_duration"),
            "eval_duration": parsed.get("eval_duration"),
        }
