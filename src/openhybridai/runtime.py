"""Local Ollama adapter. It never downloads models or contacts remote hosts."""

import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


class OllamaError(RuntimeError):
    """Raised when the local Ollama service cannot complete a request."""


class OllamaClient:
    def __init__(self, base_url=None, timeout=5.0):
        raw_url = base_url or os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
        if "://" not in raw_url:
            raw_url = "http://" + raw_url
        parsed = urlsplit(raw_url)
        if parsed.scheme not in {"http", "https"}:
            raise ValueError("Ollama URL must use HTTP or HTTPS.")
        if parsed.hostname not in {"localhost", "127.0.0.1", "::1"}:
            raise ValueError("Only a loopback Ollama endpoint is allowed in this MVP.")
        if parsed.username or parsed.password or parsed.path not in {"", "/"}:
            raise ValueError("Ollama URL must not contain credentials or a path.")
        self.base_url = f"{parsed.scheme}://{parsed.netloc}"
        self.timeout = timeout

    def _request(self, path, payload=None):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request = Request(
            self.base_url + path,
            data=data,
            headers={"Content-Type": "application/json"},
            method="GET" if data is None else "POST",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                body = response.read(2 * 1024 * 1024)
        except HTTPError as exc:
            raise OllamaError(f"Ollama returned HTTP {exc.code}.") from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise OllamaError("Cannot reach local Ollama at " + self.base_url) from exc
        try:
            result = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise OllamaError("Ollama returned an invalid JSON response.") from exc
        if not isinstance(result, dict):
            raise OllamaError("Ollama returned an unexpected response.")
        return result

    def status(self):
        version = self._request("/api/version")
        tags = self._request("/api/tags")
        models = tags.get("models", [])
        return {
            "state": "available",
            "version": version.get("version"),
            "model_count": len(models) if isinstance(models, list) else 0,
            "models": [
                item.get("name")
                for item in models
                if isinstance(item, dict) and item.get("name")
            ],
            "validation_note": (
                "API availability alone does not validate inference. "
                "A successful local inference is recorded separately in the capability registry."
            ),
        }

    def generate(self, model: str, prompt: str) -> str:
        if not model.strip():
            raise ValueError("A model name is required.")
        if not prompt.strip():
            raise ValueError("A non-empty prompt is required.")
        result = self._request(
            "/api/generate", {"model": model, "prompt": prompt, "stream": False}
        )
        response = result.get("response")
        if not isinstance(response, str):
            raise OllamaError("Ollama response did not contain generated text.")
        return response
