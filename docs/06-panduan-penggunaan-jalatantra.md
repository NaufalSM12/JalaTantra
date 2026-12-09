# Panduan Penggunaan JalaTantra

Panduan ini menjelaskan penggunaan JalaTantra dari login sampai pengelolaan perangkat, pemeriksaan, insiden, otomasi, topologi, dan logout.

## 1. Cara masuk

Akses portal melalui alamat loopback atau SSH tunnel:

```text
http://127.0.0.1:3080
```

Jika server berada pada host kampus, buka tunnel dari Windows:

```bash
ssh -N -L 3080:127.0.0.1:3080 \
  -L 3000:127.0.0.1:3000 \
  -L 9090:127.0.0.1:9090 \
  USER_SERVER@SERVER_IP
```

Masukkan username dan password portal pada halaman login. Username dan password portal berbeda dari akun SSH server.

- Username admin awal dibuat saat deployment.
- Password awal diberikan saat proses deployment dan tidak disimpan dalam source code.
- Setelah login pertama, buka menu profil → **Ubah kata sandi**.
- Password baru minimal 8 karakter.
- Jangan menaruh password di Git, screenshot, laporan publik, atau file konfigurasi repository.

Jika lupa password, Admin dapat mereset password akun lain dari menu **Pengguna**. Untuk akun sendiri, gunakan **Ubah kata sandi**.

## 2. Peran pengguna

### Admin

Admin dapat:

- melihat seluruh fungsi yang tersedia;
- menambah, mengubah, dan mengarsipkan perangkat;
- mengelola user dan role;
- mengaktifkan/nonaktifkan akun;
- mereset password dan mencabut sesi;
- mengaktifkan auto-approve per perangkat;
- menyetujui pekerjaan yang membutuhkan approval;
- mengakses pengaturan AI.

### Operator

Operator dapat:

- mengelola inventaris perangkat;
- menjalankan pemeriksaan;
- membuat dan menangani insiden;
- mengajukan pekerjaan otomasi;
- membatalkan pekerjaan milik sendiri;
- menjalankan audit, diagnosis, dan pengumpulan bukti baca-saja.

Operator tidak dapat menyetujui pekerjaan atau mengelola user.

### Viewer

Viewer hanya melihat:

- Ringkasan;
- Perangkat;
- Topologi;
- Insiden.

Viewer tidak melihat menu Otomasi, Aktivitas, atau Pengguna. Viewer tidak dapat mengubah inventaris, menjalankan pemeriksaan, membuat pekerjaan, atau mengubah insiden.

## 3. Demo dan Real

Gunakan pemisah lingkungan pada bagian atas portal.

### Demo

Demo adalah simulasi sintetis persisten. Tidak ada koneksi jaringan ke perangkat Demo. Demo digunakan untuk:

- latihan navigasi;
- latihan pemeriksaan;
- latihan insiden;
- latihan approval;
- latihan otomasi tanpa mengubah host nyata.

Data Demo dapat berisi skenario sengaja seperti layanan gagal, perangkat offline, dan disk tinggi.

### Real

Real mewakili perangkat aktual atau target yang telah didaftarkan administrator sistem. Real dapat melakukan pemeriksaan jaringan dan audit Ansible sesuai allowlist.

Mode Real tidak otomatis mengubah perangkat hanya karena halaman dibuka. Perubahan harus melalui pekerjaan yang disetujui dan dijalankan worker.

## 4. Ringkasan

Halaman Ringkasan menampilkan:

- jumlah perangkat;
- perangkat UP, warning, DOWN, atau unknown;
- insiden terbuka;
- pekerjaan tertunda;
- aktivitas terbaru;
- kesehatan worker.

`unknown` bukan berarti sehat. Status unknown berarti belum ada pemeriksaan valid, data sudah kedaluwarsa, atau exporter tidak tersedia.

## 5. Perangkat

### Menambah perangkat

1. Buka **Perangkat**.
2. Pilih lingkungan Demo atau Real.
3. Klik **Tambah perangkat**.
4. Isi nama perangkat dengan huruf, angka, titik, garis bawah, atau tanda hubung.
5. Masukkan alamat IP literal, bukan hostname.
6. Pilih jenis perangkat.
7. Pilih layanan yang dipantau.
8. Isi lokasi dan catatan jika diperlukan.
9. Simpan.

Untuk Real, perangkat hanya dapat diperiksa jika alamat masuk allowlist. Otomasi hanya berjalan jika alamat juga terdaftar sebagai managed host oleh administrator sistem.

### Mengubah perangkat

Perubahan perangkat mengatur status menjadi unknown dan menghapus validitas pemeriksaan lama. Jika ada pekerjaan aktif pada perangkat, perubahan akan ditolak sampai pekerjaan selesai atau dibatalkan.

### Mengarsipkan perangkat

Arsip tidak menghapus riwayat. Perangkat yang masih memiliki perangkat anak tidak dapat diarsipkan sebelum relasi anak dipindahkan.

## 6. Topologi

Topologi adalah relasi inventaris manual, bukan penemuan fisik.

Garis dari perangkat induk ke perangkat anak berarti hubungan organisatoris atau operasional yang Anda catat. Garis itu bukan bukti kabel, LLDP, CDP, ARP, SNMP, atau jalur paket.

Admin/Operator dapat mengatur **Perangkat induk** dari detail topologi atau detail perangkat. Viewer hanya dapat membaca hasilnya.

## 7. Pemeriksaan layanan

Klik **Periksa layanan** pada detail perangkat.

- Demo memakai state simulasi.
- Real memeriksa layanan yang terdaftar melalui probe yang ditentukan aplikasi.
- Pemeriksaan gagal dapat membuat insiden otomatis.
- Pemeriksaan selesai tidak selalu berarti perangkat sehat; lihat status setiap layanan.

Pemeriksaan Real tidak menjalankan perintah bebas dan tidak memindai seluruh port.

## 8. Insiden

Insiden dapat berasal dari:

- layanan yang gagal diperiksa;
- anomali metrik;
- insiden manual.

Alur umum:

1. Buka detail insiden.
2. Akui/ambil penanganan dengan catatan.
3. Jalankan diagnosis baca-saja jika diperlukan.
4. Selesaikan insiden dengan catatan bermakna.

Catatan penyelesaian wajib menjelaskan hasil penanganan. Diagnosis yang berhasil dapat dilampirkan ke insiden terbuka.

## 9. Otomasi

Menu Otomasi tersedia untuk Admin dan Operator.

### Aksi baca-saja

- Audit perangkat.
- Diagnosis perangkat.

Aksi baca-saja tidak mengubah konfigurasi target. Diagnosis perangkat membutuhkan layanan yang terdaftar dan mengumpulkan status layanan, log terakhir, unit gagal, disk, memory, uptime, dan listener; hasilnya dapat dilampirkan ke insiden.

### Aksi perubahan

- Pastikan layanan aktif.
- Restart layanan.
- Muat ulang layanan yang diizinkan.

Alur perubahan:

1. Operator membuat rencana.
2. Sistem memeriksa target, layanan, environment, allowlist, dan managed host.
3. Pekerjaan masuk `awaiting_approval`, kecuali auto-approve aktif pada perangkat.
4. Admin mengetik nama perangkat persis untuk menyetujui.
5. Worker melakukan preflight Ansible pada target Real.
6. Jika preflight gagal, perubahan tidak dijalankan.
7. Worker menjalankan playbook tetap.
8. Worker melakukan verifikasi setelah aksi.
9. Hasil, log, status, dan audit tersimpan.

Restart layanan SSH ditolak karena SSH adalah jalur kontrol Ansible.

## 10. Jadwal manual tindakan

Pemeriksaan layanan tetap berjalan otomatis setiap 60 detik untuk memantau kondisi perangkat. Itu bukan jadwal perubahan layanan.

Untuk Audit, Diagnosis, atau perubahan layanan berulang, buka **Otomasi** lalu pilih **Jadwalkan tindakan**. Anda menentukan sendiri:

- perangkat target;
- aksi dan layanan bila diperlukan;
- angka interval sendiri;
- satuan detik, menit, jam, atau hari;
- waktu mulai.

Jadwal dapat dijeda, dilanjutkan, atau dihapus dari tabel **Jadwal manual Anda**. Ketika jadwal jatuh tempo, worker membuat pekerjaan biasa sehingga hasil, approval, log, dan verifikasi tetap terlihat di Riwayat pekerjaan. Jadwal perubahan layanan tetap menunggu approval Admin kecuali perangkat telah memiliki auto-approve yang memang diaktifkan sebelumnya.

## 11. Auto-approve

Auto-approve hanya dapat diaktifkan Admin pada perangkat tertentu.

Auto-approve tidak menghapus validasi alamat, layanan, action allowlist, preflight, verifikasi, atau audit. Auto-approve hanya melewati langkah approval terpisah untuk aksi yang memang diizinkan.

Gunakan fitur ini hanya pada target yang stabil dan dipahami risikonya.

## 11. Aktivitas dan audit

Aktivitas berisi jejak login, perubahan inventaris, permintaan pekerjaan, approval, pembatalan, hasil worker, dan perubahan akun.

Audit digunakan untuk menjawab:

- siapa melakukan tindakan;
- kapan tindakan dilakukan;
- pada environment apa;
- perangkat mana yang terlibat;
- apakah tindakan berhasil atau gagal.

## 12. AI dan Grafana

AI bersifat opsional dan baca-saja. AI tidak menyetujui atau menjalankan pekerjaan. Jika provider tidak dikonfigurasi, JalaTantra dapat memakai fakta lokal/retrieval lokal.

Grafana adalah komponen monitoring internal, bukan antarmuka utama produk. JalaTantra tetap digunakan untuk inventaris, insiden, role, approval, otomasi, dan audit.

## 13. Logout dan keamanan sesi

Gunakan menu profil → **Keluar**. Logout menghapus sesi aktif. Admin juga dapat mencabut sesi user lain dari menu Pengguna.

Sesi memakai cookie HttpOnly/SameSite Strict, token CSRF, pembatasan Origin, dan batas percobaan login. Jangan membuka portal HTTP langsung ke internet; gunakan SSH tunnel atau HTTPS yang benar-benar dikonfigurasi.
