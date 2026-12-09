import io
import sys
import unittest
from unittest.mock import patch

import tools.check_local as check_local


class MonitoringCheckTests(unittest.TestCase):
    def test_missing_freshness_metric_identifies_prometheus_endpoint(self):
        responses = {
            'api/v1/targets': {'data': {'activeTargets': [{'health': 'up', 'labels': {'job': 'node_exporter'}}]}},
            'api/health': {'database': 'ok'},
        }

        def get_json(url):
            return responses[next(path for path in responses if url.endswith(path))]

        with patch.object(check_local, 'get_json', side_effect=get_json), \
             patch.object(check_local, 'query', return_value=[]), \
             patch.object(check_local.subprocess, 'run'), \
             patch.object(sys, 'argv', ['check_local.py', '--prometheus-url', 'http://prometheus.test', '--grafana-url', 'http://grafana.test']):
            with self.assertRaisesRegex(RuntimeError, 'http://prometheus.test.*k8_sample_timestamp_seconds'):
                check_local.main()


if __name__ == '__main__':
    unittest.main()
