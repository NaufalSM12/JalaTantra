# Manual Automation Schedules Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let Admin and Operator create, view, pause, resume, and remove their own scheduled automation plans while retaining the existing fixed 60-second health checks as a separate automatic monitoring mechanism.

**Architecture:** Add a `automation_schedules` MariaDB table and a worker scheduling pass. A schedule stores a trusted device ID, approved fixed action/service, manual cadence, next-run time, enable state, and execution history. The worker turns due schedules into normal jobs; existing validation, approval, preflight, playbooks, and audit records remain the execution path.

**Tech Stack:** Flask, MariaDB, Python worker, Ansible fixed playbooks, vanilla JavaScript, systemd.

**Spec:** `docs/superpowers/specs/2026-12-09-alternate-wsl-targets-design.md` plus user-approved manual scheduling requirement in this conversation.

## Global Constraints

- Automatic health checks remain fixed at 60 seconds; this feature does not alter `CHECK_INTERVAL`.
- Users choose schedule cadence and start time; the system never creates optimization schedules by itself.
- Schedule actions use only existing JalaTantra catalog actions and existing target/device validation.
- Scheduled change actions require the same approval model as manual jobs unless the target has existing auto-approve.
- No new security system, network listener, VPN, Tailscale, firewall, MFA, or unrestricted target privilege is added.
- Scheduled jobs run only when the target is still in the same environment, active, allowlisted, and managed.
- Do not commit runtime secrets, MariaDB credentials, SSH keys, or generated configs.

---

### Task 1: Persist manual schedules

**Files:**
- Modify: `app/schema.sql` after `jobs` table.
- Modify: `app/bootstrap.py` migrations.
- Test: `tests/test_jalatantra_api.py`.

**Interfaces:**
- Table `automation_schedules` fields: `id`, `device_id`, `environment`, `action`, `service`, `interval_minutes`, `next_run_at`, `enabled`, `created_by`, `last_job_id`, `last_run_at`, `created_at`, `updated_at`.
- A unique active schedule exists per `(device_id, action, service)`.

- [ ] **Step 1: Write failing migration contract test**

```python
def test_schedule_schema_declares_device_action_interval_and_next_run():
    schema = Path('app/schema.sql').read_text()
    self.assertIn('CREATE TABLE IF NOT EXISTS automation_schedules', schema)
    self.assertIn('interval_minutes', schema)
    self.assertIn('next_run_at', schema)
```

- [ ] **Step 2: Run the test and confirm it fails**

```bash
python3 -m unittest tests.test_schedule_schema -v
```

Expected: failure because the table does not exist.

- [ ] **Step 3: Add the table and additive bootstrap migration**

```sql
CREATE TABLE IF NOT EXISTS automation_schedules (
 id BIGINT PRIMARY KEY AUTO_INCREMENT,
 device_id BIGINT NOT NULL,
 environment ENUM('demo','real') NOT NULL,
 action VARCHAR(40) NOT NULL,
 service VARCHAR(40) NULL,
 interval_minutes INT NOT NULL,
 next_run_at DATETIME(6) NOT NULL,
 enabled TINYINT(1) NOT NULL DEFAULT 1,
 created_by BIGINT NOT NULL,
 last_job_id BIGINT NULL,
 last_run_at DATETIME(6) NULL,
 created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
 updated_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
 FOREIGN KEY (device_id) REFERENCES devices(id),
 FOREIGN KEY (created_by) REFERENCES users(id),
 FOREIGN KEY (last_job_id) REFERENCES jobs(id),
 UNIQUE KEY automation_schedule_target (device_id,action,service),
 INDEX automation_schedule_due (enabled,next_run_at)
);
```

- [ ] **Step 4: Re-run migration contract test**

```bash
python3 -m unittest tests.test_schedule_schema -v
```

Expected: PASS.

### Task 2: Add schedule API with manual cadence

**Files:**
- Modify: `app/server.py` after job endpoints.
- Test: `tests/test_jalatantra_api.py`.

**Interfaces:**
- `GET /api/automation/schedules?environment=demo|real` returns environment-scoped schedule list.
- `POST /api/automation/schedules` accepts `device_id`, `action`, optional `service`, `interval_minutes`, `start_at`.
- `PATCH /api/automation/schedules/<id>` accepts `enabled` or `next_run_at`.
- `DELETE /api/automation/schedules/<id>` removes a schedule.
- `interval_minutes` is one of `5`, `15`, `60`, `360`, `1440`.

- [ ] **Step 1: Write failing API tests**

```python
def test_operator_creates_schedule_with_manual_interval(self):
    response = self.write('/api/automation/schedules', {
        'device_id': 1,
        'action': 'audit',
        'interval_minutes': 60,
        'start_at': '2026-12-10T08:00:00Z',
    })
    self.assertEqual(response.status_code, 201)
    self.assertEqual(response.json['interval_minutes'], 60)


def test_schedule_rejects_interval_not_in_manual_options(self):
    response = self.write('/api/automation/schedules', {
        'device_id': 1,
        'action': 'audit',
        'interval_minutes': 7,
        'start_at': '2026-12-10T08:00:00Z',
    })
    self.assert_error(response, 400)
```

- [ ] **Step 2: Run targeted tests and confirm they fail**

```bash
python3 -m unittest tests.test_jalatantra_api.APITests.test_operator_creates_schedule_with_manual_interval tests.test_jalatantra_api.APITests.test_schedule_rejects_interval_not_in_manual_options -v
```

- [ ] **Step 3: Implement validation and CRUD routes**

Use `validate_action()`, `device()`, `environment(required=True)`, `require_operator()`, and parameterized SQL. Parse `start_at` as ISO-8601 UTC. Store no free-form shell, playbook, target address, or cron expression.

- [ ] **Step 4: Re-run targeted API tests**

Expected: PASS.

### Task 3: Execute due schedules in worker

**Files:**
- Modify: `app/worker.py` around `claim_job()` / main loop.
- Test: `tests/test_jalatantra_worker.py`.

**Interfaces:**
- `enqueue_due_schedules()` claims due schedules under transaction lock, creates normal job records, advances `next_run_at` by interval, and stores `last_job_id` / `last_run_at`.
- Disabled schedules never create jobs.
- Due scheduled change actions become `awaiting_approval` unless existing device auto-approve permits the action.

- [ ] **Step 1: Write failing worker tests**

```python
def test_due_audit_schedule_creates_queued_job_and_advances_next_run(self):
    created = worker.enqueue_due_schedules()
    self.assertEqual(created, 1)


def test_disabled_schedule_creates_no_job(self):
    created = worker.enqueue_due_schedules()
    self.assertEqual(created, 0)
```

- [ ] **Step 2: Run worker tests and confirm failure**

```bash
python3 -m unittest tests.test_jalatantra_worker.WorkerTests.test_due_audit_schedule_creates_queued_job_and_advances_next_run tests.test_jalatantra_worker.WorkerTests.test_disabled_schedule_creates_no_job -v
```

- [ ] **Step 3: Implement `enqueue_due_schedules()`**

Run it once per worker heartbeat cycle before `claim_job()`. Lock due rows, re-read current device state, reuse `validate_action()` rules through equivalent worker checks, create jobs with schedule creator as requester, and audit `schedule_triggered`.

- [ ] **Step 4: Verify worker tests**

Expected: PASS.

### Task 4: Build schedule controls in Otomasi UI

**Files:**
- Modify: `app/static/app.js` in `loadPage()`, `renderAutomation()`, and `planAutomation()`.
- Modify: `app/static/style.css` only if existing layout cannot present schedule controls clearly.
- Test: `tools/browser_jalatantra.mjs`.

**Interfaces:**
- Otomasi page shows fixed automatic health checks separately from user-created schedules.
- “Jadwalkan tindakan” opens a form for target, fixed action/service, manual interval, and start time.
- Schedule table shows target, action, cadence, next run, last result, enable/pause state, and remove action.
- Manual “Buat rencana” remains available for immediate execution.

- [ ] **Step 1: Add failing browser assertions**

```javascript
await click('Jadwalkan tindakan');
await wait('document.querySelector("#dialog-body").textContent.includes("Interval manual")', 'manual schedule form');
await wait('document.body.innerText.includes("Pemeriksaan layanan berjalan otomatis setiap 60 detik")', 'automatic check explanation');
```

- [ ] **Step 2: Implement schedule section and dialog**

Use explicit interval options:

```javascript
[['5', 'Setiap 5 menit'], ['15', 'Setiap 15 menit'], ['60', 'Setiap 1 jam'], ['360', 'Setiap 6 jam'], ['1440', 'Setiap hari']]
```

Do not create a free-form cron editor.

- [ ] **Step 3: Render last result from `last_job_id`**

Show failed schedule as “Gagal — buka hasil job”, not merely “port masih terbuka.”

- [ ] **Step 4: Run browser syntax and E2E checks**

```bash
node --check app/static/app.js
node tools/browser_jalatantra.mjs
```

### Task 5: Document manual automation behavior

**Files:**
- Modify: `docs/06-panduan-penggunaan-jalatantra.md`.
- Modify: `docs/07-panduan-pengujian-end-to-end-jalatantra.md`.

- [ ] **Step 1: Describe fixed monitoring versus manual schedule**

State exactly:

```text
Pemeriksaan layanan: otomatis setiap 60 detik.
Audit dan Diagnosis: manual, atau berjalan sesuai jadwal yang dibuat pengguna.
Perubahan layanan: manual atau jadwal buatan pengguna; approval tetap berlaku.
```

- [ ] **Step 2: Add schedule scenarios**

Test create, pause, resume, delete, scheduled audit, scheduled diagnosis, scheduled change awaiting approval, and due time while WSL target is unavailable.

### Task 6: Full verification and deployment

**Files:**
- All Task 1–5 files.

- [ ] **Step 1: Run complete local test suite**

```bash
python3 -m unittest discover -s tests -p 'test_jalatantra_*.py'
python3 -m unittest discover -s tests -p 'test_collector.py'
node --check app/static/app.js
```

- [ ] **Step 2: Deploy to alternative server runtime**

Deploy source, schema/bootstrap, static UI, worker, playbooks, and restart services without changing MariaDB root credentials.

- [ ] **Step 3: Live verification**

Verify worker status endpoint, manual schedule creation, due schedule job creation, pause/resume, disabled schedule no-op, audit/diagnosis result visibility, and Kali restart job.

- [ ] **Step 4: Commit and push**

Commit source/docs/tests only, push branch and fast-forward `main` after verification.
