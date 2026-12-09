# Panduan Uji Realtime JalaTantra di Server Kampus

Panduan ini adalah prosedur uji manual untuk deployment JalaTantra yang telah
terpasang pada **satu server Ubuntu 24.04 all-in-one**. Gunakan panduan ini
setelah server dinyatakan sehat. Panduan ini tidak memasang VM baru, tidak
membuka port aplikasi ke jaringan, dan tidak menguji restart layanan kritis
pada server kampus.

## 1. Batas pengujian

Konfigurasi deployment saat ini:

- portal JalaTantra, worker, MariaDB, BIND9, Prometheus, Node Exporter, dan
  Grafana berjalan pada server yang sama;
- portal, Grafana, Prometheus, dan Node Exporter hanya mendengarkan loopback;
- akses dari komputer Windows dilakukan dengan SSH tunnel;
- lingkungan **Demo** adalah simulasi terisolasi;
- lingkungan **Real** saat ini memantau `localhost` pada server;
- tindakan perubahan pada host kampus belum menjadi bagian uji awal.

Jangan mengikuti draft pengujian yang meminta lima VM, mengubah listener ke
`0.0.0.0`, membuka port `3080` langsung ke jaringan, mematikan SSH server,
atau membuat user Ansible dengan `NOPASSWD:ALL`. Semua itu tidak diperlukan dan
mengurangi keamanan deployment saat ini.

> **Penting:** status layanan Real adalah fakta saat pengujian. SSH pada server
> kampus dapat berstatus **UP** karena memang dipakai untuk akses administrator.
> Hasil yang benar adalah status aktual, bukan memaksakan SSH harus DOWN.

---

## 2. Sebelum mulai

Siapkan:

1. komputer Windows dengan perintah `ssh`;
2. akun SSH server yang berwenang;
3. akun portal admin yang dibuat saat deploy;
4. dua password baru untuk akun uji Viewer dan Operator;
5. satu berkas catatan hasil uji.

Jangan menyimpan password di source code, Git, screenshot, atau laporan publik.
Jika password awal admin masih digunakan, ubah melalui menu profil sebelum
melanjutkan pengujian panjang.

### 2.1 Pemeriksaan server awal

Masuk ke server dari Command Prompt Windows:

```bat
ssh USER_SERVER@SERVER_IP
```

Di server, jalankan:

```bash
sudo systemctl is-active \
  mariadb prometheus prometheus-node-exporter grafana-server named \
  jalatantra jalatantra-worker
curl -fsS http://127.0.0.1:3080/api/health
```

Harapan:

- tujuh baris `active`;
- health API mengembalikan `{"ok":true}`.

Jika ada layanan tidak `active`, **jangan** lanjut ke pengujian UI. Kumpulkan
log berikut untuk analisis:

```bash
sudo journalctl -u jalatantra -u jalatantra-worker -n 100 --no-pager
```

---

## 3. Membuka akses aman dari Windows

Di Command Prompt Windows, buka terminal baru dan biarkan tetap berjalan:

```bat
ssh -N -L 3080:127.0.0.1:3080 -L 3000:127.0.0.1:3000 -L 9090:127.0.0.1:9090 USER_SERVER@SERVER_IP
```

Masukkan password SSH ketika diminta. Jangan tutup terminal tunnel selama
pengujian.

Buka browser:

| Layanan | Alamat browser |
|---|---|
| Portal JalaTantra | `http://127.0.0.1:3080` |
| Grafana | `http://127.0.0.1:3000` |
| Prometheus | `http://127.0.0.1:9090` |

Tidak ada alasan untuk membuka `http://SERVER_IP:3080` secara langsung. Bila
alamat itu dapat dibuka dari jaringan, catat sebagai temuan keamanan.

---

## 4. Urutan uji realtime yang aman

Lakukan tahap berikut secara berurutan. Berhenti dan catat temuan bila hasilnya
tidak sesuai; jangan menutupi kegagalan dengan mengubah database atau log
secara manual.

### Tahap A — Login, sesi, dan halaman ringkasan

1. Buka portal melalui tunnel dan login sebagai admin.
2. Pastikan Ringkasan tampil tanpa error browser.
3. Muat ulang halaman; sesi harus tetap aktif.
4. Klik menu profil lalu logout.
5. Tekan tombol Back browser; halaman tidak boleh memulihkan sesi.
6. Login kembali sebagai admin.

**Lulus bila:** login berhasil, dashboard termuat, logout mencabut sesi, dan
halaman tidak menampilkan stack trace atau pesan error internal.

### Tahap B — Pisahkan Demo dan Real

1. Di header, pilih **Demo**.
2. Pastikan banner menyebut lingkungan simulasi/sintetis.
3. Pastikan perangkat demo bawaan terlihat, termasuk `app01`, `backup01`, dan
   `branch-offline01`.
4. Beralih ke **Real**.
5. Pastikan hanya perangkat nyata yang telah didaftarkan muncul; deployment
   awal menampilkan `localhost`.
6. Kembali ke Demo dan pastikan data Real tidak muncul di sana.

**Lulus bila:** data, badge, insiden, dan aktivitas tidak bercampur antar
lingkungan.

### Tahap C — Perangkat, inspeksi, dan insiden Demo

1. Di Demo, buka detail `app01` lalu jalankan **Periksa layanan**.
2. Tunggu pekerjaan selesai dan lihat hasil per layanan serta latensinya.
3. Buka **Insiden**; gangguan SSH simulasi pada `app01` harus dapat tercatat
   sebagai insiden.
4. Akui insiden, lalu selesaikan dengan catatan bermakna.
5. Buka `backup01` dan pastikan indikator kapasitas tinggi ditampilkan sebagai
   kondisi perhatian, bukan klaim sehat.
6. Buka `branch-offline01`; status offline harus terlihat sebagai gangguan.

**Lulus bila:** hasil pemeriksaan, status perangkat, insiden, dan Aktivitas
berubah secara realtime tanpa mencampur data Real.

### Tahap D — Akun, peran, dan pencabutan sesi

Sebagai admin:

1. Buka **Pengguna**.
2. Buat satu akun Viewer dan satu akun Operator dengan password berbeda.
3. Login Viewer di jendela Incognito atau browser lain.
4. Pastikan Viewer dapat membaca data tetapi tidak melihat kontrol administrasi,
   impor kandidat, persetujuan, atau perubahan inventaris.
5. Login Operator di jendela lain.
6. Pastikan Operator dapat membuat perangkat Demo, menjalankan pemeriksaan,
   mengajukan pekerjaan, dan mengimpor kandidat; Operator tidak dapat membuka
   atau menyetujui menu Pengguna.
7. Kembali sebagai admin dan nonaktifkan akun Viewer uji.
8. Di jendela Viewer, muat ulang halaman atau lakukan aksi baca; sesi harus
   menjadi tidak sah dan meminta login kembali.
9. Jangan mencoba menonaktifkan akun admin sendiri atau satu-satunya admin;
   sistem harus menolak untuk mencegah lockout.

**Lulus bila:** setiap peran hanya mendapat kemampuan yang sesuai dan
penonaktifan akun langsung mencabut sesi.

### Tahap E — Impor kandidat IP tanpa kontak jaringan

Masuk sebagai Operator dan pilih **Perangkat → Impor daftar IP**. Masukkan:

```text
address,name,site,kind,notes
192.0.2.250,node-uji-demo,Laboratorium,server,Kandidat dokumentasi; tidak boleh dihubungi otomatis
```

1. Simpan impor.
2. Pastikan kandidat muncul pada daftar kandidat, bukan inventaris aktif.
3. Pastikan tidak ada job, pemeriksaan, metrik, atau Ansible yang otomatis
   berjalan.
4. Konversi kandidat ke perangkat **Demo** secara eksplisit.
5. Pastikan perangkat yang dihasilkan masih berstatus belum diperiksa/unknown.
6. Arsipkan perangkat uji setelah selesai.

`192.0.2.250` adalah alamat dokumentasi dan tidak boleh dipakai sebagai target
nyata. Pengujian ini tidak melakukan koneksi ke alamat tersebut.

**Lulus bila:** impor hanya menyimpan kandidat; konversi eksplisit baru membuat
inventaris.

### Tahap F — Approval dan otomasi Demo

Gunakan **perangkat Demo** untuk uji persetujuan awal. Mode Demo tidak menjalankan
Ansible pada host nyata.

1. Sebagai Operator, buat rencana `ensure_service` pada perangkat Demo.
2. Pastikan status menjadi menunggu persetujuan.
3. Sebagai admin, coba setujui dengan nama perangkat salah; sistem harus
   menolak.
4. Setujui dengan nama perangkat yang tepat.
5. Tunggu worker menyelesaikan pekerjaan.
6. Buka log pekerjaan; log harus menyatakan mode simulasi dan tidak boleh
   mengklaim perubahan pada host kampus.
7. Uji satu pekerjaan dibatalkan sebelum disetujui; status harus menjadi
   Dibatalkan dan tidak dieksekusi.
8. Ajukan `audit`, `collect_evidence`, atau `diagnose`; ketiganya baca-saja dan
   tidak memerlukan persetujuan.

**Lulus bila:** approval admin, konfirmasi nama, pembatalan, log, dan audit trail
berfungsi; tidak ada perubahan host nyata.

### Tahap G — Asisten AI tanpa provider eksternal

Jika AI provider belum dikonfigurasi, ini adalah perilaku yang diharapkan:

1. Buka detail insiden Demo.
2. Pilih analisis atau saran tindak lanjut.
3. Pastikan hasil diberi badge **FAKTA LOKAL** atau keterangan setara.
4. Buka **Tanya asisten** dan gunakan opsi prioritas insiden atau handover.
5. Beralih Demo ↔ Real lalu lakukan pertanyaan yang setara.

**Lulus bila:** hasil bersifat baca-saja, tidak mengubah perangkat/insiden/job,
dan konteks Demo maupun Real tidak bercampur. Jangan memasukkan kunci API atau
App Password Gmail sebelum tahap konfigurasi khusus disetujui.

### Tahap H — Target Real WSL: Node Exporter dan audit baca-saja

Selain `localhost`, deployment ini telah memiliki dua target Real khusus untuk
uji realtime:

| Perangkat JalaTantra | Alamat inventaris | Target lokal | Layanan yang diuji | Akses dari server |
|---|---|---|---|---|
| `wsl-ubuntu-target` | `127.0.0.2` | WSL Ubuntu | Node Exporter | reverse SSH loopback `127.0.0.2:9100` |
| `wsl-kali-target` | `127.0.0.3` | WSL Kali | Node Exporter | reverse SSH loopback `127.0.0.3:9100` |

Keduanya sengaja menggunakan alamat loopback virtual pada server. Tidak ada
port WSL yang dibuka ke jaringan kampus. SSH internal target dipakai hanya oleh
Ansible untuk `audit` baca-saja pada port khusus loopback; aplikasi hanya
menampilkan dan memeriksa layanan Node Exporter pada port standar `9100`.

#### H.1 Pemasangan target WSL yang sudah diterapkan

WSL harus tetap berstatus `Running` agar systemd dan reverse tunnel tetap hidup.
Dari Windows, jalankan dua terminal terpisah dan tahan prosesnya selama pengujian:

```powershell
powershell.exe -ExecutionPolicy Bypass -File tools/keepalive_wsl.ps1 -Distribution Ubuntu
powershell.exe -ExecutionPolicy Bypass -File tools/keepalive_wsl.ps1 -Distribution kali-linux
```

Hentikan dengan `Ctrl+C` setelah pengujian. Jangan menjalankan `wsl --unregister`
dan jangan menghapus VHDX.

Lakukan langkah berikut hanya bila ingin membangun ulang atau menambah target
WSL lain. Jalankan sebagai root di masing-masing WSL.

**Ubuntu WSL** memasang SSH dan Node Exporter:

```bash
apt-get update
apt-get install -y openssh-server prometheus-node-exporter
systemctl enable --now ssh prometheus-node-exporter
```

**Kali WSL** memasang Node Exporter. Bila `apt update` menolak repository karena
kunci archive kedaluwarsa, perbarui paket `kali-archive-keyring` dari sumber
Kali yang tervalidasi terlebih dahulu; jangan menonaktifkan pemeriksaan tanda
tangan APT.

```bash
apt-get update
apt-get install -y prometheus-node-exporter
systemctl enable --now ssh prometheus-node-exporter
```

Buat akun audit tanpa password dan tanpa hak `sudo`. Dari server kampus, ambil
kunci publik yang dipakai worker:

```bash
sudo cat /etc/jalatantra/wsl-target_ed25519.pub
```

Di setiap target WSL, masukkan output tersebut sebagai satu baris pada
`/home/jtagent/.ssh/authorized_keys`:

```bash
useradd --create-home --shell /bin/bash jtagent 2>/dev/null || true
install -d -o jtagent -g jtagent -m 0700 /home/jtagent/.ssh
install -o jtagent -g jtagent -m 0600 /dev/null /home/jtagent/.ssh/authorized_keys
nano /home/jtagent/.ssh/authorized_keys
chown -R jtagent:jtagent /home/jtagent/.ssh
```

Jangan memberi `jtagent` akses `sudo`, jangan mengizinkan root login, dan jangan
menggunakan `NOPASSWD:ALL`.

Node Exporter harus hanya mendengar pada loopback WSL. Ubuntu memakai `9100`;
Kali memakai `9101` agar tidak konflik pada jaringan WSL yang sama:

```bash
# Ubuntu WSL
printf '%s\n' 'ARGS="--web.listen-address=127.0.0.1:9100"' \
  > /etc/default/prometheus-node-exporter
systemctl restart prometheus-node-exporter

# Kali WSL
printf '%s\n' 'ARGS="--web.listen-address=127.0.0.1:9101"' \
  > /etc/default/prometheus-node-exporter
systemctl restart prometheus-node-exporter
```

Setiap WSL membuat pasangan kunci reverse tunnel sendiri dan menyimpan host key
server kampus yang sudah diverifikasi:

```bash
install -d -o root -g root -m 0700 /etc/jalatantra
ssh-keygen -q -t ed25519 -N '' -f /etc/jalatantra/reverse_tunnel_ed25519
ssh-keyscan -t ed25519 SERVER_IP > /etc/jalatantra/server_known_hosts
ssh-keygen -lf /etc/jalatantra/server_known_hosts
```

Cocokkan fingerprint server dengan fingerprint yang dipercaya sebelum
melanjutkan. Di server, administrator mengizinkan public key WSL secara ketat
pada `~a1-8/.ssh/authorized_keys` menggunakan opsi `no-agent-forwarding`,
`no-pty`, `no-user-rc`, `no-X11-forwarding`, serta `permitlisten` untuk alamat
dan port target saja. Server juga memakai `GatewayPorts clientspecified`; hal
ini hanya mengizinkan listener yang diminta pada loopback, bukan pada alamat
jaringan kampus.

Unit `jalatantra-reverse-tunnel.service` pada Ubuntu WSL meneruskan:

```text
127.0.0.2:2222 -> 127.0.0.1:2222 (SSH audit)
127.0.0.2:9100 -> 127.0.0.1:9100 (Node Exporter)
```

Unit yang sama pada Kali WSL meneruskan:

```text
127.0.0.3:2223 -> 127.0.0.1:2223 (SSH audit)
127.0.0.3:9100 -> 127.0.0.1:9101 (Node Exporter)
```

Verifikasi unit di masing-masing WSL:

```bash
systemctl is-active jalatantra-reverse-tunnel ssh prometheus-node-exporter
```

Dari server kampus, verifikasi kondisi yang benar-benar dipakai Ansible dan
Prometheus:

```bash
sudo ss -lntp | grep -E ':(2222|22023|9100)\\b'
sudo ANSIBLE_CONFIG=/etc/jalatantra/ansible.cfg \
  ansible -i /etc/jalatantra/automation-inventory.yml wsl_ubuntu,wsl_kali -m ping -o
curl -fsS http://127.0.0.2:9100/metrics | grep -m1 node_exporter_build_info
curl -fsS http://127.0.0.3:9100/metrics | grep -m1 node_exporter_build_info
```

Harapan: kedua target Ansible `SUCCESS => pong`, listener reverse terbuka, dan
kedua endpoint metrik merespons. Status `systemctl active` saja belum cukup jika
WSL berhenti setelah terminal selesai.

#### H.2 Menghubungkan target ke JalaTantra

Konfigurasi deployment server telah memasukkan:

- `127.0.0.2` dan `127.0.0.3` ke `jalatantra_allowed_networks` melalui jaringan
  loopback `127.0.0.0/8`;
- kedua alamat ke `jalatantra_managed_hosts`;
- host Ansible `wsl_ubuntu` dan `wsl_kali` dengan akun `jtagent`, kunci privat
  worker, host key checking aktif, dan `ansible_become: false`;
- target Prometheus `127.0.0.2:9100` serta `127.0.0.3:9100`;
- perangkat Real `wsl-ubuntu-target` dan `wsl-kali-target`, masing-masing
  dengan layanan `node_exporter` dan exporter port `9100`.

Untuk memeriksa konektivitas dari server tanpa mengubah target:

```bash
sudo ANSIBLE_CONFIG=/etc/jalatantra/ansible.cfg \
  ansible -i /etc/jalatantra/automation-inventory.yml \
  wsl_ubuntu,wsl_kali -m ping

curl -fsS http://127.0.0.2:9100/metrics | grep -m1 node_exporter_build_info
curl -fsS http://127.0.0.3:9100/metrics | grep -m1 node_exporter_build_info
```

Harapan: dua hasil Ansible `pong` dan dua metrik Node Exporter. Dari Prometheus,
pastikan tiga target Node Exporter (server, Ubuntu WSL, Kali WSL) berstatus UP.

#### H.3 Atur relasi Topologi dari UI

Topologi JalaTantra adalah **relasi inventaris yang dikelola manual**, bukan
hasil penemuan fisik otomatis seperti LLDP, CDP, SNMP, ARP, atau switch-port
mapping. Garis `A → B` menyatakan perangkat B ditempatkan di bawah perangkat
induk A untuk membantu membaca rute operasional; garis tersebut tidak menjadi
bukti kabel atau jalur jaringan fisik.

1. Pilih **Real → Topologi**.
2. Pilih simpul target WSL pada peta atau daftar pilihan.
3. Klik **Atur koneksi induk**.
4. Pilih `localhost` sebagai perangkat induk, lalu simpan.
5. Ulangi untuk target WSL lainnya.
6. Pastikan penghitung koneksi bertambah dan garis dari `localhost` ke setiap
   target tampil di peta.
7. Pilih simpul target untuk memastikan bagian **Rute inventaris** menyatakan
   `localhost` lalu nama target.

Menyimpan relasi ini hanya mengubah inventaris dan jejak audit. Tidak ada
penemuan jaringan, probe, Ansible, atau perubahan layanan yang dijalankan.
Kosongkan pilihan induk untuk melepaskan koneksi. Server menolak relasi lintas
lingkungan, perangkat induk yang diarsipkan, serta siklus topologi.

#### H.4 Uji manual monitoring dan audit di aplikasi

1. Buka portal melalui tunnel dan pilih **Real**.
2. Pastikan `wsl-ubuntu-target` serta `wsl-kali-target` muncul di daftar
   perangkat.
3. Pada masing-masing perangkat, klik **Periksa layanan**.
4. Harapan: `Node Exporter` berstatus **UP**, dengan latensi terukur.
5. Buka panel metrik tiap perangkat. Tunggu sedikitnya dua scrape Prometheus
   (sekitar 30 detik) untuk grafik CPU, memori, disk, RX, dan TX.
6. Ajukan otomasi `audit` pada masing-masing perangkat.
7. Harapan: job selesai tanpa persetujuan; log memuat `PLAY RECAP`; tidak ada
   perubahan konfigurasi WSL.
8. Ajukan `collect_evidence` bila ingin bukti uptime/listener/disk secara
   baca-saja.
9. Buka **Aktivitas** dan pastikan pemeriksaan serta job audit tercatat dengan
   aktor dan waktu yang benar.

Hasil uji yang telah diverifikasi pada saat pemasangan:

- kedua pemeriksaan Node Exporter berhasil dengan status UP;
- audit Ansible kedua target berhasil dan memuat `PLAY RECAP`;
- Prometheus menerima `up=1` serta metrik memori dari kedua target;
- reverse tunnel, SSH target, dan Node Exporter masing-masing berstatus active.

**Batas penting target WSL ini:** jangan memakai `ensure_service`,
`restart_service`, `reload_service`, atau auto-approve pada target tersebut.
Akun `jtagent` memang tidak mempunyai privilege untuk perubahan. Target ini
sengaja dibuat untuk memvalidasi inventaris Real, konektivitas, metrik,
pemeriksaan, audit, bukti sistem, isolasi jaringan, dan audit trail secara aman.

#### H.4 Menambah target WSL atau layanan lain nanti

Untuk target lain, pilih alamat loopback virtual yang belum dipakai (misalnya
`127.0.0.4`) dan port exporter internal yang unik bila WSL berbagi jaringan.
Tambahkan target tersebut ke konfigurasi deployment eksternal:

- `prometheus_node_exporter_targets`;
- `jalatantra_managed_hosts`;
- `jalatantra_automation_hosts`;
- listener `permitlisten` kunci reverse tunnel;
- inventory Real melalui UI atau API.

Kemudian jalankan playbook dari server dan validasi Prometheus sebelum perangkat
muncul sebagai kandidat uji. Untuk layanan berbeda, tambahkan hanya layanan yang
memang ada di katalog kebijakan aplikasi; jangan memperluas whitelist atau hak
sudo tanpa penilaian keamanan baru.

#### H.5 Real localhost: tetap baca-saja

Pada perangkat `localhost`, lakukan hanya pemeriksaan, audit, bukti sistem, dan
diagnosis baca-saja. Bandingkan hasil dengan server:

```bash
sudo systemctl is-active ssh named mariadb prometheus grafana-server prometheus-node-exporter
```

SSH pada server kampus dapat berstatus UP karena dipakai untuk akses
administrator; hasil yang benar adalah kondisi aktual.

**Jangan lakukan pada server kampus maupun target WSL saat tahap ini:**

- `ensure_service`;
- `restart_service`;
- `reload_service`;
- auto-approve;
- menghentikan SSH, MariaDB, Prometheus, Grafana, BIND9, atau Node Exporter.

Pengujian perubahan Real baru boleh dilakukan setelah ada host uji khusus,
jendela pemeliharaan, allowlist, `managed_hosts`, dan `automation_hosts` yang
disetujui. Gunakan layanan non-kritis pada host uji, bukan server control/app.

### Tahap I — Monitoring dan dashboard

1. Buka Prometheus melalui `http://127.0.0.1:9090/targets`.
2. Pastikan target `prometheus` dan `node_exporter` berstatus **UP**.
3. Buka Grafana melalui `http://127.0.0.1:3000` dan login dengan akun Grafana.
4. Buka dashboard yang diprovision.
5. Di Portal → Real → `localhost`, pastikan metrik yang tampil konsisten dengan
   keadaan monitor.
6. Di Portal → Demo, pastikan metrik diberi label sintetis.

Di server, pemeriksaan otomatis tambahan dapat dijalankan oleh administrator:

```bash
cd /opt/jalatantra-src
sudo python3 tools/build_dashboards.py --check
sudo python3 tools/check_local.py
```

**Lulus bila:** target Prometheus UP, Grafana sehat, metrik Real berasal dari
kolektor sebenarnya, dan metrik Demo tetap ditandai sintetis.

---

## 5. Pengamatan selama pengujian

Saat menguji UI, buka sesi SSH kedua ke server dan gunakan salah satu perintah
berikut bila diperlukan:

```bash
sudo journalctl -u jalatantra -f
sudo journalctl -u jalatantra-worker -f
```

Amati:

- request UI normal menghasilkan kode 2xx;
- percobaan peran yang dilarang menghasilkan 401/403/409, tanpa stack trace;
- job Demo berubah dari antrean ke selesai atau dibatalkan;
- worker tidak memicu Ansible untuk aksi Demo;
- audit mencatat aktor dan waktu setiap tindakan.

Di browser DevTools, respons `401` untuk pemeriksaan sesi awal sebelum login
adalah normal. Setelah login, request portal yang dibutuhkan harus berhasil.

---

## 6. SMTP dan tindakan Real terkontrol

Kedua fitur berikut **belum merupakan bagian pengujian awal**:

### SMTP Gmail

Jangan aktifkan SMTP tanpa Gmail App Password khusus. Saat App Password sudah
tersedia, aktifkan melalui Vault sesuai [panduan deployment](01-panduan-integrasi-server.md),
lalu buat satu event Demo dan pastikan subject berawalan `[DEMO]`. Jangan pernah
menaruh App Password di chat, source code, atau command line.

### Perubahan layanan Real

Sebelum uji `ensure_service`, `restart_service`, atau `reload_service`, siapkan
host uji terpisah. Host tersebut harus masuk allowlist dan inventaris otomasi
melalui deployment Ansible. Rencana uji harus menyebut layanan non-kritis,
persetujuan admin, waktu uji, pemulihan, dan rollback. Tanpa kondisi tersebut,
hanya uji baca-saja yang diizinkan.

---

## 7. Pembersihan setelah selesai

1. Nonaktifkan atau hapus akun Viewer/Operator uji melalui menu **Pengguna**.
2. Arsipkan perangkat Demo hasil konversi kandidat IP.
3. Batalkan pekerjaan yang masih menunggu atau antrean.
4. Logout dari semua jendela browser.
5. Tutup terminal SSH tunnel dengan `Ctrl+C`.
6. Simpan tanggal pengujian, commit yang diuji, hasil tiap tahap, dan screenshot
   temuan tanpa memasukkan password.

---

## 8. Kriteria lulus

Pengujian realtime awal diterima bila semua kondisi berikut terpenuhi:

- [ ] Seluruh layanan inti `active` dan health API `ok`.
- [ ] Portal, Grafana, dan Prometheus hanya diakses melalui SSH tunnel.
- [ ] Login, logout, dan sesi berfungsi.
- [ ] Demo dan Real terisolasi.
- [ ] Viewer, Operator, dan Admin mematuhi batas peran.
- [ ] Impor kandidat IP tidak menghubungi alamat secara otomatis.
- [ ] Approval dan job simulasi Demo tercatat tanpa perubahan host nyata.
- [ ] AI fallback lokal bersifat baca-saja.
- [ ] Audit Real localhost melaporkan kondisi layanan aktual.
- [ ] Prometheus dan Grafana sehat; target monitoring UP.
- [ ] Tidak ada perubahan layanan kritis pada server kampus.

Setiap kegagalan terhadap kolom harapan adalah temuan. Catat langkah reproduksi,
waktu, lingkungan, tangkapan layar yang tidak mengandung rahasia, serta log
relevan sebelum meminta perbaikan.
