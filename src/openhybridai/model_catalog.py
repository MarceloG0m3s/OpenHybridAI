"""Curated no-cost Ollama models and bounded local pull jobs."""

import http.client
import json
import os
import tempfile
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

from .config import probe_runtimes
from .discovery import discover_system
from .resources import collect_resources

_GIB = 1024 ** 3
_MAX_STREAM_LINE_BYTES = 16 * 1024
_PULL_IDLE_TIMEOUT_SECONDS = 180
_PULL_MAX_SECONDS = 6 * 60 * 60
_MODELS = (
    {
        "alias": "qwen3:1.7b-q4_K_M", "name": "Qwen3 1.7B Q4_K_M",
        "size_bytes": 1_400_000_000, "minimum_vram_bytes": int(3 * _GIB),
        "source_url": "https://ollama.com/library/qwen3",
        "runtimes": ("amd", "nvidia"),
    },
    {
        "alias": "qwen3:4b-instruct-2507-q4_K_M", "name": "Qwen3 4B Instruct Q4_K_M",
        "size_bytes": 2_500_000_000, "minimum_vram_bytes": int(5 * _GIB),
        "source_url": "https://ollama.com/library/qwen3",
        "runtimes": ("amd", "nvidia"),
    },
    {
        "alias": "qwen3:8b-q4_K_M", "name": "Qwen3 8B Q4_K_M",
        "size_bytes": 5_200_000_000, "minimum_vram_bytes": int(8 * _GIB),
        "source_url": "https://ollama.com/library/qwen3",
        "runtimes": ("amd", "nvidia"),
    },
    {
        "alias": "qwen3:14b-q4_K_M", "name": "Qwen3 14B Q4_K_M",
        "size_bytes": 9_300_000_000, "minimum_vram_bytes": int(12 * _GIB),
        "source_url": "https://ollama.com/library/qwen3",
        "runtimes": ("amd", "nvidia"),
    },
    {
        "alias": "nemotron-3.5-bolt:e4b-q4_K_M", "name": "Nemotron 3.5 Bolt E4B Q4_K_M",
        "size_bytes": 7_900_000_000, "minimum_vram_bytes": int(10 * _GIB),
        "source_url": "https://ollama.com/library/nemotron-3.5-bolt",
        "runtimes": ("amd", "nvidia"),
    },
)
_BY_ALIAS = {model["alias"]: model for model in _MODELS}


def catalog(config):
    """Combine curated entries with live runtime inventory and mapped GPU VRAM."""
    statuses = probe_runtimes(config)
    readings = collect_resources().get("gpus", [])
    devices = discover_system().to_dict().get("gpus", [])
    pci_map = config.get("routing", {}).get("gpu_pci_addresses", {})
    results = []
    for model in _MODELS:
        runtime_rows = []
        for runtime_name in model["runtimes"]:
            if runtime_name not in config["runtimes"]:
                continue
            status = statuses.get(runtime_name, {})
            pci = pci_map.get(runtime_name)
            gpu = next((item for item in readings
                        if isinstance(item, dict) and pci
                        and str(item.get("pci_address", "")).lower() == pci.lower()), None)
            device = next((item for item in devices if isinstance(item, dict) and pci
                           and str(item.get("pci_address", "")).lower() == pci.lower()), None)
            if gpu is None:
                matching = [item for item in readings if isinstance(item, dict)
                            and str(item.get("vendor", "")).lower() == runtime_name]
                if len(matching) == 1:
                    gpu = matching[0]
            if device is None:
                matches = [item for item in devices if isinstance(item, dict)
                           and str(item.get("vendor", "")).lower() == runtime_name]
                if len(matches) == 1:
                    device = matches[0]
            vram = gpu.get("vram_total_bytes") if isinstance(gpu, dict) else None
            if type(vram) is not int or vram <= 0:
                vram = None
            installed = model["alias"] in status.get("models", [])
            authorized = model["alias"] in status.get("authorized_models", [])
            compatible = ("unknown" if vram is None else
                          "recommended" if vram >= model["minimum_vram_bytes"] else "insufficient_vram")
            runtime_rows.append({
                "runtime": runtime_name,
                "state": status.get("state", "unavailable"),
                "installed": installed,
                "authorized": authorized,
                "gpu_name": device.get("description") if isinstance(device, dict) else None,
                "vram_total_bytes": vram,
                "compatibility": compatible,
            })
        results.append({**model, "minimum_vram_gib": model["minimum_vram_bytes"] / _GIB,
                        "runtimes": runtime_rows})
    return {"models": results,
            "compatibility_note": "Estimativa conservadora de VRAM; contexto, sistema e outros processos alteram o consumo real."}


def persist_authorized_model(paths, config, runtime, alias):
    """Atomically add a curated model to the selected runtime allowlist."""
    if runtime not in config["runtimes"] or alias not in _BY_ALIAS:
        raise ValueError("Unknown model or runtime.")
    paths.require_ready("config")
    config_path = paths.config_dir / "config.json"
    if config_path.is_symlink():
        raise OSError("Configuration file must not be a symbolic link.")
    if config_path.exists():
        raw = json.loads(config_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("Configuration root must be an object.")
        original_mode = config_path.stat().st_mode & 0o777
    else:
        raw, original_mode = {}, 0o600

    ollama = raw.get("ollama")
    if not isinstance(ollama, dict) or not isinstance(ollama.get("runtimes"), dict):
        raw["ollama"] = {
            "default_runtime": config["default_runtime"],
            "runtimes": {name: {"base_url": settings["base_url"],
                                 "allowed_models": list(settings["allowed_models"])}
                         for name, settings in config["runtimes"].items()},
        }
        ollama = raw["ollama"]
    runtime_settings = ollama["runtimes"].get(runtime)
    if not isinstance(runtime_settings, dict):
        raise ValueError("Runtime configuration changed; reload the application.")
    allowed = runtime_settings.get("allowed_models", [])
    if not isinstance(allowed, list) or any(not isinstance(item, str) for item in allowed):
        raise ValueError("Runtime model allowlist is invalid.")
    if alias not in allowed:
        runtime_settings["allowed_models"] = [*allowed, alias]

    descriptor, temporary = tempfile.mkstemp(prefix=".config-", dir=paths.config_dir)
    try:
        os.fchmod(descriptor, original_mode)
        with os.fdopen(descriptor, "w", encoding="utf-8") as destination:
            json.dump(raw, destination, ensure_ascii=False, indent=2)
            destination.write("\n")
            destination.flush()
            os.fsync(destination.fileno())
        os.replace(temporary, config_path)
        directory = os.open(paths.config_dir, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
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
    if alias not in config["runtimes"][runtime]["allowed_models"]:
        config["runtimes"][runtime]["allowed_models"].append(alias)


class ModelPullManager:
    """One process-local Ollama pull at a time, with bounded public job state."""

    def __init__(self, on_success):
        self._on_success = on_success
        self._lock = threading.Lock()
        self._jobs = {}
        self._active = None

    def start(self, runtime, alias, base_url):
        model = _BY_ALIAS.get(alias)
        if model is None or runtime not in model["runtimes"]:
            raise ValueError("Model is not supported by this runtime.")
        parts = urlsplit(base_url)
        if (parts.scheme != "http" or parts.hostname not in {"127.0.0.1", "localhost", "::1"}
                or parts.username or parts.password or parts.query or parts.fragment):
            raise ValueError("Model downloads require a loopback Ollama runtime.")
        with self._lock:
            if self._active is not None:
                active = self._jobs.get(self._active, {})
                if active.get("state") in {"starting", "downloading", "authorizing"}:
                    raise RuntimeError("Another model download is already running.")
            job_id = uuid.uuid4().hex
            job = {"id": job_id, "runtime": runtime, "model": alias,
                   "state": "starting", "message": "Preparando download…",
                   "completed_bytes": 0, "total_bytes": None, "percent": None}
            self._jobs[job_id] = job
            self._active = job_id
            for previous_id in list(self._jobs)[:-16]:
                if previous_id != self._active:
                    self._jobs.pop(previous_id, None)
        threading.Thread(target=self._pull, args=(job_id, alias, base_url), daemon=True).start()
        return self.get(job_id)

    def get(self, job_id):
        with self._lock:
            job = self._jobs.get(job_id)
            return dict(job) if job else None

    def _update(self, job_id, **changes):
        with self._lock:
            job = self._jobs.get(job_id)
            if job is not None:
                job.update(changes)

    def _pull(self, job_id, alias, base_url):
        connection = None
        try:
            parts = urlsplit(base_url)
            port = parts.port or 80
            endpoint = f"{parts.path.rstrip('/')}/api/pull"
            connection = http.client.HTTPConnection(parts.hostname, port, timeout=_PULL_IDLE_TIMEOUT_SECONDS)
            body = json.dumps({"name": alias, "stream": True}).encode("utf-8")
            connection.request("POST", endpoint, body=body,
                               headers={"Content-Type": "application/json", "Content-Length": str(len(body))})
            response = connection.getresponse()
            if response.status != 200:
                raise RuntimeError("Ollama rejected the model download.")
            self._update(job_id, state="downloading", message="Conectado ao runtime local.")
            deadline = time.monotonic() + _PULL_MAX_SECONDS
            success = False
            while True:
                line = response.readline(_MAX_STREAM_LINE_BYTES + 1)
                if time.monotonic() > deadline:
                    raise RuntimeError("Model download exceeded the maximum allowed duration.")
                if not line:
                    break
                if len(line) > _MAX_STREAM_LINE_BYTES:
                    raise RuntimeError("Ollama returned an oversized progress update.")
                event = json.loads(line.decode("utf-8"))
                if not isinstance(event, dict):
                    continue
                if isinstance(event.get("error"), str):
                    raise RuntimeError("Ollama could not complete this model download.")
                status = event.get("status")
                if status == "success":
                    success = True
                total, completed = event.get("total"), event.get("completed")
                total = total if type(total) is int and total >= 0 else None
                completed = completed if type(completed) is int and completed >= 0 else None
                percent = min(100, round(100 * completed / total)) if total and completed is not None else None
                message = {
                    "pulling manifest": "Preparando download…",
                    "verifying sha256 digest": "Verificando arquivos…",
                    "writing manifest": "Finalizando instalação…",
                    "removing unused layers": "Limpando arquivos temporários…",
                    "success": "Download concluído.",
                }.get(status, "Baixando modelo…")
                self._update(job_id, state="downloading", message=message,
                             total_bytes=total, completed_bytes=completed or 0, percent=percent)
            if not success:
                raise RuntimeError("Ollama did not confirm completion of the model download.")
            self._update(job_id, state="authorizing", message="Download concluído; autorizando no runtime…")
            job = self.get(job_id)
            self._on_success(job["runtime"], alias)
            self._update(job_id, state="completed", message="Modelo instalado e autorizado.", percent=100)
        except (OSError, http.client.HTTPException, UnicodeDecodeError, json.JSONDecodeError,
                ValueError, RuntimeError):
            self._update(job_id, state="failed", message="Download ou autorização não concluídos.")
        finally:
            if connection is not None:
                connection.close()
            with self._lock:
                if self._active == job_id:
                    self._active = None


def model_entry(alias):
    return _BY_ALIAS.get(alias)
