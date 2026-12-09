from pathlib import Path
import unittest


class ScheduleSchemaTests(unittest.TestCase):
    def test_existing_service_state_supports_persistent_schedule_json(self):
        schema = (Path(__file__).parents[1] / 'app' / 'schema.sql').read_text()
        self.assertIn('CREATE TABLE IF NOT EXISTS service_state', schema)
        self.assertIn('detail_json TEXT', schema)


if __name__ == '__main__':
    unittest.main()
