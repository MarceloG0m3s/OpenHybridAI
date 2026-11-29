"""MVP execution policy: local execution only."""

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
        return PolicyDecision(
            False,
            normalized or "unknown",
            "Remote execution is not implemented in this MVP. "
            "No workload may be sent to a cloud provider.",
        )
