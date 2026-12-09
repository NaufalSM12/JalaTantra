# Alternative Server WSL Targets Design

## Context

JalaTantra is already running on the alternative host `100.108.246.0` as user `naufa`. Ubuntu WSL and Kali WSL on the Windows computer must become Real targets so the alternative host can monitor them, run read-only Ansible diagnostics, and restart the Kali Node Exporter through the existing restricted-service workflow.

The user explicitly does not want new security products or policies. This design therefore reuses only the minimum technical SSH identity and host-key configuration required for reverse SSH tunnels and Ansible to work. It adds no Tailscale, VPN, firewall policy, MFA, HTTPS certificate, new portal role, or network-exposed listener.

## Goal

Connect Ubuntu WSL and Kali WSL to JalaTantra on `100.108.246.0` through loopback-only reverse SSH tunnels, enroll both as Real targets, scrape their Node Exporter metrics, and verify safe audit, diagnosis, and Node Exporter restart workflows.

## Architecture

```mermaid
flowchart LR
    U[Ubuntu WSL]
    K[Kali WSL]
    S[Alternative Server 100.108.246.0]
    W[JalaTantra Worker / Ansible]
    P[Prometheus]
    J[JalaTantra Portal]

    U -->|reverse SSH: 127.0.0.2:2222, 127.0.0.2:9100| S
    K -->|reverse SSH: 127.0.0.1:22023, 127.0.0.3:9100| S
    W -->|SSH via loopback| U
    W -->|SSH via loopback| K
    P -->|scrape loopback exporter targets| U
    P -->|scrape loopback exporter targets| K
    J --> W
```

### Fixed target mapping

| Target | Server listener | Target local endpoint | Use |
|---|---|---|---|
| Ubuntu WSL | `127.0.0.2:2222` | `127.0.0.1:2222` | Ansible SSH audit/diagnosis |
| Ubuntu WSL | `127.0.0.2:9100` | `127.0.0.1:9100` | Node Exporter metrics |
| Kali WSL | `127.0.0.1:22023` | `127.0.0.1:2223` | Ansible SSH audit/diagnosis |
| Kali WSL | `127.0.0.3:9100` | `127.0.0.1:9101` | Node Exporter metrics |

## Components

### Alternative server

- Owns portal, worker, MariaDB, Prometheus, Grafana, Ansible inventory, and worker private key.
- Receives reverse tunnel listeners only on loopback IPs.
- Stores Ansible target connection settings in `/etc/jalatantra/automation-inventory.yml`.
- Includes `127.0.0.2` and `127.0.0.3` in JalaTantra managed hosts.
- Prometheus scrapes the two loopback exporter endpoints.

### Ubuntu WSL target

- Runs SSH on local port `2222` and Node Exporter on `127.0.0.1:9100`.
- Runs a systemd reverse-tunnel service toward `naufa@100.108.246.0`.
- Provides `jtagent` for read-only Ansible operations.

### Kali WSL target

- Runs SSH on local port `2223` and Node Exporter on `127.0.0.1:9101`.
- Runs a systemd reverse-tunnel service toward `naufa@100.108.246.0`.
- Provides `jtagent` with the existing limited Node Exporter systemctl commands required by the restart playbook.

### Windows host

- Starts each WSL distribution using `tools/keepalive_wsl.ps1` during tests so the WSL VM does not stop and take the tunnel down.

## Data flow

### Automatic monitoring

```text
Node Exporter → reverse SSH listener → Prometheus scrape → JalaTantra metrics API → UI
```

### Manual audit and diagnosis

```text
Operator/Admin → job → worker preflight → Ansible SSH through tunnel → fixed playbook → job log/result → UI
```

### Safe restart

```text
Operator/Admin → approved restart job → worker preflight → restricted sudo systemctl restart → systemctl is-active → TCP verification → job result
```

## No new security features

The implementation does not add:

- Tailscale;
- VPN;
- firewall rules;
- externally accessible portal ports;
- new user roles;
- MFA;
- certificate management;
- unrestricted sudo.

SSH key files, `known_hosts`, and the existing `jtagent` account are retained because Ansible and SSH reverse tunneling cannot operate without identifying the target endpoint. All new listeners remain loopback-only on the server.

## Failure behavior

| Failure | Expected JalaTantra behavior |
|---|---|
| Ubuntu/Kali WSL stops | tunnel disappears; Ansible preflight fails; no Real change runs |
| reverse tunnel stops | target SSH/exporter unavailable from server; job fails before change |
| Node Exporter stops | Prometheus target down; metrics unavailable; audit may still succeed |
| Kali restart fails | job stays failed; TCP reachability is shown as diagnostic, not restart proof |
| WSL restart succeeds | Ansible ping and Node Exporter metrics return; new audit/diagnosis can run |

## Verification

1. Start Ubuntu and Kali keepalive helpers.
2. Confirm server loopback listeners.
3. Confirm Ansible `ping` returns `pong` for both targets.
4. Confirm Prometheus targets are UP.
5. Enroll/update the two Real devices.
6. Run audit on both targets.
7. Run unified diagnosis on both targets.
8. Restart Kali Node Exporter and verify job success, a changed Ansible task, new process PID, and metrics recovery.

## Trade-offs

- Loopback reverse tunnels avoid exposing WSL services to the broader network, but the Windows computer must remain online and WSL must be kept alive.
- The server remains all-in-one for this deployment, which is simpler to operate but not high availability.
- The target SSH account intentionally has only minimum command capabilities; service operations outside the defined JalaTantra catalog remain unavailable.

## Open questions

None for this scope. The server uses the user-provided SSH access and the existing JalaTantra deployment model.
