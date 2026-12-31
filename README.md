# Sin Studio 21 · Tahap A1

Jalankan `Mulai.cmd` di Windows, lalu buka `http://127.0.0.1:8791/`. Biarkan jendela server tetap terbuka selama bekerja. Gunakan tombol **Buka karya** di kantor atau **Hari ini** untuk melihat IT-001. Dari kantor, memilih Nara juga membuka kartu tersebut.

Data berada di `Data/studio.sqlite` dalam folder ini. Saat pertama kali dijalankan, aplikasi membuat contoh IT-001. Permintaan revisi, naskah versi baru dan persetujuan dicatat di database. Tombol Demo pada kantor hanya mengubah tampilan sementara.

Tahap A1 ini menghubungkan satu contoh karya dan dua tampilan. Render video, Radar harian, kalender produksi dan koneksi layanan AI termasuk pekerjaan berikutnya. Memilih **Setujui naskah** hanya mencatat keputusan atas versi tersebut. Tidak ada unggahan atau panggilan API eksternal.

Untuk mengulang uji backend gunakan `python test_a1.py`. Uji menggunakan database sementara dan tidak mengubah `Data/studio.sqlite`.

## Agent Office

Sumber Agent Office versi 1.20.0 digunakan dari folder lokal terpisah. Unduh repositori resmi dari https://github.com/iskandarputra/agents_office lalu letakkan di `agents_office_app` atau jalankan dari salinan lokal. Sin Studio 21 menyediakan bridge event untuk mengirim status editorial ke Agent Office. Aplikasi tersebut menggunakan Node.js dan menampilkan sesi agen coding yang aktif. Koneksi Codex dasar sudah dipasang pada konfigurasi Codex lokal. Sesi yang telah berjalan sebelum koneksi perlu dimulai ulang agar muncul. Codex mungkin meminta Anda memercayai hook `office-hook.mjs` melalui perintah `/hooks` pada sesi baru.

Agent Office berjalan sendiri pada `http://127.0.0.1:4400/`. Tautan **Kantor agen nyata** tersedia pada halaman Hari ini. Data sesi Agent Office belum menjadi data karya editorial IT-001. Kantor tropis bawaan Sin Studio 21 tetap menjadi contoh alur editorial sampai integrasi kedua jenis data dirancang.

Sin Studio 21 kini mengirim event ringkas melalui antarmuka resmi Agent Office saat server dimulai dan ketika IT-001 berubah. Enam nama peran editorial muncul sebagai sumber `sin-studio-21`. Nara meminta perhatian saat naskah perlu ditinjau, lalu permintaan itu dibersihkan sesudah revisi atau persetujuan. Event ini berisi kode karya dan versi, tanpa isi naskah. Agent Office juga dapat menampilkan sesi Codex asli melalui hook yang sudah terpasang. **Karakter editorial merupakan cerminan tugas aplikasi, bukan enam akun AI yang berjalan otomatis.**

Untuk melihat keduanya, jalankan `Mulai Kantor Virtual.cmd` terlebih dahulu dan `Mulai.cmd` sesudahnya. Bila Agent Office dimulai belakangan, status akan dikirim ulang dalam beberapa menit atau saat pekerjaan berikutnya berubah.

Di Agent Office, pilih **Nara** lalu klik **Buka IT-001 di Sin Studio 21**. Tautan membuka halaman Hari ini pada server lokal. Keputusan revisi dan persetujuan dilakukan di halaman Sin Studio 21. Penyesuaian tautan Sin Studio 21 pada Agent Office dilakukan di salinan lokal. Periksa kembali penyesuaian tersebut setelah memperbarui Agent Office.

