"""Experimental direct llama-server client, not yet exposed by API or CLI.

The operator must run a trusted offline single-model server with an explicit
GGUF path, alias, one slot and sleep disabled. Metadata is self-reported,
not proof of file identity, offline isolation, GPU placement or a lease.
"""

import hashlib
import http.client
import json
import math
import os
import re
import socket
import stat
from pathlib import PurePosixPath
from urllib.parse import urlsplit

from .inference_metrics import llama_metrics
from .runtime import local_model_name
from .runtime_contract import RuntimeAdapterError, RuntimeCapabilities

_MAX_RESPONSE = 2 * 1024 * 1024
_MAX_PROMPT = 1024 * 1024
_MAX_TOKENS = 256
_GENERATION_PATH = "/v1/chat/completions"
_BUILD = re.compile(r"b[0-9]{1,12}-[0-9a-fA-F]{6,64}")


def _validate_socket_path(path):
    if (not isinstance(path, str) or not path.startswith("/")
            or path.startswith("//") or not path.endswith(".sock")
            or any(ord(c) < 32 or ord(c) == 127 for c in path)
            or os.path.normpath(path) != path):
        raise ValueError("An absolute canonical Unix socket path is required.")
    if len(os.fsencode(path)) > 107:
        raise ValueError("Unix socket path is too long.")
    if not hasattr(socket, "AF_UNIX") or not hasattr(os, "geteuid"):
        raise ValueError("Unix socket transport is unsupported on this platform.")
    return path


class _UnixHTTPConnection(http.client.HTTPConnection):
    """HTTP over a filesystem Unix socket; never opens a TCP connection."""

    def __init__(self, socket_path, *, timeout):
        super().__init__("localhost", timeout=timeout)
        self.socket_path = socket_path

    def connect(self):
        path = self.socket_path
        parent = os.path.dirname(path)
        if os.path.realpath(path) != path:
            raise OSError("Unix socket path must not contain symlinks.")
        directory = os.lstat(parent)
        endpoint = os.lstat(path)
        uid = os.geteuid()
        if (not stat.S_ISDIR(directory.st_mode) or directory.st_uid != uid
                or directory.st_mode & 0o077
                or not stat.S_ISSOCK(endpoint.st_mode) or endpoint.st_uid != uid):
            raise OSError("Unix socket must be owned by the user in a private directory.")
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            sock.settimeout(self.timeout)
            sock.connect(path)
        except BaseException:
            sock.close()
            raise
        self.sock = sock


class LlamaCppClient:
    capabilities = RuntimeCapabilities(
        text_generation=True, read_only_residency=False,
        bounded_keep_alive=False, pre_dispatch_hook=True,
    )

    def __init__(self, *, base_url=None, socket_path=None, allowed_models,
                 model_path, timeout=300.0):
        self.socket_path = None
        if socket_path is not None:
            if base_url is not None:
                raise ValueError("Choose exactly one llama-server transport.")
            self.socket_path = _validate_socket_path(socket_path)
            self.host, self.port = None, None
            self.base_url = "unix://" + self.socket_path
        else:
            if not isinstance(base_url, str) or not base_url or any(
                    c.isspace() or ord(c) < 32 or ord(c) == 127 for c in base_url):
                raise ValueError("An explicit local llama-server endpoint is required.")
            if "://" not in base_url:
                base_url = "http://" + base_url
            parsed = urlsplit(base_url)
            if (parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "::1"}
                    or parsed.username is not None or parsed.password is not None
                    or parsed.path not in {"", "/"} or "?" in base_url or "#" in base_url
                    or parsed.port is None or not 1 <= parsed.port <= 65535):
                raise ValueError("Only literal loopback HTTP llama-server endpoints are allowed.")
            self.host, self.port = parsed.hostname, parsed.port
            self.base_url = f"http://{parsed.netloc}"
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or not 0 < timeout <= 600:
            raise ValueError("Invalid llama-server timeout.")
        if (not isinstance(allowed_models, (list, tuple)) or len(allowed_models) != 1
                or not local_model_name(allowed_models[0])):
            raise ValueError("Exactly one explicit local model alias is required.")
        if (not isinstance(model_path, str) or not 1 <= len(model_path) <= 4096
                or any(ord(c) < 32 or ord(c) == 127 for c in model_path)
                or not model_path.startswith("/") or model_path.startswith("//")
                or "\\" in model_path or ".." in PurePosixPath(model_path).parts
                or PurePosixPath(model_path).suffix.lower() != ".gguf"):
            raise ValueError("An explicit absolute server-side GGUF path is required.")
        self.timeout = timeout
        self.model = allowed_models[0]
        self.allowed_models = frozenset(allowed_models)
        self.model_path = model_path
        self.validation_key = None
        self.last_metrics = None

    def _request(self, path, payload=None, *, before_send=None):
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        timeout = self.timeout if path == _GENERATION_PATH else 5.0
        if self.socket_path is None:
            conn = http.client.HTTPConnection(self.host, self.port, timeout=timeout)
        else:
            conn = _UnixHTTPConnection(self.socket_path, timeout=timeout)
        try:
            if before_send is not None:
                before_send()
            conn.request("GET" if body is None else "POST", path, body=body,
                         headers={"Content-Type": "application/json"})
            with conn.getresponse() as response:
                if response.status != 200:
                    raise RuntimeAdapterError(f"llama-server returned HTTP {response.status}.")
                data = response.read(_MAX_RESPONSE + 1)
        except (OSError, http.client.HTTPException) as exc:
            raise RuntimeAdapterError("Local llama-server connection failed or timed out.") from exc
        finally:
            conn.close()
        if len(data) > _MAX_RESPONSE:
            raise RuntimeAdapterError("llama-server response exceeded the size limit.")
        try:
            result = json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise RuntimeAdapterError("llama-server returned invalid JSON.") from exc
        if not isinstance(result, dict) or "error" in result:
            raise RuntimeAdapterError("llama-server returned an unsuccessful response.")
        return result

    def _key(self, build):
        identity = json.dumps([self.model, self.model_path], ensure_ascii=True)
        suffix = hashlib.sha256(identity.encode("ascii")).hexdigest()
        endpoint = self.base_url
        if self.socket_path is not None:
            path_hash = hashlib.sha256(os.fsencode(self.socket_path)).hexdigest()
            endpoint = f"unix:sha256:{path_hash}"
        return f"runtime:llama.cpp:{endpoint}:{build}:{suffix}"

    def status(self):
        if self._request("/health").get("status") != "ok":
            raise RuntimeAdapterError("llama-server is not ready.")
        props = self._request("/props")
        build = props.get("build_info")
        if (not isinstance(build, str) or _BUILD.fullmatch(build) is None
                or props.get("model_path") != self.model_path
                or type(props.get("total_slots")) is not int or props["total_slots"] != 1
                or props.get("is_sleeping") is not False):
            raise RuntimeAdapterError("llama-server properties do not match the authorized awake single-model server.")
        models = self._request("/v1/models").get("data")
        if (not isinstance(models, list) or len(models) != 1
                or not isinstance(models[0], dict) or models[0].get("id") != self.model
                or "status" in models[0] or not isinstance(models[0].get("meta"), dict)
                or not models[0]["meta"]):
            raise RuntimeAdapterError("llama-server model inventory does not match the authorized model.")
        return {"state": "available", "version": build, "model_count": 1,
                "models": [self.model], "authorized_models": [self.model],
                "validation_key": self._key(build),
                "validation_note": "Availability is not proof of inference, model digest or GPU execution."}

    def residency(self):
        raise RuntimeAdapterError("Normalized model residency is not supported by this adapter.")

    def generate(self, model, prompt, *, before_send=None, keep_alive_seconds=None):
        self.validation_key = None
        self.last_metrics = None
        if keep_alive_seconds is not None:
            raise ValueError("Explicit keep-alive is not supported by llama.cpp.")
        if not callable(before_send):
            raise ValueError("Experimental llama.cpp generation requires a pre-send authorization hook.")
        if not isinstance(model, str) or model not in self.allowed_models:
            raise ValueError("Model is not explicitly authorized.")
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("A non-empty prompt is required.")
        try:
            prompt_size = len(prompt.encode("utf-8"))
        except UnicodeEncodeError as exc:
            raise ValueError("Prompt is not valid UTF-8.") from exc
        if prompt_size > _MAX_PROMPT:
            raise ValueError("Prompt exceeds the size limit.")
        status = self.status()
        result = self._request(_GENERATION_PATH, {
            "model": model, "messages": [{"role": "user", "content": prompt}],
            "stream": False, "max_tokens": _MAX_TOKENS,
        }, before_send=before_send)
        choices = result.get("choices")
        if (result.get("object") != "chat.completion" or result.get("model") != model
                or not isinstance(choices, list) or len(choices) != 1
                or not isinstance(choices[0], dict)
                or choices[0].get("finish_reason") != "stop"):
            raise RuntimeAdapterError("llama-server did not return a completed local text response.")
        message = choices[0].get("message")
        if (not isinstance(message, dict) or message.get("role") != "assistant"
                or message.get("tool_calls") or message.get("function_call")
                or not isinstance(message.get("content"), str) or not message["content"].strip()):
            raise RuntimeAdapterError("llama-server did not return a completed local text response.")
        self.last_metrics = llama_metrics(result)
        self.validation_key = status["validation_key"]
        return message["content"]
