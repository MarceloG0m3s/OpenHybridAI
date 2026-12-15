"""Explicit, bounded client for NVIDIA's hosted Nemotron endpoint."""

import http.client
import json
import os
import re
import ssl
import tempfile
from pathlib import Path


WINDOWS = os.name == "nt"
_HOST = "integrate.api.nvidia.com"
_PATH = "/v1/chat/completions"
_MODEL = "nvidia/nemotron-3-ultra-550b-a55b"
_MAX_PROMPT_BYTES = 64 * 1024
_MAX_RESPONSE_BYTES = 1024 * 1024
_MAX_OUTPUT_TOKENS = 512
_KEY_NAME = "NVIDIA_API_KEY"


def _key_file():
    config_home = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")).expanduser()
    return config_home / "openhybridai" / "nvidia.env"


def _read_key_file(path):
    try:
        metadata = path.lstat()
        if (not path.is_file() or path.is_symlink() or metadata.st_mode & 0o077):
            return ""
        content = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError):
        return ""
    for line in content.splitlines():
        name, separator, value = line.partition("=")
        if separator and name.strip() == _KEY_NAME:
            return value.strip()
    return ""


def _api_key():
    if WINDOWS:
        return os.environ.get(_KEY_NAME, "").strip()
    stored = _read_key_file(_key_file())
    return os.environ.get(_KEY_NAME, "").strip() if stored is None else stored


def save_api_key(value):
    """Atomically store a key locally; an empty value disables file/env fallback."""
    if WINDOWS:
        raise OSError("Windows supports environment credentials only.")
    if not isinstance(value, str):
        raise ValueError("API key must be text.")
    key = value.strip()
    if key and (len(key) > 4096 or not re.fullmatch(r"[A-Za-z0-9_-]+", key)):
        raise ValueError("API key has an invalid format.")

    path = _key_file()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(path.parent, 0o700)
    if path.is_symlink():
        raise OSError("API key file must not be a symbolic link.")
    descriptor, temporary = tempfile.mkstemp(prefix=".nvidia-", dir=path.parent)
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as secret_file:
            secret_file.write(f"{_KEY_NAME}={key}\n")
            secret_file.flush()
            os.fsync(secret_file.fileno())
        os.replace(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    except BaseException:
        try:
            os.close(descriptor)
        except OSError:
            pass
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


class NVIDIAAPIError(Exception):
    """Raised with fixed, non-sensitive messages for hosted API failures."""


def configured():
    return bool(_api_key())


def generate(prompt):
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("A non-empty prompt is required.")
    if len(prompt.encode("utf-8")) > _MAX_PROMPT_BYTES:
        raise ValueError("Prompt exceeds the size limit.")
    key = _api_key()
    if (not key or len(key) > 4096
            or any(ord(character) < 33 or ord(character) > 126 for character in key)):
        raise NVIDIAAPIError("NVIDIA API is not configured.")

    payload = json.dumps({
        "model": _MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": _MAX_OUTPUT_TOKENS,
        "stream": False,
    }).encode("utf-8")
    connection = http.client.HTTPSConnection(
        _HOST, timeout=90, context=ssl.create_default_context())
    try:
        connection.request("POST", _PATH, body=payload, headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Connection": "close",
        })
        with connection.getresponse() as response:
            if response.status != 200:
                raise NVIDIAAPIError("NVIDIA API request failed.")
            body = response.read(_MAX_RESPONSE_BYTES + 1)
    except NVIDIAAPIError:
        raise
    except (OSError, http.client.HTTPException, ssl.SSLError) as exc:
        raise NVIDIAAPIError("NVIDIA API is unavailable or timed out.") from exc
    finally:
        connection.close()

    if len(body) > _MAX_RESPONSE_BYTES:
        raise NVIDIAAPIError("NVIDIA API response exceeded the size limit.")
    try:
        result = json.loads(body.decode("utf-8"))
        answer = result["choices"][0]["message"]["content"]
    except (UnicodeDecodeError, json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
        raise NVIDIAAPIError("NVIDIA API returned an invalid response.") from exc
    if not isinstance(answer, str) or not answer.strip() or len(answer) > 64 * 1024:
        raise NVIDIAAPIError("NVIDIA API returned an invalid response.")
    return answer
