import unittest
from unittest.mock import Mock, patch

import supervisor


class TeamTests(unittest.TestCase):
    def test_restart_after_backoff_without_duplicate(self):
        worker = Mock()
        worker.is_alive.return_value = True
        start = Mock(return_value=worker)
        manager = supervisor.Supervisor({"Editor": start})
        with patch("supervisor.time.monotonic", return_value=1) as clock:
            manager.check()
            manager.check()
            start.assert_called_once()
            worker.is_alive.return_value = False
            manager.check()
            start.assert_called_once()
            clock.return_value = 32
            manager.check()
            self.assertEqual(start.call_count, 2)
            self.assertEqual(manager.snapshot()["workers"][0]["restarts"], 1)

    def test_isolated_start_failure(self):
        ok = Mock()
        ok.is_alive.return_value = True
        manager = supervisor.Supervisor({"Offline":Mock(side_effect=OSError), "Working":lambda:ok})
        manager.check()
        self.assertEqual([w["running"] for w in manager.snapshot()["workers"]], [False, True])
