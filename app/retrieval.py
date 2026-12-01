"""Deterministic, environment-scoped incident facts and similar-case retrieval."""
import math
import re

import db

TOKEN = re.compile(r'[a-z0-9][a-z0-9._-]{1,}', re.IGNORECASE)


def _tokens(value):
    return TOKEN.findall((value or '').casefold())


def _document(row):
    return ' '.join((row.get('title') or '', row.get('details') or '', row.get('resolution_note') or '', row.get('fingerprint') or ''))


def _score(query, documents):
    corpus = [_tokens(query)] + [_tokens(_document(row)) for row in documents]
    frequency = {}
    for document in corpus:
        for token in set(document):
            frequency[token] = frequency.get(token, 0) + 1
    total = len(corpus)
    def vector(tokens):
        counts = {}
        for token in tokens:
            counts[token] = counts.get(token, 0) + 1
        return {token: count * math.log((total + 1) / (frequency[token] + 1)) + 1 for token, count in counts.items()}
    query_vector = vector(corpus[0])
    query_length = math.sqrt(sum(value * value for value in query_vector.values()))
    scored = []
    for row, tokens in zip(documents, corpus[1:]):
        current = vector(tokens)
        denominator = query_length * math.sqrt(sum(value * value for value in current.values()))
        score = sum(query_vector.get(token, 0) * value for token, value in current.items()) / denominator if denominator else 0
        if score >= 0.12:
            scored.append((score, row))
    return sorted(scored, key=lambda item: item[0], reverse=True)[:5]


def similar_cases(incident):
    rows = db.rows("SELECT i.id,i.title,i.details,i.resolution_note,i.fingerprint,i.resolved_at,d.name AS device_name "
                   "FROM incidents i JOIN devices d ON d.id=i.device_id "
                   "WHERE i.environment=%s AND i.status='resolved' AND i.id<>%s AND d.archived_at IS NULL "
                   "ORDER BY i.resolved_at DESC LIMIT 200", (incident['environment'], incident['id']))
    matches = []
    for score, row in _score(_document(incident), rows):
        matches.append({'incident_id': row['id'], 'device_name': row['device_name'], 'title': row['title'],
                        'resolution_note': row['resolution_note'] or '', 'score': round(score, 3),
                        'resolved_at': row['resolved_at']})
    return matches


def incident_brief(context):
    incident = context['incident']
    checks = context.get('checks', [])
    jobs = context.get('jobs', [])
    lines = [
        'Ringkasan fakta lokal',
        f"Perangkat: {incident['device_name']} ({incident['device_address']})",
        f"Lingkungan: {incident['device_environment'].upper()}",
        f"Insiden: {incident['title']} · {incident['severity']} · {incident['status']}",
        'Detail: ' + (incident['details'] or 'tidak ada detail tambahan')[:800],
    ]
    if checks:
        lines.append(f"Pemeriksaan terakhir: {checks[0]['status']} pada {checks[0]['created_at']}.")
    else:
        lines.append('Pemeriksaan terakhir: belum tersedia.')
    if jobs:
        latest = jobs[0]
        lines.append(f"Pekerjaan terakhir: {latest['action']} {latest['service'] or ''} → {latest['status']}.")
    else:
        lines.append('Pekerjaan terakhir: belum tersedia.')
    matches = similar_cases(incident)
    if matches:
        lines.append(f"Kasus serupa lokal: {len(matches)}; paling dekat #{matches[0]['incident_id']} pada {matches[0]['device_name']} (skor {matches[0]['score']}).")
    else:
        lines.append('Kasus serupa lokal: belum ada kecocokan yang cukup kuat.')
    return {'summary': '\n'.join(lines), 'matches': matches, 'source': 'local-retrieval', 'read_only': True}


def followup(context):
    incident = context['incident']
    matches = similar_cases(incident)
    lines = ['Saran berbasis fakta lokal', '1. Jalankan pemeriksaan atau diagnosis baca-saja untuk memperbarui bukti.']
    if matches:
        for index, match in enumerate(matches[:3], 2):
            note = match['resolution_note'] or 'Tidak ada catatan penyelesaian.'
            lines.append(f"{index}. Tinjau insiden #{match['incident_id']} pada {match['device_name']} (skor {match['score']}): {note[:400]}")
    else:
        lines.append('2. Belum ada preseden lokal yang cukup mirip; jangan menyimpulkan penyebab tanpa bukti tambahan.')
    lines.append('Perubahan layanan tetap memerlukan rencana, validasi target, dan persetujuan sesuai kebijakan.')
    return {'suggestions': '\n'.join(lines), 'precedent_count': len(matches), 'matches': matches,
            'source': 'local-retrieval', 'read_only': True}


def environment_facts(environment):
    devices = db.rows('SELECT name,status,last_checked_at FROM devices WHERE environment=%s AND archived_at IS NULL ORDER BY name', (environment,))
    incidents = db.rows("SELECT i.id,i.title,i.severity,i.status,d.name AS device_name FROM incidents i JOIN devices d ON d.id=i.device_id "
                        "WHERE i.environment=%s AND i.status IN ('open','acknowledged') AND d.archived_at IS NULL "
                        "ORDER BY CASE i.severity WHEN 'critical' THEN 1 WHEN 'warning' THEN 2 ELSE 3 END,i.id DESC LIMIT 20", (environment,))
    jobs = db.rows("SELECT action,service,status,created_at FROM jobs WHERE environment=%s AND status IN ('awaiting_approval','queued','running','failed') ORDER BY id DESC LIMIT 15", (environment,))
    counts = {status: sum(row['status'] == status for row in devices) for status in ('up', 'warning', 'down', 'unknown')}
    return {'devices': devices, 'incidents': incidents, 'jobs': jobs, 'counts': counts}


def environment_brief(environment, mode='ask'):
    facts = environment_facts(environment)
    scope = 'DEMO · data sintetis' if environment == 'demo' else 'REAL · data aktual'
    lines = [f'Fakta lokal · {scope}', f"Perangkat: {len(facts['devices'])} · sehat {facts['counts']['up']} · perhatian {facts['counts']['warning']} · gangguan {facts['counts']['down']} · belum diperiksa {facts['counts']['unknown']}."]
    if facts['incidents']:
        lines.append('Insiden aktif:')
        lines.extend(f"- {row['device_name']}: {row['title']} · {row['severity']} · {row['status']}" for row in facts['incidents'][:5])
    else:
        lines.append('Insiden aktif: tidak ada.')
    if facts['jobs']:
        lines.append('Pekerjaan perlu perhatian:')
        lines.extend(f"- {row['action']} {row['service'] or ''} → {row['status']}" for row in facts['jobs'][:5])
    if mode == 'triage':
        return {'triage': '\n'.join(lines), 'source': 'local-retrieval', 'read_only': True}
    if mode == 'handover':
        return {'handover': '\n'.join(lines), 'source': 'local-retrieval', 'read_only': True}
    return {'answer': '\n'.join(lines), 'source': 'local-retrieval', 'read_only': True}
