import unittest

from openhybridai.scheduler import QueueFullError, WorkloadScheduler


class SchedulerTests(unittest.TestCase):
    def test_foreground_precedes_background(self):
        scheduler = WorkloadScheduler()
        background = scheduler.enqueue("text-generation", "background")
        foreground = scheduler.enqueue("text-generation", "foreground")
        self.assertEqual(scheduler.next_workload().workload_id, foreground.workload_id)
        self.assertEqual(scheduler.next_workload().workload_id, background.workload_id)

    def test_queue_limit_is_enforced(self):
        scheduler = WorkloadScheduler(max_pending=1)
        scheduler.enqueue("text-generation")
        with self.assertRaises(QueueFullError):
            scheduler.enqueue("text-generation")

    def test_unknown_priority_is_rejected(self):
        with self.assertRaises(ValueError):
            WorkloadScheduler().enqueue("text-generation", "urgent")


if __name__ == "__main__":
    unittest.main()
