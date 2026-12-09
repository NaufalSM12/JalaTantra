from pathlib import Path
import unittest


class RestartPlaybookTests(unittest.TestCase):
    def test_restart_uses_restricted_sudo_commands_without_ansible_become(self):
        playbook = (Path(__file__).parents[1] / 'app' / 'automation' / 'restart_service.yml').read_text()
        self.assertIn('become: false', playbook)
        self.assertIn('[/usr/bin/sudo, -n, /usr/bin/systemctl, restart, "{{ service_unit }}"]', playbook)
        self.assertIn('[/usr/bin/sudo, -n, /usr/bin/systemctl, is-active, "{{ service_unit }}"]', playbook)
        self.assertNotIn('become: true', playbook)
        self.assertNotIn('ansible.builtin.service:', playbook)


if __name__ == '__main__':
    unittest.main()
