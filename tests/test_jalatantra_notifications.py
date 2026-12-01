import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))
import notifications


class NotificationTests(unittest.TestCase):
    def test_demo_subject_has_prefix_and_real_does_not(self):
        demo = {'environment': 'demo', 'action': 'incident.detected', 'actor': 'System',
                'detail': 'SSH memerlukan perhatian.', 'created_at': 'T'}
        real = dict(demo, environment='real')
        demo_subject, demo_body = notifications._event_message(demo)
        real_subject, real_body = notifications._event_message(real)
        self.assertTrue(demo_subject.startswith('[DEMO] '))
        self.assertFalse(real_subject.startswith('[DEMO] '))
        self.assertIn('DEMO', demo_body)
        self.assertIn('REAL', real_body)
        self.assertTrue(notifications._label('system').startswith('[SYSTEM]'))

    def test_smtp_send_uses_starttls_and_all_recipients(self):
        settings = {'host': 'smtp.gmail.com', 'port': 587, 'starttls': True,
                    'sender': 'smnaufal0@gmail.com', 'username': 'smnaufal0@gmail.com',
                    'password': 'app-password', 'recipients': ['smnaufal0@gmail.com', 'naufalsidqimudzaffar@gmail.com']}
        row = {'subject': '[DEMO] Test', 'body': 'body'}
        smtp = MagicMock()
        smtp.__enter__.return_value = smtp
        with patch.object(notifications.smtplib, 'SMTP', return_value=smtp):
            notifications._send(settings, row)
        smtp.starttls.assert_called_once()
        smtp.login.assert_called_once_with('smnaufal0@gmail.com', 'app-password')
        message = smtp.send_message.call_args.args[0]
        self.assertEqual(message['From'], 'smnaufal0@gmail.com')
        self.assertIn('smnaufal0@gmail.com', message['To'])
        self.assertIn('naufalsidqimudzaffar@gmail.com', message['To'])

    def test_config_disabled_when_password_is_missing(self):
        with patch.object(notifications.db, 'settings', return_value={'smtp_config': '/tmp/smtp.json'}), \
             patch.object(notifications.Path, 'read_text', return_value=json.dumps({'enabled': True, 'password': '', 'recipients': ['a@example.com']})):
            self.assertIsNone(notifications.config())


if __name__ == '__main__':
    unittest.main()
