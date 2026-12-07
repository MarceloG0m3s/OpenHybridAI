"""Local-only Ollama adapter. The configured loopback service must be trusted."""

import http.client
import json
import math
import os
import re
from datetime import datetime, timezone
from urllib.parse import urlsplit

from .inference_metrics import ollama_metrics
from .runtime_contract import (
    DispatchRefused, LocalRuntimeAdapter, RuntimeAdapterError, RuntimeCapabilities,
)

_MAX_RESPONSE = 2 * 1024 * 1024
_MAX_PROMPT = 1024 * 1024
_MAX_RESIDENT_MODELS = 128
_MAX_BYTES = 2**63 - 1
_MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}:[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
_VERSION = re.compile(r"[0-9][A-Za-z0-9.+-]{0,63}")


class OllamaError(RuntimeAdapterError):
    """Raised when the local Ollama service cannot complete a request."""


def local_model_name(name):
    return (isinstance(name, str) and _MODEL.fullmatch(name) is not None
            and not name.lower().endswith((":cloud", "-cloud")))


def _remote(item):
    return bool(item.get("remote_host") or item.get("remote_model"))


def _bounded_integer(value, maximum, minimum=0):
    return value if type(value) is int and minimum <= value <= maximum else None


def _expiry(value):
    if not isinstance(value, str) or len(value) > 64:
        return None
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            return None
        return parsed.astimezone(timezone.utc).isoformat()
    except (ValueError, OverflowError):
        return None


def valid_keep_alive_seconds(value):
    """Bound an explicit per-inference retention request; no zero or indefinite value."""
    return type(value) is int and 1 <= value <= 300


class OllamaClient:
    capabilities = RuntimeCapabilities(
        text_generation=True, read_only_residency=True,
        bounded_keep_alive=True, pre_dispatch_hook=True,
    )

    def __init__(self, base_url=None, timeout=300.0, allowed_models=()):
        raw_url = base_url if base_url is not None else os.environ.get(
            "OLLAMA_HOST", "http://127.0.0.1:11434")
        if not isinstance(raw_url, str) or not raw_url or any(
                char.isspace() or ord(char) < 32 for char in raw_url):
            raise ValueError("Invalid Ollama endpoint.")
        if "://" not in raw_url:
            raw_url = "http://" + raw_url
        parsed = urlsplit(raw_url)
        if (parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "::1"}
                or parsed.username is not None or parsed.password is not None
                or parsed.path not in {"", "/"} or "?" in raw_url or "#" in raw_url):
            raise ValueError("Only literal loopback HTTP Ollama endpoints are allowed.")
        port = parsed.port
        if port is None or not 1 <= port <= 65535:
            raise ValueError("An explicit valid Ollama port is required.")
        if not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or not 0 < timeout <= 600:
            raise ValueError("Ollama timeout must be between 0 and 600 seconds.")
        if not isinstance(allowed_models, (tuple, list)) or not all(
                local_model_name(name) for name in allowed_models):
            raise ValueError("Allowed models must be explicit local name:tag entries.")
        self.host, self.port = parsed.hostname, port
        self.base_url = f"http://{parsed.netloc}"
        self.timeout = timeout
        self.allowed_models = frozenset(allowed_models)
        self.validation_key = None
        self.last_metrics = None

    def _request(self, path, payload=None, *, before_send=None):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        # Direct HTTP connections do not consult proxy variables or follow redirects.
        connection = http.client.HTTPConnection(
            self.host, self.port,
            timeout=self.timeout if path == "/api/generate" else 5.0)
        try:
            if before_send is not None:
                before_send()
            connection.request("GET" if data is None else "POST", path, body=data,
                               headers={"Content-Type": "application/json"})
            with connection.getresponse() as response:
                if response.status != 200:
                    raise OllamaError(f"Ollama returned HTTP {response.status}.")
                body = response.read(_MAX_RESPONSE + 1)
        except (OSError, http.client.HTTPException) as exc:
            raise OllamaError("Local Ollama connection failed or timed out.") from exc
        finally:
            connection.close()
        if len(body) > _MAX_RESPONSE:
            raise OllamaError("Ollama response exceeded the size limit.")
        try:
            result = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise OllamaError("Ollama returned invalid JSON.") from exc
        if not isinstance(result, dict) or result.get("error"):
            raise OllamaError("Ollama returned an unsuccessful response.")
        return result

    def _version(self):
        version = self._request("/api/version").get("version")
        if not isinstance(version, str) or not _VERSION.fullmatch(version):
            raise OllamaError("Ollama returned an invalid version.")
        return version

    def _key(self, version):
        return f"runtime:ollama:{self.base_url}:{version}"

    def _models(self):
        models = self._request("/api/tags").get("models")
        if not isinstance(models, list):
            raise OllamaError("Ollama returned an invalid model list.")
        return [item["name"] for item in models
                if isinstance(item, dict) and local_model_name(item.get("name"))
                and not _remote(item)]

    def status(self):
        version = self._version()
        models = self._models()
        return {"state": "available", "version": version,
                "model_count": len(models), "models": models,
                "authorized_models": sorted(set(models) & self.allowed_models),
                "validation_key": self._key(version),
                "validation_note": "Availability is not proof of inference or GPU execution."}

    def residency(self):
        """Read point-in-time runtime-reported model residency, never generate.

        A resident tag is not proof of model identity, GPU placement or idle
        state. Unknown entries prevent a complete aggregate.
        """
        models = self._request("/api/ps").get("models")
        if not isinstance(models, list) or len(models) > _MAX_RESIDENT_MODELS:
            raise OllamaError("Invalid or oversized resident model list.")
        entries = []
        seen = set()
        omitted = 0
        for item in models:
            if not isinstance(item, dict) or _remote(item):
                omitted += 1
                continue
            name = item.get("name")
            if (not local_model_name(name) or name in seen
                    or ("model" in item and item["model"] != name)):
                omitted += 1
                continue
            seen.add(name)
            size = _bounded_integer(item.get("size"), _MAX_BYTES)
            vram = _bounded_integer(item.get("size_vram"), _MAX_BYTES)
            if size is not None and vram is not None and vram > size:
                vram = None
            entries.append({
                "name": name,
                "authorized": name in self.allowed_models,
                "size_bytes": size,
                "vram_bytes": vram,
                "expires_at": _expiry(item.get("expires_at")),
                "context_length": _bounded_integer(item.get("context_length"), 2**31 - 1, 1),
            })
        total = None
        if not omitted and all(e["vram_bytes"] is not None for e in entries):
            total = _bounded_integer(sum(e["vram_bytes"] for e in entries), _MAX_BYTES)
        partial = omitted or total is None or any(
            any(e[key] is None for key in ("size_bytes", "vram_bytes", "expires_at", "context_length"))
            for e in entries
        )
        return {"state": "partial" if partial else "available",
                "reported_model_count": len(models), "omitted_model_count": omitted,
                "models": entries, "total_reported_vram_bytes": total}

    def generate(self, model: str, prompt: str, *, before_send=None,
                 keep_alive_seconds=None, num_ctx=None, num_predict=None) -> str:
        self.validation_key = None
        self.last_metrics = None
        if keep_alive_seconds is not None and not valid_keep_alive_seconds(keep_alive_seconds):
            raise ValueError("keep_alive_seconds must be an integer from 1 to 300.")
        if num_ctx is not None and (type(num_ctx) is not int or not 256 <= num_ctx <= 32768):
            raise ValueError("num_ctx must be an integer from 256 to 32768.")
        if num_predict is not None and (type(num_predict) is not int or not 1 <= num_predict <= 2048):
            raise ValueError("num_predict must be an integer from 1 to 2048.")
        if not local_model_name(model):
            raise ValueError("An explicit local model name:tag is required.")
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("A non-empty prompt is required.")
        if len(prompt.encode("utf-8")) > _MAX_PROMPT:
            raise ValueError("Prompt exceeds the size limit.")
        if model not in self.allowed_models:
            raise ValueError("Model is not explicitly authorized.")
        version = self._version()
        if model not in self._models():
            raise OllamaError("Authorized model is not installed locally.")
        info = self._request("/api/show", {"model": model})
        details = info.get("details")
        if (_remote(info) or not isinstance(details, dict)
                or details.get("format") != "gguf"):
            raise OllamaError("Model metadata does not identify a local GGUF model.")
        payload = {"model": model, "prompt": prompt, "stream": False}
        options = {}
        if num_ctx is not None:
            options["num_ctx"] = num_ctx
        if num_predict is not None:
            options["num_predict"] = num_predict
        if options:
            payload["options"] = options
        if keep_alive_seconds is not None:
            payload["keep_alive"] = keep_alive_seconds
        if before_send is None:
            result = self._request("/api/generate", payload)
        else:
            result = self._request("/api/generate", payload, before_send=before_send)
        response = result.get("response")
        if (_remote(result) or result.get("done") is not True
                or result.get("model") != model
                or not isinstance(response, str) or not response.strip()):
            raise OllamaError("Ollama did not return a completed local text response.")
        self.last_metrics = ollama_metrics(result)
        self.validation_key = self._key(version)
        return response


def create_runtime(*, engine: str = "ollama", base_url=None, timeout=300.0,
                   allowed_models=(), model_path=None, socket_path=None) -> LocalRuntimeAdapter:
    """Select an implemented local adapter; reject unknown engines explicitly.

    The public configuration still selects Ollama only. Experimental
    llama.cpp construction requires an explicit endpoint and GGUF path.
    No plugin loading, external endpoint discovery or fallback is performed.
    """
    if engine == "ollama":
        if model_path is not None or socket_path is not None:
            raise ValueError("model_path and socket_path are not supported by the Ollama adapter.")
        return OllamaClient(base_url=base_url, timeout=timeout, allowed_models=allowed_models)
    if engine == "llama.cpp":
        from .llama_cpp import LlamaCppClient
        return LlamaCppClient(base_url=base_url, timeout=timeout,
                              allowed_models=allowed_models, model_path=model_path,
                              socket_path=socket_path)
    raise ValueError("Unsupported local runtime engine.")
