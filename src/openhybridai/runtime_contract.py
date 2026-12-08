"""Engine-independent contract for trusted local text-generation adapters.

The core owns policy, scheduling and persistence. An adapter must validate
local model authorization and backend metadata before sending generation.
"""

from dataclasses import dataclass
from typing import Callable, Protocol


class RuntimeAdapterError(RuntimeError):
    """A local runtime could not complete an operation."""


class DispatchRefused(RuntimeError):
    """Known pre-send refusal; no generation request was submitted."""

    def __init__(self, reasons):
        super().__init__("Inference dispatch declined.")
        self.reasons = list(reasons)


@dataclass(frozen=True)
class RuntimeCapabilities:
    """Adapter implementation features, not hardware validation evidence."""

    text_generation: bool
    read_only_residency: bool
    bounded_keep_alive: bool
    pre_dispatch_hook: bool


class LocalRuntimeAdapter(Protocol):
    """Structural contract; implemented adapters require separate validation.

    status() reports availability, authorized model names, and an engine-
    scoped validation key. It does not establish successful execution.
    residency() is read-only and follows the normalized residency report
    shape; unsupported operations must fail, never invent empty inventories.
    generate() returns a completed local text response. It must reset
    validation_key and last_metrics before any attempt and set them only after
    verified success. Missing backend timings remain unknown.
    A supplied before_send hook must execute exactly once immediately before
    generation transport, propagate DispatchRefused unchanged, and prevent
    transport on refusal. Unsupported options must be rejected before send.
    Adapters never retry a dispatched generation or use cloud fallback.
    """

    base_url: str
    # Socket-only adapters have no TCP host or port.
    host: str | None
    port: int | None
    validation_key: str | None
    # Optional native measurements from the last successful generation only.
    last_metrics: dict | None
    capabilities: RuntimeCapabilities

    def status(self) -> dict: ...

    def residency(self) -> dict: ...

    def generate(
        self, model: str, prompt: str, *,
        before_send: Callable[[], None] | None = None,
        keep_alive_seconds: int | None = None,
        num_ctx: int | None = None,
        num_predict: int | None = None,
    ) -> str: ...
