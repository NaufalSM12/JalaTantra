from pathlib import Path
import unittest


class DiagnosePlaybookTests(unittest.TestCase):
    def test_diagnosis_collects_service_and_system_evidence(self):
        playbook = (Path(__file__).parents[1] / 'app' / 'automation' / 'diagnose.yml').read_text()
        for command in ('systemctl, status', 'journalctl, -u', 'systemctl, --failed', 'df, -h, -i, /', 'free, -m', 'uptime', 'ss, -ltn'):
            self.assertIn(command, playbook)


if __name__ == '__main__':
    unittest.main()
