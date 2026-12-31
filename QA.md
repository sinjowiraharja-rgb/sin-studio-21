# Pemeriksaan kesiapan Sin Studio 21

## Terverifikasi

- `python check_ready.py` mendeteksi Python, Pillow, FFmpeg, Node.js, Agent Office, dan berkas utama di komputer ini.
- `python test_a1.py` lulus 11 tes. Cakupannya meliputi revisi dan persetujuan, render, QC, pemilihan ide, impor riset, status kantor, unggahan, dan metrik.
- JavaScript dashboard, perencanaan, dan distribusi lolos pemeriksaan sintaks Node.js.
- Dashboard menggunakan label status berbahasa Indonesia, bagian yang mudah dipindai, tata letak satu kolom pada layar kecil, serta fokus keyboard yang jelas.
- Ketika data berubah saat formulir aktif, dashboard mempertahankan isian dan meminta pengguna memuat ulang setelah menyalin draf.

## Belum terverifikasi di lingkungan ini

- Browser uji tidak dapat menjangkau `127.0.0.1` dari server yang dijalankan dalam sandbox. Screenshot, interaksi klik langsung, ukuran layar, dan pemeriksaan aksesibilitas otomatis belum dapat dilakukan.
- Rangkaian tes lengkap Agent Office menghasilkan 138 lulus, 4 gagal, dan 8 dilewati. Kegagalannya mencakup pembacaan status, halaman penyiapan, impor modul dari direktori sementara sandbox, dan aliran radio lokal. Tes radio yang dijalankan sendiri lulus. Aplikasi kantor perlu diuji melalui jendela lokal biasa.
- Panggilan OpenAI API langsung belum dijalankan. Tesnya memakai respons simulasi.

Jangan menyebut pemeriksaan visual atau integrasi AI langsung telah lulus sampai keduanya benar-benar dijalankan pada lingkungan yang dapat mengakses layanan terkait.
