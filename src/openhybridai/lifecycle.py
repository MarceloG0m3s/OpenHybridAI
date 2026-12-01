"""Experimental supervised llama-server lifecycle."""

import hashlib
import json
import os
import re
import stat
import subprocess
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

from .cuda_cache import cache_arguments
from .runtime import create_runtime, local_model_name
from .runtime_contract import DispatchRefused, RuntimeAdapterError

_LABEL = "io.openhybridai.lifecycle"
_MODEL_PATH = "/models/model.gguf"
_HEX = re.compile(r"[0-9a-f]{64}")
_UUID = re.compile(r"GPU-[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")
_PCI = re.compile(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}[.][0-7]")


class LifecycleError(RuntimeAdapterError):
    """Lifecycle operation failed; inspect state before attempting another start."""


@dataclass(frozen=True)
class LlamaServerSpec:
    image_id: str
    model_file: str
    model_sha256: str
    model_alias: str
    backend: str
    device: str
    expected_build: str

    def __post_init__(self):
        if not isinstance(self.image_id, str) or not _HEX.fullmatch(self.image_id):
            raise ValueError("An explicit local image ID is required.")
        if not isinstance(self.model_sha256, str) or not _HEX.fullmatch(self.model_sha256):
            raise ValueError("An explicit GGUF SHA-256 is required.")
        if not local_model_name(self.model_alias):
            raise ValueError("An explicit local model alias is required.")
        if (not isinstance(self.model_file, str) or not self.model_file.startswith("/")
                or os.path.normpath(self.model_file) != self.model_file
                or self.model_file.startswith("//") or ":" in self.model_file
                or any(ord(c) < 32 or ord(c) == 127 for c in self.model_file)):
            raise ValueError("An absolute canonical model file is required.")
        if not isinstance(self.expected_build, str) or not re.fullmatch(
                r"b[0-9]{1,12}-[0-9a-fA-F]{6,64}", self.expected_build):
            raise ValueError("An explicit expected llama-server build is required.")
        if not isinstance(self.device, str) or not (
            (self.backend == "cuda" and _UUID.fullmatch(self.device))
            or (self.backend == "vulkan" and _PCI.fullmatch(self.device))
        ):
            raise ValueError("Select a CUDA GPU UUID or Vulkan PCI address explicitly.")


class LlamaServerManager:
    """One supervised instance per manager; no discovery, adoption or auto-restart.

    Caller owns the trusted local Podman environment and directory hierarchy,
    exclusive use of the target GPU, and resource authorization. Keep this
    manager alive until stop succeeds. A process crash may leave an orphan.
    """

    def __init__(self, spec, paths, *, runtime_dir, startup_timeout=240,
                 cuda_cache_enabled=False):
        if not isinstance(spec, LlamaServerSpec):
            raise ValueError("LlamaServerSpec required.")
        if type(startup_timeout) is not int or not 1 <= startup_timeout <= 600:
            raise ValueError("Invalid startup timeout.")
        if type(cuda_cache_enabled) is not bool or (cuda_cache_enabled and spec.backend != "cuda"):
            raise ValueError("Persistent CUDA cache requires an explicit CUDA opt-in.")
        self.cuda_cache_enabled = cuda_cache_enabled
        self.spec = spec
        self.paths = paths
        self.runtime_dir = Path(runtime_dir)
        self.startup_timeout = startup_timeout
        self._lock = threading.Lock()
        self._state = "stopped"
        self._name = None
        self._token = None
        self._directory = None
        self._client = None
        self._container_id = None
        self.last_metrics = None

    @property
    def state(self):
        return self._state

    @property
    def container_name(self):
        return self._name

    def _podman(self, *args, timeout=30, accepted=(0,)):
        try:
            result = subprocess.run(
                ["podman", "--remote=false", *args], capture_output=True,
                text=True, timeout=timeout, check=False,
            )
        except (OSError, subprocess.TimeoutExpired, UnicodeError) as exc:
            raise LifecycleError("Local Podman operation failed or timed out.") from exc
        if result.returncode not in accepted:
            raise LifecycleError("Local Podman operation failed.")
        return result

    def _owned_container(self):
        if self._name is None:
            return None
        result = self._podman("container", "exists", self._name, accepted=(0, 1))
        if result.returncode == 1:
            return None
        result = self._podman("container", "inspect", self._name)
        try:
            records = json.loads(result.stdout)
            if not isinstance(records, list) or len(records) != 1:
                raise ValueError()
            record = records[0]
            cid = record["Id"]
            if not _HEX.fullmatch(cid) or record["Config"]["Labels"][_LABEL] != self._token:
                raise ValueError()
            running = record["State"]["Running"]
            if type(running) is not bool or (self._container_id is not None and cid != self._container_id):
                raise ValueError()
            return cid, running
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LifecycleError("Container ownership could not be verified.") from exc

    def _preflight(self):
        self.paths.require_ready()
        root = self.runtime_dir
        if not root.is_absolute() or root.resolve(strict=True) != root:
            raise LifecycleError("Runtime directory must be canonical and absolute.")
        info = root.stat()
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid()
                or info.st_mode & 0o077 or ":" in str(root)):
            raise LifecycleError("Runtime directory must be private and user-owned.")
        model = Path(self.spec.model_file)
        if (model.resolve(strict=True) != model or not model.is_file()
                or not model.is_relative_to(self.paths.assets_dir.resolve(strict=True))):
            raise LifecycleError("Model must be a regular canonical file inside guarded assets.")
        with model.open("rb") as stream:
            if stream.read(4) != b"GGUF":
                raise LifecycleError("Invalid GGUF signature.")
            stream.seek(0)
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest != self.spec.model_sha256:
            raise LifecycleError("GGUF digest mismatch.")
        if self._podman("info", "--format", "{{.Host.Security.Rootless}}").stdout.strip() != "true":
            raise LifecycleError("Rootless local Podman is required.")
        self._podman("image", "exists", self.spec.image_id)
        if self.spec.backend == "cuda":
            return ["--device", "nvidia.com/gpu=" + self.spec.device], "CUDA0"
        link = Path("/dev/dri/by-path") / ("pci-" + self.spec.device + "-render")
        render = link.resolve(strict=True)
        if (not re.fullmatch(r"/dev/dri/renderD[0-9]+", str(render))
                or not stat.S_ISCHR(render.stat().st_mode)
                or not os.access(render, os.R_OK | os.W_OK)):
            raise LifecycleError("AMD render device unavailable.")
        return ["--device", str(render), "--group-add", "keep-groups"], "Vulkan0"

    def _cleanup(self):
        self._client = None
        try:
            owned = self._owned_container()
            if owned is not None:
                self._podman("rm", "--force", "--time", "10", owned[0], timeout=30)
                if self._owned_container() is not None:
                    raise LifecycleError("Managed container still exists.")
            if self._directory is not None:
                endpoint = self._directory / "llama.sock"
                try:
                    info = endpoint.lstat()
                except FileNotFoundError:
                    pass
                else:
                    if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.geteuid():
                        raise LifecycleError("Unexpected socket entry; manual inspection required.")
                    endpoint.unlink()
                self._directory.rmdir()
        except (OSError, RuntimeError) as exc:
            self._state = "cleanup_failed"
            raise LifecycleError("Cleanup incomplete; retain manager and inspect its container.") from exc
        self._directory = None
        self._name = None
        self._token = None
        self._container_id = None
        self._state = "stopped"

    def start(self, *, before_start):
        """Create, authorize and start one container; return verified metadata."""
        if not callable(before_start):
            raise ValueError("Explicit startup authorization callback required.")
        with self._lock:
            if self._state != "stopped":
                raise LifecycleError("Manager is not stopped.")
            self._state = "starting"
            try:
                devices, backend = self._preflight()
                cache = cache_arguments(self.spec, self.paths) if self.cuda_cache_enabled else []
                self._directory = Path(tempfile.mkdtemp(prefix="ohai-", dir=self.runtime_dir))
                self._token = uuid.uuid4().hex
                self._name = "ohai-llama-" + self._token
                self._client = create_runtime(
                    engine="llama.cpp", socket_path=str(self._directory / "llama.sock"),
                    model_path=_MODEL_PATH, allowed_models=[self.spec.model_alias],
                )
                self._podman(
                    "create", "--name", self._name, "--label", _LABEL + "=" + self._token,
                    "--pull=never", "--network=none", *devices,
                    "--security-opt=label=disable", "--cap-drop=ALL",
                    "--security-opt=no-new-privileges", *cache,
                    "-v", self.spec.model_file + ":" + _MODEL_PATH + ":ro",
                    "-v", str(self._directory) + ":/run/ohai:rw",
                    self.spec.image_id, "--model", _MODEL_PATH,
                    "--alias", self.spec.model_alias, "--host", "/run/ohai/llama.sock",
                    "--device", backend, "--split-mode", "none", "--gpu-layers", "auto",
                    "--ctx-size", "4096", "--threads", "4", "--threads-batch", "4",
                    "--batch-size", "256", "--ubatch-size", "128", "--parallel", "1",
                    "--flash-attn", "auto", "--fit", "on", "--fit-target", "1024",
                    "--cache-ram", "0", "--sleep-idle-seconds", "-1", "--reasoning", "off",
                    "--warmup", "--no-cache-prompt", "--no-ui", "--no-agent",
                    "--no-ui-mcp-proxy", "--cors-origins", "localhost", "--offline",
                )
                owned = self._owned_container()
                if owned is None or owned[1] is not False:
                    raise LifecycleError("Expected a stopped owned container.")
                self._container_id = owned[0]
                self.paths.require_ready()
                before_start()
                self._podman("start", owned[0])
                deadline = time.monotonic() + self.startup_timeout
                while time.monotonic() < deadline:
                    try:
                        report = self._client.status()
                    except RuntimeAdapterError:
                        current = self._owned_container()
                        if current is None or current != (owned[0], True):
                            raise LifecycleError("Managed server exited during startup.")
                        time.sleep(0.5)
                        continue
                    if time.monotonic() >= deadline:
                        raise LifecycleError("Managed server readiness timed out.")
                    if (report["version"] != self.spec.expected_build
                            or self._owned_container() != (owned[0], True)):
                        raise LifecycleError("Managed server identity mismatch.")
                    self._state = "ready"
                    return report
                raise LifecycleError("Managed server readiness timed out.")
            except BaseException as exc:
                self._cleanup()
                if isinstance(exc, OSError):
                    raise LifecycleError("Local lifecycle preflight failed.") from exc
                raise

    def generate(self, prompt, *, before_send):
        """Supervised sequential inference; caller supplies real dispatch authorization."""
        with self._lock:
            if self._state != "ready":
                raise LifecycleError("Managed server is not ready.")
            if not callable(before_send):
                raise ValueError("Explicit generation authorization callback required.")

            self.last_metrics = None
            committed = False

            def authorize():
                nonlocal committed
                self.paths.require_ready()
                if self._owned_container() != (self._container_id, True):
                    raise DispatchRefused(["managed_server_unavailable"])
                before_send()
                committed = True

            try:
                if self._owned_container() != (self._container_id, True):
                    self._state = "execution_uncertain"
                    raise LifecycleError("Managed server is no longer available.")
                answer = self._client.generate(self.spec.model_alias, prompt, before_send=authorize)
                self.last_metrics = getattr(self._client, "last_metrics", None)
                return answer
            except BaseException:
                if committed:
                    self._state = "execution_uncertain"
                raise

    def stop(self):
        """Remove only this manager's labeled container and private socket directory."""
        with self._lock:
            self._cleanup()
