import tempfile
import unittest
from pathlib import Path

from openhybridai.state import StateStore


class StateStoreTests(unittest.TestCase):
    def test_events_survive_reopening_database(self):
        with tempfile.TemporaryDirectory() as temporary:
            database = Path(temporary) / "state.sqlite3"
            StateStore(database).record_event(
                "inference", "completed", details={"provider": "local", "model": "test"}
            )
            events = StateStore(database).recent_events()
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]["details"]["provider"], "local")

    def test_sensitive_event_details_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            store = StateStore(Path(temporary) / "state.sqlite3")
            with self.assertRaises(ValueError):
                store.record_event("inference", "completed", details={"prompt": "private"})

    def test_event_limit_is_bounded(self):
        with tempfile.TemporaryDirectory() as temporary:
            store = StateStore(Path(temporary) / "state.sqlite3")
            with self.assertRaises(ValueError):
                store.recent_events(1000)


if __name__ == "__main__":
    unittest.main()
