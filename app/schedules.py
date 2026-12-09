import json
from datetime import datetime, timezone

NAME = 'automation_schedules'


def load(cursor):
    cursor.execute("SELECT detail_json FROM service_state WHERE name=%s FOR UPDATE", (NAME,))
    row = cursor.fetchone()
    if not row:
        return {'next_id': 1, 'items': []}
    try:
        value = json.loads(row['detail_json'])
    except (TypeError, ValueError):
        return {'next_id': 1, 'items': []}
    if not isinstance(value, dict) or not isinstance(value.get('items'), list):
        return {'next_id': 1, 'items': []}
    value.setdefault('next_id', 1)
    return value


def save(cursor, state):
    cursor.execute("INSERT INTO service_state(name,detail_json) VALUES(%s,%s) "
                   "ON DUPLICATE KEY UPDATE detail_json=VALUES(detail_json)", (NAME, json.dumps(state)))


def timestamp(value):
    if isinstance(value, datetime):
        return value.replace(tzinfo=timezone.utc).isoformat().replace('+00:00', 'Z')
    return value


def due(value, now):
    return datetime.fromisoformat(value.replace('Z', '+00:00')).replace(tzinfo=None) <= now
