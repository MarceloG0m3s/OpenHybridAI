"""Explicit execution policy for local inference and approved NVIDIA requests."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    provider: str
    reason: str


class PolicyEngine:
    def evaluate(self, provider: str, workload_category="unclassified", user_approved=False):
        normalized = provider.strip().lower()
        if normalized == "local":
            return PolicyDecision(
                True, "local", "Local execution is permitted by the MVP policy."
            )
        if (normalized == "nvidia-api" and workload_category == "text-generation"
                and user_approved is True):
            return PolicyDecision(
                True, normalized,
                "This text-generation request was explicitly approved for NVIDIA.",
            )
        return PolicyDecision(
            False,
            normalized or "unknown",
            "Remote execution is not implemented for this provider or workload "
            "without explicit approval.",
        )
