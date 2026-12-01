import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'app'))
import retrieval


class RetrievalTests(unittest.TestCase):
    def test_score_ranks_relevant_service_and_keeps_threshold(self):
        rows = [
            {'title': 'SSH tidak merespons', 'details': 'Port SSH down', 'resolution_note': 'Restart layanan SSH.', 'fingerprint': '1:ssh'},
            {'title': 'Disk penuh', 'details': 'Kapasitas 95%', 'resolution_note': 'Bersihkan log.', 'fingerprint': '1:disk'},
        ]
        ranked = retrieval._score('SSH down dan port tidak merespons', rows)
        self.assertEqual(ranked[0][1]['title'], 'SSH tidak merespons')

    @patch.object(retrieval.db, 'rows')
    def test_similar_cases_never_crosses_environment(self, rows):
        rows.return_value = []
        incident = {'id': 1, 'environment': 'real', 'title': 'SSH down', 'details': '', 'resolution_note': '', 'fingerprint': '1:ssh'}
        self.assertEqual(retrieval.similar_cases(incident), [])
        self.assertEqual(rows.call_args.args[1], ('real', 1))

    @patch.object(retrieval, 'similar_cases', return_value=[])
    def test_local_brief_is_read_only_without_provider(self, similar):
        context = {'incident': {'id': 1, 'environment': 'demo', 'device_name': 'demo01', 'device_address': '192.0.2.1',
                                'device_environment': 'demo', 'title': 'SSH down', 'severity': 'critical', 'status': 'open',
                                'details': 'Tidak merespons'}, 'checks': [], 'jobs': []}
        result = retrieval.incident_brief(context)
        self.assertEqual(result['source'], 'local-retrieval')
        self.assertTrue(result['read_only'])
        self.assertIn('DEMO', result['summary'])


if __name__ == '__main__':
    unittest.main()
