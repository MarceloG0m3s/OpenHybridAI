import threading
import time
import unittest

from openhybridai.scheduler import InferenceAdmission


class AdmissionTests(unittest.TestCase):
    def wait_pending(self, admission, count):
        deadline = time.monotonic() + 2
        while admission.snapshot()["pending"] != count and time.monotonic() < deadline:
            time.sleep(0.005)
        self.assertEqual(admission.snapshot()["pending"], count)

    def test_foreground_priority_and_reservation(self):
        admission = InferenceAdmission(max_pending=2, wait_seconds=4)
        self.assertTrue(admission.acquire())
        results = []

        def run(priority):
            if admission.acquire(priority):
                results.append(priority)
                admission.release()

        background = threading.Thread(target=run, args=("background",), daemon=True)
        foreground = threading.Thread(target=run, args=("foreground",), daemon=True)
        background.start()
        try:
            self.wait_pending(admission, 1)
            self.assertFalse(admission.acquire("opportunistic"))
            foreground.start()
            self.wait_pending(admission, 2)
            self.assertFalse(admission.acquire("foreground"))
        finally:
            admission.release()
        background.join(5)
        foreground.join(5)
        self.assertEqual(results, ["foreground", "background"])
        self.assertEqual(admission.snapshot()["pending"], 0)
        self.assertEqual(admission.snapshot()["active"], 0)

    def test_expired_waiter_removed_without_running(self):
        admission = InferenceAdmission(wait_seconds=0.05)
        self.assertTrue(admission.acquire())
        self.assertFalse(admission.acquire("background"))
        self.assertEqual(admission.snapshot()["pending"], 0)
        admission.release()
        self.assertTrue(admission.acquire())
        admission.release()
