"""Experimental per-process runtime admission and conservative memory budgets."""

import re
import threading
import time
import uuid

from .desktop_guard import _valid
from .adaptive import fresh_observation
from .scheduler import _PRIORITY, valid_priority

_MIB = 1024 * 1024


def normalize_concurrency(section, config):
    if not isinstance(section, dict) or set(section) - {"enabled", "runtime_budgets"}:
        raise ValueError("Invalid concurrency configuration.")
    enabled = section.get("enabled", False)
    budgets = section.get("runtime_budgets", {})
    if type(enabled) is not bool or not isinstance(budgets, dict):
        raise ValueError("Invalid concurrency settings.")
    for name, budget in budgets.items():
        if (name not in config["runtimes"] or not isinstance(budget, dict)
                or set(budget) != {"ram_mib", "vram_mib"}
                or any(type(v) is not int or not 1 <= v <= 1048576
                       for v in budget.values())):
            raise ValueError("Each runtime budget requires positive integer RAM and VRAM MiB.")
    if enabled:
        guard = config["desktop_guard"]
        if not guard["enabled"] or not guard["adaptive_enabled"]:
            raise ValueError("Concurrent admission requires adaptive Desktop Guard.")
        if len(config["runtimes"]) < 2 or set(budgets) != set(config["runtimes"]):
            raise ValueError("Concurrent admission requires budgets for every runtime and at least two runtimes.")
        mappings = config["routing"]["gpu_pci_addresses"]
        if set(mappings) != set(budgets) or len(set(mappings.values())) != len(mappings):
            raise ValueError("Concurrent admission requires distinct explicit GPU mappings.")
    return {"enabled": enabled, "runtime_budgets": {name: dict(b) for name, b in budgets.items()}}


class ResourceAdmission:
    """At most two distinct physical GPUs; auto requests are exclusive.

    Strict priority/FIFO queue head ordering may leave a slot idle. Reservations
    are advisory accounting, never OS or GPU allocations.
    """

    def __init__(self, config, max_pending=4, wait_seconds=30, *, managed_names=(), residency_enabled=False):
        if max_pending < 2 or not 0 < wait_seconds <= 60:
            raise ValueError("Invalid admission limits.")
        self.budgets = {name: dict(budget) for name, budget in
                        config["concurrency"]["runtime_budgets"].items()}
        mapping = config["routing"]["gpu_pci_addresses"]
        if set(mapping) != set(self.budgets) or any(
                not isinstance(address, str) or not re.fullmatch(
                    r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}[.][0-7]", address)
                for address in mapping.values()):
            raise ValueError("Admission requires canonical PCI mappings for all budgets.")
        # Internal admission can account for alternate names on the same GPU.
        # Public Ollama configuration still requires distinct mappings.
        self.gpu_pci_addresses = dict(mapping)
        self.managed_names = frozenset(managed_names)
        if not self.managed_names <= set(self.budgets):
            raise ValueError("Unknown managed admission group.")
        self.guard = config["desktop_guard"]
        self.max_pending = max_pending
        self.wait_seconds = wait_seconds
        self._condition = threading.Condition()
        self._active = {}
        self._queue = []
        self._sequence = 0
        self._uncertain = False
        self._dispatching = set()
        self.residency_enabled = residency_enabled
        self._idle = set()
        self._selected_auto = None

    def _eligible(self, slot, exclusive=False):
        if self._uncertain or self._selected_auto is not None:
            return False
        if exclusive and self._active and set(self._active) != ({slot} if slot in self._idle else set()):
            return False
        if slot in self._idle:
            return not self._uncertain
        return (not self._uncertain and len(self._active) < 2
                and slot not in self._active and None not in self._active
                and (slot not in self.managed_names or not self.managed_names.intersection(self._active))
                and (not self._active if slot is None else
                     all(self.gpu_pci_addresses[active] != self.gpu_pci_addresses[slot]
                         for active in self._active)))

    def _activate(self, slot, exclusive=False):
        if exclusive:
            self._selected_auto = slot
        if slot in self._idle:
            self._idle.remove(slot)
        else:
            self._active[slot] = None

    def acquire(self, priority, slot, *, exclusive=False):
        if (not valid_priority(priority) or (slot is not None and slot not in self.budgets)
                or type(exclusive) is not bool or (exclusive and slot is None)):
            raise ValueError("Invalid admission request.")
        with self._condition:
            if self._uncertain:
                return False
            if not self._queue and self._eligible(slot, exclusive):
                self._activate(slot, exclusive)
                return True
            limit = self.max_pending if priority == "foreground" else self.max_pending - 1
            if len(self._queue) >= limit:
                return False
            ticket = (_PRIORITY[priority], self._sequence, uuid.uuid4().hex, slot, exclusive)
            self._sequence += 1
            self._queue.append(ticket)
            deadline = time.monotonic() + self.wait_seconds
            try:
                while not self._uncertain:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        return False
                    if min(self._queue) == ticket and self._eligible(slot, exclusive):
                        self._activate(slot, exclusive)
                        return True
                    self._condition.wait(remaining)
                return False
            finally:
                self._queue.remove(ticket)
                self._condition.notify_all()

    def reserve(self, slot, runtime, metrics, *, observed_at=None, recheck=False):
        """Atomically account for declared budgets against fresh guard readings."""
        with self._condition:
            if (slot not in self._active
                    or (self._active[slot] is not None) != recheck
                    or (recheck and (slot not in self.managed_names or slot in self._dispatching))):
                raise RuntimeError("Invalid reservation lifecycle.")
            if runtime not in self.budgets or (slot is not None and runtime != slot):
                raise ValueError("Reservation runtime does not match admission.")
            budget = self.budgets[runtime]
            ram = sum(b["ram_mib"] for s, b in self._active.items() if s != slot and b is not None)
            needed_ram = self.guard["min_available_ram_mib"] + ram + budget["ram_mib"]
            needed_vram = self.guard["min_free_vram_mib"] + budget["vram_mib"]
            memory = metrics.get("memory", {})
            gpu = metrics.get("target_gpu", {})
            available, total = memory.get("available_bytes"), memory.get("total_bytes")
            used, vram_total = gpu.get("vram_used_bytes"), gpu.get("vram_total_bytes")
            reasons = []
            if self._uncertain:
                reasons.append("execution_state_uncertain")
            if observed_at is not None and not fresh_observation(observed_at, time.monotonic()):
                reasons.append("fresh_telemetry_expired")
            if not (_valid(total, 1) and _valid(available, 0, total)):
                reasons.append("reservation_ram_unknown")
            elif available < needed_ram * _MIB:
                reasons.append("reservation_ram_low")
            if (gpu.get("status") in ("available", "partial")
                    and gpu.get("pci_address") != self.gpu_pci_addresses[runtime]):
                reasons.append("reservation_gpu_identity_mismatch")
            if (gpu.get("status") not in ("available", "partial")
                    or not (_valid(vram_total, 1) and _valid(used, 0, vram_total))):
                reasons.append("reservation_vram_unknown")
            elif vram_total - used < needed_vram * _MIB:
                reasons.append("reservation_vram_low")
            audit = {"runtime": runtime, "gpu_pci_address": self.gpu_pci_addresses[runtime],
                     "ram_mib": budget["ram_mib"],
                     "vram_mib": budget["vram_mib"], "other_reserved_ram_mib": ram,
                     "required_available_ram_mib": needed_ram,
                     "required_free_vram_mib": needed_vram,
                     "available_ram_bytes": available if _valid(available) else None,
                     "free_vram_bytes": vram_total - used
                     if _valid(vram_total, 1) and _valid(used, 0, vram_total) else None,
                     "reasons": reasons}
            if not reasons and recheck:
                audit["reservation_id"] = self._active[slot]["reservation_id"]
            elif not reasons:
                reservation_id = uuid.uuid4().hex
                audit["reservation_id"] = reservation_id
                self._active[slot] = {"runtime": runtime, "gpu_pci_address": self.gpu_pci_addresses[runtime],
                                      **budget, "reservation_id": reservation_id}
            return reasons, audit

    def authorize_startup(self, slot, metrics, observed_at):
        """Recheck the existing reservation and aggregate headroom at startup commit."""
        return self.reserve(slot, slot, metrics, observed_at=observed_at, recheck=True)[0]

    def authorize_dispatch(self, slot, observed_at):
        """Commit dispatch under the same lock as the uncertainty latch.

        This is the last logical authorization, not atomic network transmission.
        Already authorized work is not cancelled by later failures.
        """
        with self._condition:
            if slot not in self._active or self._active[slot] is None or slot in self._dispatching:
                raise RuntimeError("Invalid dispatch lifecycle.")
            if self._uncertain:
                return ["execution_state_uncertain"]
            if not fresh_observation(observed_at, time.monotonic()):
                return ["fresh_telemetry_expired"]
            self._dispatching.add(slot)
            return []

    def mark_uncertain(self):
        with self._condition:
            self._uncertain = True
            self._condition.notify_all()

    def park(self, slot):
        """Transfer a successful managed request to idle without releasing PCI or RAM."""
        with self._condition:
            if (not self.residency_enabled or slot not in self.managed_names
                    or slot in self._idle or self._active.get(slot) is None
                    or slot not in self._dispatching):
                raise RuntimeError("Invalid resident reservation lifecycle.")
            if self._uncertain:
                return False
            self._dispatching.remove(slot)
            self._idle.add(slot)
            if self._selected_auto == slot:
                self._selected_auto = None
            self._condition.notify_all()
            return True

    def idle_status(self, slot):
        with self._condition:
            return (slot in self._idle,
                    bool(self._queue and min(self._queue)[3] != slot),
                    self._uncertain)

    def claim_idle(self, slot):
        """Exclusive cleanup claim; never take an active request's reservation."""
        with self._condition:
            if slot not in self._idle:
                return False
            self._idle.remove(slot)
            return True

    def release(self, slot):
        with self._condition:
            if slot not in self._active:
                raise RuntimeError("No active admission for runtime.")
            reservation = self._active.pop(slot)
            self._dispatching.discard(slot)
            self._idle.discard(slot)
            if self._selected_auto == slot:
                self._selected_auto = None
            self._condition.notify_all()
            return reservation

    def snapshot(self):
        with self._condition:
            result = {"active": len(self._active) - len(self._idle), "pending": len(self._queue),
                    "max_active": 2, "max_pending": self.max_pending,
                    "wait_seconds": self.wait_seconds, "parallel_enabled": True,
                    "execution_state_uncertain": self._uncertain,
                    "active_runtimes": sorted(s for s in self._active if s is not None and s not in self._idle),
                    "active_gpu_pci_addresses": sorted({
                        self.gpu_pci_addresses[slot] if slot is not None else reservation["gpu_pci_address"]
                        for slot, reservation in self._active.items()
                        if slot not in self._idle and (slot is not None or reservation is not None)}),
                    "auto_exclusive_active": None in self._active or self._selected_auto is not None,
                    "reservations": [dict(b) for b in self._active.values() if b is not None]}
            if self.residency_enabled:
                result["resident_runtimes"] = sorted(self._idle)
                result["resident_gpu_pci_addresses"] = sorted(self.gpu_pci_addresses[s] for s in self._idle)
                result["resident_reservations"] = [dict(self._active[s]) for s in sorted(self._idle)]
            return result
