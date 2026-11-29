from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class GPUInfo:
    vendor: str
    pci_address: str
    device_id: str
    driver: str | None
    description: str


@dataclass(frozen=True)
class SystemInfo:
    operating_system: str
    os_release: str
    architecture: str
    cpu_model: str
    logical_cores: int
    memory_total_bytes: int | None
    gpus: list[GPUInfo]
    tools: dict[str, str | None]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
