# Panduan Instalasi Client/Target JalaTantra

Panduan ini menjelaskan cara menyiapkan perangkat Linux yang dipantau JalaTantra, termasuk Ubuntu/Debian/Kali biasa dan Ubuntu/Kali WSL. JalaTantra berjalan di **server**, sedangkan perangkat client/target hanya menyediakan SSH audit dan Node Exporter.

## 1. Arsitektur dan batasan

```text
JalaTantra Server
├── Flask/Gunicorn :3080       Portal web
├── Worker                         Ansible, check, job, approval
├── MariaDB                       Data operasi
├── Prometheus                    Metrik
└── SSH reverse/direct             Jalur ke target Linux

Target Linux
├── openssh-server                Audit Ansible baca-saja
├── akun jtagent                  Akses tanpa password
└── prometheus-node-exporter     Metrik host pada port 9100
```

JalaTantra saat ini mendukung pemeriksaan DNS, TCP, health endpoint, SSH/Ansible terdaftar, dan Node Exporter. **Discovery jaringan bebas dan SNMP belum tersedia sebagai fitur aktif.** Perangkat jaringan boleh dicatat sebagai inventaris, tetapi jangan menganggapnya sudah dipantau melalui SNMP.

## 2. Prasyarat

### Server JalaTantra

- Ubuntu 24.04.
- MariaDB, Prometheus, Node Exporter, Grafana, Flask/Gunicorn, dan worker sudah terpasang.
- Akun administrator SSH server.
- Jalur jaringan dari server ke target, atau reverse SSH tunnel dari target ke server.
- Kunci SSH worker dan `known_hosts` disimpan di lokasi root-only pada server.

### Target Linux

- Ubuntu/Debian/Kali Linux.
- Akses root saat instalasi awal.
- `openssh-server`.
- `prometheus-node-exporter`.
- Tidak perlu memasang Flask, Gunicorn, MariaDB, atau Grafana di target.
- Akun audit `jtagent` tanpa password dan tanpa sudo.

## 3. Instalasi target Ubuntu/Debian

Jalankan sebagai root pada target:

```bash
apt-get update
apt-get install -y openssh-server prometheus-node-exporter
systemctl enable --now ssh prometheus-node-exporter
```

Buat akun audit:

```bash
useradd --create-home --shell /bin/bash jtagent 2>/dev/null || true
install -d -o jtagent -g jtagent -m 0700 /home/jtagent/.ssh
install -o jtagent -g jtagent -m 0600 /dev/null /home/jtagent/.ssh/authorized_keys
```

Di server JalaTantra, ambil public key worker:

```bash
sudo cat /etc/jalatantra/wsl-target_ed25519.pub
```

Tambahkan hasilnya sebagai satu baris pada target:

```bash
sudoedit /home/jtagent/.ssh/authorized_keys
chown -R jtagent:jtagent /home/jtagent/.ssh
chmod 0700 /home/jtagent/.ssh
chmod 0600 /home/jtagent/.ssh/authorized_keys
```

Jangan menambahkan `NOPASSWD:ALL`, jangan memberi sudo ke `jtagent`, dan jangan mengaktifkan root login SSH.

Batasi Node Exporter ke loopback:

```bash
printf '%s\n' 'ARGS="--web.listen-address=127.0.0.1:9100"' \
  > /etc/default/prometheus-node-exporter
systemctl restart prometheus-node-exporter
```

Uji lokal pada target:

```bash
systemctl is-active ssh prometheus-node-exporter
curl -fsS http://127.0.0.1:9100/metrics | grep -m1 node_exporter_build_info
```

## 4. Instalasi target Kali

Jalankan sebagai root:

```bash
apt-get update
apt-get install -y openssh-server prometheus-node-exporter
systemctl enable --now ssh prometheus-node-exporter
```

Jika repository Kali menolak kunci archive, perbarui `kali-archive-keyring` dari sumber Kali yang tervalidasi. Jangan mematikan pemeriksaan signature APT.

Buat akun dan kunci `jtagent` dengan langkah yang sama seperti Ubuntu. Kali memakai port Node Exporter lokal `9101` agar tidak bentrok pada jaringan WSL:

```bash
printf '%s\n' 'ARGS="--web.listen-address=127.0.0.1:9101"' \
  > /etc/default/prometheus-node-exporter
systemctl restart prometheus-node-exporter
curl -fsS http://127.0.0.1:9101/metrics | grep -m1 node_exporter_build_info
```

## 5. Target WSL Windows

WSL harus tetap berstatus `Running`; service systemd di dalam WSL tidak selalu menjaga distro tetap hidup setelah terminal selesai.

Dari dua terminal PowerShell, jalankan:

```powershell
powershell.exe -ExecutionPolicy Bypass -File tools/keepalive_wsl.ps1 -Distribution Ubuntu
powershell.exe -ExecutionPolicy Bypass -File tools/keepalive_wsl.ps1 -Distribution kali-linux
```

Biarkan kedua terminal terbuka selama pengujian. Hentikan dengan `Ctrl+C` setelah selesai. Jangan menjalankan `wsl --unregister` dan jangan menghapus VHDX.

### Reverse tunnel Ubuntu

Unit Ubuntu meneruskan:

```text
Server 127.0.0.2:2222  -> Ubuntu WSL 127.0.0.1:2222
Server 127.0.0.2:9100  -> Ubuntu WSL 127.0.0.1:9100
```

### Reverse tunnel Kali

Unit Kali meneruskan:

```text
Server 127.0.0.1:22023 -> Kali WSL 127.0.0.1:2223
Server 127.0.0.3:9100   -> Kali WSL 127.0.0.1:9101
```

Verifikasi pada masing-masing WSL:

```bash
systemctl is-active ssh prometheus-node-exporter jalatantra-reverse-tunnel
```

Verifikasi dari server:

```bash
sudo ss -lntp | grep -E ':(2222|22023|9100)\b'
sudo ANSIBLE_CONFIG=/etc/jalatantra/ansible.cfg \
  ansible -i /etc/jalatantra/automation-inventory.yml wsl_ubuntu,wsl_kali -m ping -o
curl -fsS http://127.0.0.2:9100/metrics | grep -m1 node_exporter_build_info
curl -fsS http://127.0.0.3:9100/metrics | grep -m1 node_exporter_build_info
```

Harapan: kedua host Ansible mengembalikan `SUCCESS => pong` dan kedua endpoint metrics merespons.

## 6. Enrolmen target pada server

Konfigurasi target bukan input bebas dari browser. Administrator sistem harus menambahkan:

1. jaringan target ke `jalatantra_allowed_networks`;
2. alamat target dan alias ke `jalatantra_managed_hosts`;
3. alias Ansible, `ansible_host`, port, user, private key, dan `ansible_become: false` bila target tidak memberi sudo;
4. host key target ke file `wsl-target-known_hosts`;
5. target Node Exporter ke `prometheus_node_exporter_targets`;
6. perangkat Real melalui menu **Perangkat** dengan alamat IP literal dan layanan yang benar.

Contoh bentuk host Ansible:

```yaml
jalatantra_automation_hosts:
  linux_target:
    ansible_host: 192.0.2.50
    ansible_port: 22
    ansible_user: jtagent
    ansible_become: false
    ansible_ssh_private_key_file: /etc/jalatantra/wsl-target_ed25519
    ansible_ssh_common_args: >-
      -o UserKnownHostsFile=/etc/jalatantra/wsl-target-known_hosts
      -o StrictHostKeyChecking=yes
```

Jangan menyalin contoh `192.0.2.50` ke produksi. Ganti dengan alamat target yang benar-benar Anda miliki dan izinkan.

## 7. Verifikasi sebelum dipakai

```bash
sudo ansible-inventory -i /etc/jalatantra/automation-inventory.yml --graph
sudo ANSIBLE_CONFIG=/etc/jalatantra/ansible.cfg \
  ansible -i /etc/jalatantra/automation-inventory.yml linux_target -m ping -o
sudo curl -fsS http://TARGET_EXPORTER:9100/metrics | grep -m1 node_exporter_build_info
```

Jalankan audit baca-saja terlebih dahulu. Jangan langsung menjalankan `ensure_service`, `restart_service`, atau `reload_service` pada target baru.

## 8. Keamanan client

- Private key tidak boleh disimpan di repository.
- `jtagent` tidak boleh diberi sudo umum.
- SSH host key checking tetap aktif.
- Node Exporter hanya mendengar loopback atau jaringan yang benar-benar diperlukan.
- Reverse tunnel hanya boleh memakai `permitlisten` untuk alamat dan port target.
- Jika target mati, jangan menghapus data inventaris untuk membuat dashboard terlihat sehat. Perbaiki target atau catat insidennya.
