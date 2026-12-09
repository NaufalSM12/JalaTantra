from pathlib import Path
import unittest


class AutomationUiContractTests(unittest.TestCase):
    def test_automation_uses_one_plan_flow_and_no_duplicate_latest_results_panel(self):
        script = (Path(__file__).parents[1] / 'app' / 'static' / 'app.js').read_text()
        self.assertNotIn("panel('Hasil otomasi terakhir'", script)
        self.assertNotIn("button('Jadwalkan tindakan'", script)
        self.assertIn("'Jalankan sekarang'", script)
        self.assertIn("'Jadwalkan sendiri'", script)
        self.assertIn("'Interval manual'", script)
        self.assertIn("['seconds', 'Detik']", script)
        self.assertIn("['minutes', 'Menit']", script)
        self.assertIn("['hours', 'Jam']", script)
        self.assertIn("['days', 'Hari']", script)
        self.assertIn("'Mulai pada'", script)
        self.assertIn("['audit', 'diagnose'].includes(action.id)", script)
        self.assertNotIn("button('Jadwalkan tindakan'", script)


if __name__ == '__main__':
    unittest.main()
