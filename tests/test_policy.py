import unittest

from openhybridai.policy import PolicyEngine


class PolicyTests(unittest.TestCase):
    def test_local_execution_is_allowed(self):
        decision = PolicyEngine().evaluate("local", "text-generation")
        self.assertTrue(decision.allowed)

    def test_cloud_is_rejected_even_with_approval_flag(self):
        decision = PolicyEngine().evaluate("cloud", "text-generation", True)
        self.assertFalse(decision.allowed)
        self.assertIn("without explicit approval", decision.reason.lower())

    def test_approved_nvidia_text_generation_is_allowed(self):
        decision = PolicyEngine().evaluate("nvidia-api", "text-generation", True)
        self.assertTrue(decision.allowed)
        self.assertEqual(decision.provider, "nvidia-api")

    def test_nvidia_api_rejects_unapproved_or_unclassified_work(self):
        for category, approved in (("text-generation", False),
                                   ("image-generation", True),
                                   (None, True)):
            with self.subTest(category=category, approved=approved):
                decision = PolicyEngine().evaluate("nvidia-api", category, approved)
                self.assertFalse(decision.allowed)


if __name__ == "__main__":
    unittest.main()
