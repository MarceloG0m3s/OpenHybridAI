"""Private, opt-in CUDA compilation cache for trusted local managed containers.

No eviction, arbitrary mounts, downloads or cross-process locking. Cache
files are trusted executable-code artifacts, not an authenticated store.
"""

import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
from pathlib import Path

from .runtime_contract import RuntimeAdapterError

CACHE_MAX_BYTES = 4 * 1024**3
_MIN_FREE_BYTES = CACHE_MAX_BYTES + 1024**3


class CudaCacheError(RuntimeAdapterError):
    """Cache preparation failed; do not start with a different configuration."""


def _driver_version(device):
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=uuid,driver_version",
             "--format=csv,noheader,nounits", "--id=" + device],
            capture_output=True, text=True, timeout=5, check=True)
        fields = [field.strip() for field in result.stdout.strip().split(",")]
        if (len(fields) != 2 or fields[0].lower() != device.lower()
                or not re.fullmatch(r"[0-9]{1,8}(?:[.][0-9]{1,8}){1,3}", fields[1])):
            raise CudaCacheError("CUDA cache driver identity unavailable.")
        return fields[1]
    except (OSError, subprocess.SubprocessError, UnicodeError) as exc:
        raise CudaCacheError("CUDA cache driver identity unavailable.") from exc


def _private_directory(path):
    try:
        path.mkdir(mode=0o700)
    except FileExistsError:
        pass
    info = path.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) != 0o700
            or path.resolve(strict=True) != path):
        raise CudaCacheError("CUDA cache directory must be canonical, private and user-owned.")


def _validate_tree(path):
    """Reject links, special entries and foreign/writable-by-other files."""
    device = path.stat().st_dev
    pending = [path]
    while pending:
        for entry in pending.pop().iterdir():
            info = entry.lstat()
            if (info.st_dev != device or info.st_uid != os.geteuid()
                    or info.st_mode & 0o022):
                raise CudaCacheError("Unsafe CUDA cache entry.")
            if stat.S_ISDIR(info.st_mode):
                pending.append(entry)
            elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise CudaCacheError("Unsafe CUDA cache entry.")


def cache_arguments(spec, paths):
    """Prepare an isolated cache and return fixed Podman create arguments."""
    if spec.backend != "cuda":
        raise CudaCacheError("Persistent CUDA cache requires CUDA.")
    paths.require_ready("state")
    driver = _driver_version(spec.device)
    key = hashlib.sha256(json.dumps(
        ["v1", spec.device.lower(), driver, spec.image_id, spec.expected_build],
        separators=(",", ":")).encode("ascii")).hexdigest()
    try:
        state = Path(paths.state_dir)
        if (not state.is_absolute() or state.resolve(strict=True) != state
                or not state.is_dir() or ":" in str(state)
                or any(ord(c) < 32 or ord(c) == 127 for c in str(state))):
            raise CudaCacheError("CUDA cache requires an existing canonical state directory.")
        if shutil.disk_usage(state).free < _MIN_FREE_BYTES:
            raise CudaCacheError("Insufficient free disk space for CUDA cache.")
        root = state / "cuda-cache"
        _private_directory(root)
        directory = root / key
        _private_directory(directory)
        _validate_tree(directory)
        paths.require_ready("state")
        return ["--env", "CUDA_CACHE_DISABLE=0",
                "--env", "CUDA_CACHE_PATH=/cuda-cache",
                "--env", "CUDA_CACHE_MAXSIZE=" + str(CACHE_MAX_BYTES),
                "-v", str(directory) + ":/cuda-cache:rw"]
    except OSError as exc:
        raise CudaCacheError("CUDA cache directory unavailable.") from exc
