# Sin Studio 21

Studio produksi konten lokal dengan dashboard, render kartu video, QC, kalender rencana, pencatatan metrik manual, dan Agent Office 3D.

## Memilih ide

Di dashboard **Hari ini**, tersedia lima ide kurasi lokal beserta sudut bahasan dan rencana verifikasinya. Pilih **Pilih ide** untuk membuat draf karya baru. Lengkapi naskah dan bukti di tahap revisi, lalu ajukan untuk ditinjau. Gunakan pemilih karya untuk kembali ke karya sebelumnya. **Tampilkan kelompok berikutnya** berputar melalui katalog 15 ide.

Ide dan draf awal berasal dari templat lokal. Verifikasi sumber tetap dilakukan oleh editor. Sistem belum memanggil akun AI atau mengambil tren langsung.

## Menjalankan di Windows

1. Jalankan `Mulai Kantor Virtual.cmd` untuk membuka Agent Office di `http://127.0.0.1:4400/`.
2. Jalankan `Mulai.cmd` dan buka `http://127.0.0.1:8791/` untuk kantor tropis dan `http://127.0.0.1:8791/dashboard` untuk dashboard produksi.
3. Biarkan kedua jendela berjalan. Buka karakter editorial di Agent Office untuk menemukan tautan ke karya aktif.

Repositori studio tidak menyertakan seluruh berkas Agent Office. Pada peluncuran pertama, `Mulai Kantor Virtual.cmd` menjalankan `setup_office.py` untuk mengambil rilis v1.20.0 dari repositori asal dan memasang tautan studio. Langkah ini memerlukan Git dan internet. Jika folder Agent Office sudah ada, skrip memeriksa versinya dan mempertahankan instalasi tersebut.

Python diperlukan untuk studio dan Node.js untuk Agent Office. Render memerlukan Pillow serta FFmpeg yang tersedia di PATH atau paket `imageio-ffmpeg`.

## Alur produksi

Tinjau naskah IT-001, minta revisi bila perlu, lalu setujui versi yang benar. Dashboard menyediakan render enam adegan, QC per adegan, persetujuan paket, jadwal rencana, dan pencatatan metrik. Paket tersimpan di `Data/Siap unggah`. Jadwal bersifat lokal dan tidak mengunggah konten otomatis. Data utama berada di `Data/studio.sqlite`.

## Kantor 3D

Agent Office menerima status ringkas dari studio melalui API lokal. Nara menunjukkan permintaan tindakan untuk naskah dan render, Bima untuk QC, dan Citra untuk jadwal paket yang belum dicatat. Saat render berjalan, Nara mendapat event aktivitas. Status dikirim ketika tindakan berubah dan diperbarui berkala. Isi naskah tidak dikirim ke kantor.

Karakter editorial mencerminkan alur kerja lokal. Koneksi akun AI dan eksekusi otomatis tiap peran belum tersedia. Kantor tropis di halaman utama juga memiliki simulasi interaktif tersendiri. Agent Office dapat menampilkan sesi coding yang terhubung melalui hook masing-masing.

Sumber Agent Office adalah [iskandarputra/agents_office](https://github.com/iskandarputra/agents_office), versi 1.20.0. Perubahan tautan studio berada di `agents_office_app/site/index.html` dan `site/js/main.js`. Pembaruan upstream dapat menimpa perubahan tersebut.

## Pengujian

Jalankan `python test_a1.py`. Pengujian menggunakan database sementara. Uji transisi status Agent Office dijalankan bila Node.js tersedia.
