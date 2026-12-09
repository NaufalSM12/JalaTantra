# Alternative WSL Targets Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Connect Ubuntu WSL and Kali WSL to JalaTantra on `100.108.246.0` for Real monitoring, read-only diagnostics, and the existing restricted Node Exporter restart workflow.

**Architecture:** Each WSL target creates a loopback-only reverse SSH tunnel to the alternative server. The server uses those listeners for Ansible and Prometheus, then enrolls the target addresses as managed Real devices. No new Tailscale, VPN, firewall, MFA, certificate, external portal listener, or role policy is introduced.

**Tech Stack:** Ubuntu WSL, Kali WSL, OpenSSH, systemd, Node Exporter, Prometheus, Ansible, JalaTantra Flask/worker, MariaDB.

**Spec:** `docs/superpowers/specs/2026-12-09-alternate-wsl-targets-design.md`

## Global Constraints

- Server: `naufa@100.108.246.0`; SSH password is user-supplied and must not enter repository files.
- Keep all JalaTantra, Prometheus, Grafana, Node Exporter, and reverse-tunnel listeners loopback-only.
- Reuse existing `jtagent`, SSH key, known-host, and reverse-tunnel patterns; do not add Tailscale, VPN, firewall changes, MFA, certificates, unrestricted sudo, or new portal roles.
- Do not use `wsl --unregister`, delete VHDX files, or reset a WSL distribution.
- Do not run broad service restarts on alternative server; only restart JalaTantra/worker after runtime source changes and verify health.
- Diagnose target failures before changing target configuration.
- Do not commit credentials, private keys, vault passwords, or generated target config files.

---

### Task 1: Inspect existing target and server state

**Files:**
- Read: `/etc/jalatantra/config.json`, `/etc/jalatantra/worker.json`, `/etc/jalatantra/automation-inventory.yml` on alternative server.
- Read: `/etc/jalatantra/reverse_tunnel_ed25519*`, `/etc/jalatantra/server_known_hosts`, and `jalatantra-reverse-tunnel.service` in both WSL distributions.

**Interfaces:**
- Server must expose an active JalaTantra portal and worker before target enrollment.
- Both WSL targets must expose local SSH and Node Exporter endpoints before tunnels are changed.

- [ ] **Step 1: Capture server baseline**

Run on alternative server:

```bash
systemctl is-active jalatantra jalatantra-worker mariadb prometheus prometheus-node-exporter grafana-server
curl -fsS http://127.0.0.1:3080/api/health
sudo cat /etc/jalatantra/automation-inventory.yml
```

Expected: all services `active`; health `{"ok":true}`.

- [ ] **Step 2: Capture Ubuntu WSL baseline**

```bash
systemctl is-active ssh prometheus-node-exporter jalatantra-reverse-tunnel
ss -lnt | grep -E ':(2222|9100)\b'
```

- [ ] **Step 3: Capture Kali WSL baseline**

```bash
systemctl is-active ssh prometheus-node-exporter jalatantra-reverse-tunnel
ss -lnt | grep -E ':(2223|9101)\b'
sudo -n -l
```

Expected: `jtagent` only has the existing Node Exporter start/restart/is-active commands.

- [ ] **Step 4: Record target key fingerprints**

```bash
ssh-keygen -lf /etc/jalatantra/reverse_tunnel_ed25519.pub
ssh-keygen -lf /etc/jalatantra/server_known_hosts
```

Expected: fingerprints are recorded before server `authorized_keys` is changed.

### Task 2: Configure alternative-server reverse-tunnel endpoints

**Files:**
- Modify server runtime configuration under `/etc/jalatantra/` only.
- Modify user `naufa`’s SSH authorized keys on alternative server.

**Interfaces:**
- Ubuntu listener map: `127.0.0.2:2222`, `127.0.0.2:9100`.
- Kali listener map: `127.0.0.1:22023`, `127.0.0.3:9100`.
- `jtagent` remains non-root; Kali remains restricted to explicit Node Exporter systemctl commands.

- [ ] **Step 1: Add each target public key to `naufa` authorized keys**

Append each target’s public key with only these options:

```text
no-agent-forwarding,no-pty,no-user-rc,no-X11-forwarding,permitlisten="127.0.0.2:2222",permitlisten="127.0.0.2:9100" <ubuntu-public-key>
no-agent-forwarding,no-pty,no-user-rc,no-X11-forwarding,permitlisten="127.0.0.1:22023",permitlisten="127.0.0.3:9100" <kali-public-key>
```

- [ ] **Step 2: Verify effective SSH forwarding policy**

```bash
sudo sshd -T | grep -E 'gatewayports|allowtcpforwarding|disableforwarding'
```

Expected: TCP forwarding allowed, `GatewayPorts clientspecified`, and forwarding not disabled.

- [ ] **Step 3: Update trusted server host key in each WSL**

On each WSL:

```bash
ssh-keyscan -t ed25519 100.108.246.0 > /etc/jalatantra/server_known_hosts
ssh-keygen -lf /etc/jalatantra/server_known_hosts
```

Expected: the displayed fingerprint is reviewed against `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` on alternative server.

### Task 3: Configure and start WSL reverse tunnels

**Files:**
- Modify `/etc/systemd/system/jalatantra-reverse-tunnel.service` on Ubuntu WSL.
- Modify `/usr/local/sbin/jalatantra-kali-tunnel` and `/etc/systemd/system/jalatantra-reverse-tunnel.service` on Kali WSL.

**Interfaces:**
- Ubuntu forwards local SSH `2222` and local exporter `9100`.
- Kali forwards local SSH `2223` and local exporter `9101`.

- [ ] **Step 1: Write Ubuntu tunnel unit**

```ini
[Unit]
Description=JalaTantra reverse tunnel for Ubuntu WSL target
After=network-online.target ssh.service prometheus-node-exporter.service
Wants=network-online.target

[Service]
Type=simple
User=root
ExecStart=/usr/bin/ssh -i /etc/jalatantra/reverse_tunnel_ed25519 -o UserKnownHostsFile=/etc/jalatantra/server_known_hosts -o StrictHostKeyChecking=yes -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -o ServerAliveCountMax=3 -N -R 127.0.0.2:2222:127.0.0.1:2222 -R 127.0.0.2:9100:127.0.0.1:9100 naufa@100.108.246.0
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

- [ ] **Step 2: Write Kali tunnel wrapper**

```bash
#!/bin/bash
set -euo pipefail
exec /usr/bin/ssh -i /etc/jalatantra/reverse_tunnel_ed25519 \
  -o UserKnownHostsFile=/etc/jalatantra/server_known_hosts \
  -o StrictHostKeyChecking=yes \
  -o ExitOnForwardFailure=yes \
  -o ServerAliveInterval=30 \
  -o ServerAliveCountMax=3 \
  -N \
  -R 127.0.0.1:22023:127.0.0.1:2223 \
  -R 127.0.0.3:9100:127.0.0.1:9101 \
  naufa@100.108.246.0
```

- [ ] **Step 3: Enable and start tunnel units**

```bash
systemctl daemon-reload
systemctl enable --now jalatantra-reverse-tunnel
systemctl status jalatantra-reverse-tunnel --no-pager -l
```

- [ ] **Step 4: Keep WSL instances alive during tests**

On Windows in separate terminals:

```powershell
powershell.exe -ExecutionPolicy Bypass -File tools/keepalive_wsl.ps1 -Distribution Ubuntu
powershell.exe -ExecutionPolicy Bypass -File tools/keepalive_wsl.ps1 -Distribution kali-linux
```

### Task 4: Enroll targets in alternative-server JalaTantra

**Files:**
- Modify `/etc/jalatantra/config.json` and `/etc/jalatantra/worker.json` on alternative server.
- Modify `/etc/jalatantra/automation-inventory.yml` on alternative server.
- Modify `/etc/prometheus/prometheus.yml` on alternative server.
- Create target devices through JalaTantra API/UI after runtime configuration is updated.

**Interfaces:**
- `managed_hosts`: `127.0.0.2 → wsl_ubuntu`, `127.0.0.3 → wsl_kali`.
- Inventory `wsl_ubuntu`: host `127.0.0.2`, port `2222`, user `jtagent`.
- Inventory `wsl_kali`: host `127.0.0.1`, port `22023`, user `jtagent`.
- Prometheus targets: `127.0.0.2:9100`, `127.0.0.3:9100`.

- [ ] **Step 1: Update JalaTantra managed hosts**

```json
"managed_hosts": {
  "127.0.0.1": "local",
  "127.0.0.2": "wsl_ubuntu",
  "127.0.0.3": "wsl_kali"
}
```

- [ ] **Step 2: Add inventory hosts**

```yaml
wsl_ubuntu:
  ansible_become: false
  ansible_host: 127.0.0.2
  ansible_port: 2222
  ansible_user: jtagent
  ansible_ssh_private_key_file: /etc/jalatantra/wsl-target_ed25519
  ansible_ssh_common_args: >-
    -o UserKnownHostsFile=/etc/jalatantra/wsl-target-known_hosts
    -o StrictHostKeyChecking=yes
wsl_kali:
  ansible_become: false
  ansible_host: 127.0.0.1
  ansible_port: 22023
  ansible_user: jtagent
  ansible_ssh_private_key_file: /etc/jalatantra/wsl-target_ed25519
  ansible_ssh_common_args: >-
    -o UserKnownHostsFile=/etc/jalatantra/wsl-target-known_hosts
    -o StrictHostKeyChecking=yes
```

- [ ] **Step 3: Add the target host keys from active loopback listeners**

```bash
sudo ssh-keyscan -T 5 -t ed25519 -p 2222 127.0.0.2 >> /etc/jalatantra/wsl-target-known_hosts
sudo ssh-keyscan -T 5 -t ed25519 -p 22023 127.0.0.1 >> /etc/jalatantra/wsl-target-known_hosts
```

- [ ] **Step 4: Add Prometheus static targets and reload Prometheus**

```yaml
prometheus_node_exporter_targets:
  - 127.0.0.1:9100
  - 127.0.0.2:9100
  - 127.0.0.3:9100
```

```bash
sudo systemctl restart prometheus
curl -fsS http://127.0.0.1:9090/api/v1/targets
```

- [ ] **Step 5: Restart portal and worker after config update**

```bash
sudo systemctl restart jalatantra jalatantra-worker
curl -fsS http://127.0.0.1:3080/api/health
```

- [ ] **Step 6: Create/confirm Real device records**

Create `wsl-ubuntu-target` at `127.0.0.2` and `wsl-kali-target` at `127.0.0.3`, both with `node_exporter` service and exporter port `9100`.

### Task 5: Verify monitoring and automation workflows

**Files:**
- No repository files are required for this live verification.

- [ ] **Step 1: Verify listeners and Ansible**

```bash
sudo ss -lntp | grep -E ':(2222|22023|9100)\b'
sudo ANSIBLE_CONFIG=/etc/jalatantra/ansible.cfg \
  ansible -i /etc/jalatantra/automation-inventory.yml wsl_ubuntu,wsl_kali -m ping -o
```

Expected: both hosts return `SUCCESS => pong`.

- [ ] **Step 2: Verify target metrics**

```bash
curl -fsS http://127.0.0.2:9100/metrics | grep -m1 node_exporter_build_info
curl -fsS http://127.0.0.3:9100/metrics | grep -m1 node_exporter_build_info
curl -fsS http://127.0.0.1:9090/api/v1/targets
```

Expected: both exporters answer and Prometheus marks all three node exporter targets UP.

- [ ] **Step 3: Run read-only target actions**

Create audit and diagnosis jobs for both Real targets through the portal/API. Expected: job logs contain Ansible recap with no changed configuration task.

- [ ] **Step 4: Restart Kali Node Exporter**

Create a restart job for `wsl-kali-target` and `node_exporter`. Expected: restart task is `changed`, restricted sudo verification is `ok`, job is `succeeded`, and the post-action TCP check is UP.

- [ ] **Step 5: Run monitoring health check directly on server**

```bash
python3 /home/naufa/JalaTantra/tools/check_local.py \
  --prometheus-url http://127.0.0.1:9090 \
  --grafana-url http://127.0.0.1:3000
```

Expected: monitoring checks pass.

- [ ] **Step 6: Commit runtime configuration documentation only**

Commit source/documentation changes only. Do not commit server config, target keys, passwords, known hosts, or generated runtime files.
