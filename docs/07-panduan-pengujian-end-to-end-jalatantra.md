# Panduan Pengujian End-to-End JalaTantra

Panduan ini menguji seluruh alur dari client/target Linux sampai portal JalaTantra. Fokus utama adalah memastikan sistem gagal dengan aman ketika target, WSL, tunnel, exporter, worker, database, atau user bermasalah.

## 1. Aturan pengujian

- Jalankan pengujian Demo terlebih dahulu.
- Jalankan pengujian Real hanya pada target yang benar-benar Anda miliki.
- Jangan menjalankan restart SSH pada target.
- Jangan menonaktifkan host key checking.
- Jangan menghapus data produksi untuk membuat test lulus.
- Jangan memasukkan password atau API key ke source code, Git, screenshot, atau laporan publik.
- Untuk perubahan pada target Real, gunakan approval dan catat hasilnya.
- Jika preflight gagal, jangan memaksa playbook dijalankan manual dari UI.

## 2. Matriks komponen

| Komponen | Pemeriksaan dasar | Dampak jika gagal |
|---|---|---|
| Portal Flask/Gunicorn | `/api/health` | Login/API tidak tersedia |
| MariaDB | service aktif dan health `ok` | Portal/worker gagal membaca data |
| Worker | heartbeat dan queue job | Job menunggu dan tidak diproses |
| Prometheus | targets UP dan freshness metric | Metrik kosong/kedaluwarsa |
| Node Exporter | `/metrics` | Metrik target tidak tersedia |
| SSH target | `ansible -m ping` | Audit/preflight gagal |
| Reverse tunnel | listener server terbuka | Server tidak dapat mencapai WSL |
| Grafana | `/api/health` | Dashboard monitoring tidak tersedia |
| Browser | login, role, navigation | UX belum tervalidasi |

## 3. Persiapan pengujian

### 3.1 Server

Di server JalaTantra:

```bash
sudo systemctl is-active \
  mariadb prometheus prometheus-node-exporter grafana-server \
  jalatantra jalatantra-worker
curl -fsS http://127.0.0.1:3080/api/health
```

Harapan: semua service `active` dan health mengembalikan `{"ok":true}`.

### 3.2 WSL

Di Windows, gunakan dua terminal:

```powershell
powershell.exe -ExecutionPolicy Bypass -File tools/keepalive_wsl.ps1 -Distribution Ubuntu
powershell.exe -ExecutionPolicy Bypass -File tools/keepalive_wsl.ps1 -Distribution kali-linux
```

Biarkan proses tetap berjalan selama test. Jika WSL dihentikan, tunnel ikut berhenti.

### 3.3 Tunnel dan target

Di server:

```bash
sudo ss -lntp | grep -E ':(2222|22023|9100)\b'
sudo ANSIBLE_CONFIG=/etc/jalatantra/ansible.cfg \
  ansible -i /etc/jalatantra/automation-inventory.yml wsl_ubuntu,wsl_kali -m ping -o
curl -fsS http://127.0.0.2:9100/metrics | grep -m1 node_exporter_build_info
curl -fsS http://127.0.0.3:9100/metrics | grep -m1 node_exporter_build_info
```

### 3.4 Portal melalui SSH tunnel

Dari Windows:

```powershell
ssh -N -L 3080:127.0.0.1:3080 `
  -L 3000:127.0.0.1:3000 `
  -L 9090:127.0.0.1:9090 `
  USER_SERVER@SERVER_IP
```

Buka:

```text
http://127.0.0.1:3080
```

## 4. Pengujian otomatis

### 4.1 Unit dan collector

Di Ubuntu WSL atau host Linux yang memiliki dependency:

```bash
python3 -m unittest discover -s tests -p 'test_jalatantra_*.py'
python3 -m unittest discover -s tests -p 'test_collector.py'
python3 -m unittest tests.test_monitoring_checks -v
```

Harapan pada commit yang sekarang:

- backend: 119 test;
- collector: 14 test;
- monitoring checker: lulus.

Jika angka berubah karena skenario bertambah, gunakan output command sebagai sumber kebenaran.

### 4.2 Monitoring

Jalankan pada host yang memiliki Prometheus dan collector yang diuji:

```bash
python3 tools/check_local.py \
  --prometheus-url http://127.0.0.1:9090 \
  --grafana-url http://127.0.0.1:3000 \
  --collector-unit kelompok8-collector.timer
```

Jangan menjalankan command ini pada WSL lokal lalu menyimpulkan kondisi Prometheus server kampus. Dua host tersebut adalah instance berbeda.

### 4.3 Integrasi API dan worker

Di host aplikasi:

```bash
printf '%s' '{"username":"admin","password":"PASSWORD_ADMIN"}' \
  | sudo python3 tools/check_jalatantra.py
```

Skrip ini membuat akun dan perangkat test, menguji role, CSRF, Origin, approval, Demo, audit Real localhost, diagnosis, AI fallback, dan cleanup data test.

### 4.4 Browser E2E

Admin:

```bash
printf '%s' '{
  "base_url":"http://127.0.0.1:3080",
  "username":"admin",
  "password":"PASSWORD_ADMIN"
}' | node tools/browser_jalatantra.mjs
```

Operator/Viewer dapat ditambahkan tanpa menulis password di file:

```json
{
  "base_url": "http://127.0.0.1:3080",
  "username": "admin",
  "password": "PASSWORD_ADMIN",
  "roles": {
    "operator": {"username": "operator-test", "password": "PASSWORD_OPERATOR"},
    "viewer": {"username": "viewer-test", "password": "PASSWORD_VIEWER"}
  }
}
```

Test role memeriksa:

- Viewer hanya melihat Ringkasan, Perangkat, Topologi, dan Insiden.
- Viewer tidak melihat Otomasi, Aktivitas, atau Pengguna.
- Direct navigation Viewer ke Otomasi kembali ke Ringkasan.
- Operator melihat Otomasi dan Aktivitas tetapi tidak Pengguna.
- Admin dapat membuka Pengguna.

## 5. Skenario kegagalan dan respons JalaTantra

### Skenario A — WSL dimatikan

**Langkah:**

```powershell
wsl --terminate Ubuntu
wsl --terminate kali-linux
```

**Respons yang diharapkan:**

- proses reverse tunnel berhenti;
- listener `2222`, `22023`, `127.0.0.2:9100`, atau `127.0.0.3:9100` hilang;
- Ansible ping menjadi `UNREACHABLE`;
- target exporter menjadi DOWN atau tidak memiliki sampel baru;
- perangkat Real menjadi DOWN/unknown sesuai hasil pemeriksaan dan freshness;
- job perubahan Real gagal pada preflight;
- tidak ada perubahan layanan yang dijalankan pada target.

**Pemulihan:**

```powershell
powershell.exe -ExecutionPolicy Bypass -File tools/keepalive_wsl.ps1 -Distribution Ubuntu
powershell.exe -ExecutionPolicy Bypass -File tools/keepalive_wsl.ps1 -Distribution kali-linux
```

Ulangi listener check, Ansible ping, dan metrics check. Jangan langsung mengulang job lama jika status target berubah; buat pemeriksaan baru terlebih dahulu.

### Skenario B — Reverse tunnel putus, WSL tetap hidup

**Langkah:** stop unit tunnel di dalam WSL:

```bash
systemctl stop jalatantra-reverse-tunnel
```

**Respons:** Node Exporter lokal mungkin masih hidup, tetapi server tidak dapat menjangkaunya. Ansible preflight gagal. JalaTantra harus mencatat pekerjaan failed, bukan succeeded.

**Pemulihan:**

```bash
systemctl start jalatantra-reverse-tunnel
```

Verifikasi listener server dan Ansible ping sebelum mengulang pekerjaan.

### Skenario C — Node Exporter mati, SSH tetap hidup

```bash
systemctl stop prometheus-node-exporter
```

**Respons:** Ansible audit SSH dapat tetap `pong`, tetapi metrik target menjadi stale/unavailable. UI tidak boleh mengisi CPU, memory, atau disk dengan nol buatan. Prometheus menandai target exporter down.

**Pemulihan:**

```bash
systemctl start prometheus-node-exporter
```

Tunggu scrape berikutnya, lalu pastikan freshness metric kembali di bawah 60 detik.

### Skenario D — SSH target mati

```bash
systemctl stop ssh
```

**Respons:**

- Ansible ping gagal;
- audit dan preflight gagal;
- job perubahan Real berhenti sebelum playbook perubahan;
- target tidak boleh dilaporkan berhasil;
- restart SSH dari katalog JalaTantra ditolak karena dapat memutus jalur kontrol.

**Pemulihan:** nyalakan SSH dari konsol target, bukan dari job restart SSH JalaTantra.

```bash
systemctl start ssh
```

### Skenario E — Layanan aplikasi JalaTantra mati

```bash
sudo systemctl stop jalatantra
```

**Respons:** portal dan API tidak dapat dibuka, tetapi worker dan database dapat tetap berjalan. Browser menerima connection refused/503.

**Pemulihan:**

```bash
sudo systemctl start jalatantra
curl -fsS http://127.0.0.1:3080/api/health
```

Periksa log:

```bash
sudo journalctl -u jalatantra -n 100 --no-pager
```

### Skenario F — Worker mati

```bash
sudo systemctl stop jalatantra-worker
```

**Respons:** portal mungkin tetap dapat dibuka, tetapi pekerjaan queued/running tidak diproses. Ringkasan menunjukkan heartbeat worker stale atau tidak sehat. Jangan menganggap pekerjaan sudah dijalankan.

**Pemulihan:**

```bash
sudo systemctl start jalatantra-worker
sudo journalctl -u jalatantra-worker -n 100 --no-pager
```

Worker memulihkan pekerjaan yang terputus sesuai aturan: hanya `ensure_service` tertentu dapat diantrekan ulang satu kali; restart/reload dan hasil ambigu gagal tertutup.

### Skenario G — MariaDB mati

```bash
sudo systemctl stop mariadb
```

**Respons:** `/api/health` mengembalikan 503, login/API gagal, worker tidak dapat claim atau menyimpan job. Tidak ada status sukses yang boleh disimpulkan dari UI lama.

**Pemulihan:**

```bash
sudo systemctl start mariadb
curl -fsS http://127.0.0.1:3080/api/health
sudo journalctl -u mariadb -n 100 --no-pager
```

### Skenario H — Prometheus mati

```bash
sudo systemctl stop prometheus
```

**Respons:** portal inventaris dan insiden dapat tetap berjalan, tetapi metrik menjadi tidak tersedia. Grafana gagal mengambil data dan `check_local.py` gagal pada endpoint Prometheus.

**Pemulihan:**

```bash
sudo systemctl start prometheus
python3 tools/check_local.py
```

### Skenario I — Target berada di luar allowlist

Tambahkan perangkat Real dengan alamat yang tidak termasuk `jalatantra_allowed_networks`.

**Respons:** perangkat boleh tercatat sebagai inventaris, tetapi `checks_allowed` false dan job otomasi ditolak. Tidak ada ping, probe, atau Ansible ke alamat tersebut.

### Skenario J — Host key berubah

Ubah atau ganti host key target secara sengaja hanya pada lab.

**Respons:** SSH gagal karena `StrictHostKeyChecking=yes`. JalaTantra/Ansible tidak boleh menerima key baru secara otomatis.

**Pemulihan:** verifikasi fingerprint target melalui jalur terpercaya, perbarui known-hosts root-only, lalu ulangi audit baca-saja.

### Skenario K — Password salah dan akun dinonaktifkan

Uji beberapa login dengan password salah, lalu nonaktifkan akun test dari Admin.

**Respons:**

- password salah menghasilkan 401;
- terlalu banyak percobaan menghasilkan 429 sementara;
- akun nonaktif tidak dapat login;
- sesi akun yang dinonaktifkan dicabut;
- password tidak pernah ditampilkan kembali di API.

### Skenario L — Viewer mencoba mengubah data

Login sebagai Viewer dan coba membuka URL Otomasi atau mengirim POST melalui browser/curl.

**Respons:**

- menu yang tidak boleh dilihat tersembunyi;
- direct navigation dikembalikan ke Ringkasan;
- write endpoint mengembalikan 403;
- tidak ada perubahan database.

### Skenario M — Server reboot

Lakukan hanya pada jadwal maintenance yang disetujui.

**Sebelum reboot:**

```bash
sudo systemctl is-active mariadb prometheus grafana-server jalatantra jalatantra-worker
```

**Sesudah reboot:**

1. pastikan semua service aktif;
2. jalankan `curl /api/health`;
3. jalankan `ss -lntp` untuk listener tunnel;
4. jalankan Ansible ping;
5. jalankan `check_local.py` langsung di server;
6. pastikan WSL dijaga hidup dari Windows.

## 6. Checklist hasil

```text
[ ] Portal health OK
[ ] MariaDB active
[ ] Worker active dan heartbeat baru
[ ] Prometheus targets UP
[ ] Grafana health OK
[ ] Ubuntu WSL pong
[ ] Kali WSL pong
[ ] Reverse listener tersedia
[ ] Node Exporter metrics tersedia
[ ] Demo dan Real tidak bercampur
[ ] Viewer scope benar
[ ] Operator tidak dapat approve
[ ] Admin dapat approve dengan konfirmasi nama
[ ] Preflight gagal tertutup saat target mati
[ ] Tidak ada fake zero pada metrik kosong
[ ] Audit event tercatat
[ ] Cleanup data test selesai
```

Jika salah satu item gagal, tulis command, waktu UTC, host, output error, dan tindakan pemulihan. Jangan hanya menulis “gagal” atau “sudah diperbaiki”.
