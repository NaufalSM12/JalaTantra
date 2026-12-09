#!/usr/bin/env python3
import argparse
import json
import subprocess
import urllib.parse
import urllib.request


def get_json(url):
    with urllib.request.urlopen(url, timeout=8) as response:
        return json.load(response)


def query(expression, prometheus_url):
    payload = get_json(prometheus_url.rstrip('/') + "/api/v1/query?" + urllib.parse.urlencode({"query": expression}))
    if payload["status"] != "success":
        raise RuntimeError(payload)
    return payload["data"]["result"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--prometheus-url', default='http://127.0.0.1:9090')
    parser.add_argument('--grafana-url', default='http://127.0.0.1:3000')
    parser.add_argument('--collector-unit', default='kelompok8-collector.timer')
    args = parser.parse_args()
    health = get_json(args.grafana_url.rstrip('/') + "/api/health")
    if health.get("database") != "ok":
        raise RuntimeError(f"Grafana {args.grafana_url} database belum siap: {health}")
    print("Grafana database: OK")
    targets = get_json(args.prometheus_url.rstrip('/') + "/api/v1/targets")["data"]["activeTargets"]
    if not targets or not all(target["health"] == "up" for target in targets):
        raise RuntimeError(f"Prometheus {args.prometheus_url} memiliki target tidak sehat: {targets}")
    print("Prometheus targets:", ", ".join(target["labels"]["job"] + "=UP" for target in targets))
    samples = query('time() - k8_sample_timestamp_seconds', args.prometheus_url)
    if not samples or not all(0 <= float(sample["value"][1]) < 60 for sample in samples):
        raise RuntimeError(f"Prometheus {args.prometheus_url} tidak memiliki k8_sample_timestamp_seconds yang segar.")
    print("Collector freshness: <60 seconds")
    services = query('k8_service_up{source="real"}', args.prometheus_url)
    for sample in services:
        print("Real service:", sample["metric"]["service"], "UP" if sample["value"][1] == "1" else "DOWN")
    for name in ("k8_dns_success", "k8_mariadb_success"):
        result = query(name + '{source="real"}', args.prometheus_url)
        assert result and all(sample["value"][1] == "1" for sample in result), result
        print(name + ": OK")
    devices = query('k8_demo_inventory_info{source="demo"}', args.prometheus_url)
    print("Persistent demo devices:", len(devices))
    if devices:
        down = query('k8_demo_device_up{source="demo"} == 0', args.prometheus_url)
        print("Demo offline scenarios:", len(down))
    subprocess.run(["systemctl", "is-active", args.collector_unit], check=True)
    print("Monitoring checks passed. DOWN services above remain genuine conditions, not hidden.")


if __name__ == "__main__":
    main()
