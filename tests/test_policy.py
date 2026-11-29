import unittest

from openhybridai.policy import PolicyEngine


class PolicyTests(unittest.TestCase):
    def test_local_execution_is_allowed(self):
        decision = PolicyEngine().evaluate("local", "text-generation")
        self.assertTrue(decision.allowed)

    def test_cloud_is_rejected_even_with_approval_flag(self):
        decision = PolicyEngine().evaluate("cloud", "text-generation", True)
        self.assertFalse(decision.allowed)
        self.assertIn("not implemented", decision.reason.lower())


if __name__ == "__main__":
    unittest.main()
