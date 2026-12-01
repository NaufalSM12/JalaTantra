"""Worker-only SMTP notification outbox for operational events."""
import json
from datetime import datetime, timedelta, timezone
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path

import db

DEFAULT_PATH = '/etc/jalatantra/smtp.json'


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def config():
    try:
        path = db.settings().get('smtp_config') or DEFAULT_PATH
        data = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(data, dict) or not data.get('enabled'):
        return None
    recipients = [value.strip() for value in data.get('recipients', []) if isinstance(value, str) and value.strip()]
    password = data.get('password')
    if not isinstance(password, str) or not password or not recipients:
        return None
    return {
        'host': str(data.get('host') or 'smtp.gmail.com'),
        'port': int(data.get('port') or 587),
        'starttls': bool(data.get('starttls', True)),
        'sender': str(data.get('sender') or ''),
        'username': str(data.get('username') or data.get('sender') or ''),
        'password': password,
        'recipients': recipients,
        'retry_minutes': [max(1, int(value)) for value in data.get('retry_minutes', [1, 5, 15, 60])][:8],
    }


def _label(environment):
    if environment.casefold() == 'demo':
        return '[DEMO] '
    if environment.casefold() == 'system':
        return '[SYSTEM] '
    return ''


def _event_message(row):
    label = _label(row['environment'])
    subject = f"{label}JalaTantra · {row['action']} · {row['environment'].upper()}"
    body = (f"JalaTantra notification\n\nEnvironment: {row['environment'].upper()}\n"
            f"Event: {row['action']}\nTime (UTC): {row['created_at']}\n"
            f"Actor: {row['actor']}\n\n{row['detail']}\n")
    return subject[:255], body[:12000]


def sync_audit_events():
    """Copy selected audit events into an idempotent outbox row."""
    enabled = config() is not None
    with db.connection() as client, client.cursor() as cursor:
        cursor.execute("SELECT last_audit_id FROM notification_state WHERE name='smtp' FOR UPDATE")
        state = cursor.fetchone()
        if state:
            last_id = state['last_audit_id']
        else:
            cursor.execute('SELECT COALESCE(MAX(id),0) AS latest FROM audit_events')
            last_id = cursor.fetchone()['latest']
            cursor.execute("INSERT INTO notification_state(name,last_audit_id) VALUES('smtp',%s)", (last_id,))
        cursor.execute('SELECT id,environment,actor,action,detail,created_at FROM audit_events '
                       'WHERE id>%s ORDER BY id LIMIT 100', (last_id,))
        rows = cursor.fetchall()
        latest = last_id
        for row in rows:
            subject, body = _event_message(row)
            if enabled:
                cursor.execute('INSERT IGNORE INTO notification_outbox(event_key,environment,event_type,subject,body) '
                               'VALUES(%s,%s,%s,%s,%s)',
                               (f"audit:{row['id']}", row['environment'], row['action'], subject, body))
            latest = max(latest, row['id'])
        if state:
            cursor.execute("UPDATE notification_state SET last_audit_id=%s WHERE name='smtp'", (latest,))
    return len(rows)


def _send(settings, row):
    message = EmailMessage()
    message['Subject'] = row['subject']
    message['From'] = settings['sender']
    message['To'] = ', '.join(settings['recipients'])
    message.set_content(row['body'])
    context = ssl.create_default_context()
    with smtplib.SMTP(settings['host'], settings['port'], timeout=15) as client:
        client.ehlo()
        if settings['starttls']:
            client.starttls(context=context)
            client.ehlo()
        client.login(settings['username'], settings['password'])
        client.send_message(message)


def deliver_one():
    settings = config()
    if settings is None:
        return {'status': 'disabled'}
    with db.connection() as client, client.cursor() as cursor:
        cursor.execute("UPDATE notification_outbox SET status='pending',locked_at=NULL WHERE status='sending' AND locked_at<UTC_TIMESTAMP(6)-INTERVAL 2 MINUTE")
        cursor.execute("SELECT * FROM notification_outbox WHERE status='pending' AND next_attempt_at<=UTC_TIMESTAMP(6) "
                       'ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED')
        row = cursor.fetchone()
        if not row:
            return {'status': 'idle'}
        attempts = row['attempts'] + 1
        cursor.execute("UPDATE notification_outbox SET status='sending',attempts=%s,locked_at=UTC_TIMESTAMP(6) WHERE id=%s", (attempts, row['id']))
    try:
        _send(settings, row)
    except Exception as error:
        delays = settings['retry_minutes']
        if attempts >= len(delays):
            status, next_time = 'failed', _now()
        else:
            status, next_time = 'pending', _now() + timedelta(minutes=delays[attempts - 1])
        with db.connection() as client, client.cursor() as cursor:
            cursor.execute('UPDATE notification_outbox SET status=%s,next_attempt_at=%s,last_error=%s,locked_at=NULL WHERE id=%s',
                           (status, next_time, type(error).__name__[:500], row['id']))
        return {'status': status, 'error': type(error).__name__}
    with db.connection() as client, client.cursor() as cursor:
        cursor.execute("UPDATE notification_outbox SET status='sent',sent_at=UTC_TIMESTAMP(6),last_error=NULL,locked_at=NULL WHERE id=%s", (row['id'],))
    return {'status': 'sent'}


def cycle():
    try:
        created = sync_audit_events()
        delivery = deliver_one()
        return {'created': created, 'delivery': delivery['status']}
    except Exception as error:
        return {'created': 0, 'delivery': 'error', 'error': type(error).__name__}
