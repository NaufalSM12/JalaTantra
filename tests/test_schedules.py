from datetime import datetime, timezone
import unittest
from unittest.mock import Mock

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))
import schedules


class ScheduleStateTests(unittest.TestCase):
    def test_load_missing_state_returns_empty_schedule_collection(self):
        cursor = Mock()
        cursor.fetchone.return_value = None
        self.assertEqual(schedules.load(cursor), {'next_id': 1, 'items': []})

    def test_due_recognizes_past_time(self):
        self.assertTrue(schedules.due('2026-12-10T00:00:00Z', datetime(2026, 12, 10, 0, 1)))
        self.assertFalse(schedules.due('2026-12-10T00:02:00Z', datetime(2026, 12, 10, 0, 1)))

    def test_save_serializes_schedule_state(self):
        cursor = Mock()
        schedules.save(cursor, {'next_id': 2, 'items': [{'id': 1}]})
        self.assertIn('INSERT INTO service_state', cursor.execute.call_args.args[0])
        self.assertEqual(cursor.execute.call_args.args[1][0], schedules.NAME)

    def test_schedule_state_keeps_custom_second_interval(self):
        cursor = Mock()
        state = {'next_id': 2, 'items': [{'id': 1, 'interval_value': 90, 'interval_unit': 'seconds', 'interval_seconds': 90}]}
        schedules.save(cursor, state)
        saved = cursor.execute.call_args.args[1][1]
        self.assertIn('"interval_seconds": 90', saved)


if __name__ == '__main__':
    unittest.main()
