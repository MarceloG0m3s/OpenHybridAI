"""Capability registry with explicit detected/available/validated states."""

from dataclasses import asdict, dataclass
from enum import Enum

from .models import SystemInfo


class CapabilityState(str, Enum):
    DETECTED = "detected"
    AVAILABLE = "available"
    VALIDATED = "validated"


@dataclass(frozen=True)
class Capability:
    name: str
    kind: str
    state: CapabilityState
    details: dict


class CapabilityRegistry:
    def __init__(self):
        self._items: dict[str, Capability] = {}

    def add(self, name, kind, state, details=None):
        if name in self._items:
            raise ValueError(f"Capability already registered: {name}")
        self._items[name] = Capability(name, kind, state, details or {})

    def mark_validated(self, name: str, evidence: str) -> None:
        if name not in self._items:
            raise KeyError(name)
        if not evidence.strip():
            raise ValueError("Validation evidence is required.")
        current = self._items[name]
        details = dict(current.details)
        details["validation_evidence"] = evidence
        self._items[name] = Capability(
            current.name, current.kind, CapabilityState.VALIDATED, details
        )

    def to_dict(self) -> dict:
        return {
            "capabilities": [
                {**asdict(item), "state": item.state.value}
                for item in sorted(self._items.values(), key=lambda value: value.name)
            ]
        }

    @classmethod
    def from_discovery(
        cls, system: SystemInfo, ollama_status=None, validated_backends=None,
        *, runtime_statuses=None
    ):
        validated = validated_backends or set()
        registry = cls()
        for gpu in system.gpus:
            registry.add(
                f"gpu:{gpu.pci_address}", "gpu", CapabilityState.DETECTED,
                asdict(gpu)
            )
        for tool in ("nvidia-smi", "rocminfo", "rocm-smi"):
            path = system.tools.get(tool)
            if path:
                registry.add(
                    f"tool:{tool}", "diagnostic-tool", CapabilityState.AVAILABLE,
                    {"path": path}
                )
        if system.tools.get("ollama"):
            registry.add(
                "tool:ollama", "runtime-cli", CapabilityState.AVAILABLE,
                {"path": system.tools["ollama"]}
            )
        if runtime_statuses is None:
            statuses = {"runtime:ollama": ollama_status} if ollama_status else {}
        else:
            statuses = {f"runtime:ollama:{name}": status
                        for name, status in runtime_statuses.items()}
        for name, ollama_status in statuses.items():
            if ollama_status.get("state") != "available":
                registry.add(name, "inference-runtime", CapabilityState.DETECTED,
                             {"availability": "unavailable",
                              "base_url": ollama_status.get("base_url"),
                              "error": ollama_status.get("error")})
                continue
            state = (
                CapabilityState.VALIDATED
                if ollama_status.get("validation_key") in validated
                and isinstance(ollama_status.get("validation_key"), str)
                else CapabilityState.AVAILABLE
            )
            details = {
                "version": ollama_status.get("version"),
                "model_count": ollama_status.get("model_count", 0),
                "base_url": ollama_status.get("base_url"),
            }
            if state is CapabilityState.VALIDATED:
                details["validation_evidence"] = "Historical successful inference for this endpoint and version; GPU not verified."
            registry.add(name, "inference-runtime", state, details)
        return registry
