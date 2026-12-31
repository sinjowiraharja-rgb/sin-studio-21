# Sin Studio 21

Studio produksi konten lokal dengan dashboard, render kartu video, QC, kalender rencana, pencatatan metrik manual, dan Agent Office 3D. Saat ini sistem masih memerlukan tindakan manusia di beberapa tahap. Enam karakter kantor bukan koneksi ke enam akun Muse, dan belum ada tombol yang menjalankan produksi otomatis dari awal sampai akhir.

## Memilih ide

Di dashboard **Hari ini**, tersedia lima ide kurasi lokal beserta sudut bahasan dan rencana verifikasinya. Pilih **Pilih ide** untuk membuat draf karya baru. Lengkapi naskah dan bukti di tahap revisi, lalu ajukan untuk ditinjau. Gunakan pemilih karya untuk kembali ke karya sebelumnya. **Tampilkan kelompok berikutnya** berputar melalui katalog 15 ide.

## Riset AI

Di dashboard buka **Riset AI dan impor ide**. Isi fokus, salin prompt, lalu kirim ke akun AI pilihan Anda. Tempel hanya objek JSON hasilnya dan klik **Impor lima ide**. Jalur manual dapat dipakai dengan layanan AI apa pun yang menghasilkan JSON sesuai skema. Tautan dan catatan riset perlu diperiksa editor.

OpenAI API bersifat opsional. ChatGPT Plus dan penagihan API dikelola terpisah. Lihat [panduan penagihan OpenAI](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform). Permintaan API dan pencarian web dapat dikenai biaya.

Untuk mengaktifkan API pada sesi PowerShell yang sama dengan server, gunakan konfigurasi berikut. Pilih model API yang mendukung Structured Outputs dan web search.

```powershell
$env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'API key' -AsSecureString)).Password
$env:SIN_OPENAI_MODEL = Read-Host 'Nama model API'
$env:SIN_OPENAI_ENABLED = '1'
.\Mulai.cmd
```

Kunci dibaca dari lingkungan proses dan tidak disimpan ke database studio. Jangan memasukkan kunci ke GitHub. Di dashboard, centang persetujuan biaya sebelum menjalankan riset. Hasil tetap memerlukan tinjauan editor. Jika permintaan gagal setelah dikirim, periksa penggunaan API sebelum mencoba kembali.

Integrasi memakai [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs) dan [web search](https://developers.openai.com/api/docs/guides/tools-web-search). Pengujian otomatis memakai respons API simulasi. Panggilan API langsung memerlukan konfigurasi dan kuota Anda.

## Menjalankan di Windows

1. Jalankan `Siapkan Studio.cmd` sekali untuk memasang paket Python pada folder `.venv`. Gunakan `python check_ready.py` untuk memeriksa kesiapan tanpa mengubah data.
2. Jalankan `Mulai Kantor Virtual.cmd` untuk membuka Agent Office di `http://127.0.0.1:4400/`.
3. Jalankan `Mulai.cmd` dan buka `http://127.0.0.1:8791/` untuk kantor tropis dan `http://127.0.0.1:8791/dashboard` untuk dashboard produksi.
4. Biarkan kedua jendela berjalan. Buka karakter editorial di Agent Office untuk menemukan tautan ke karya aktif.

Repositori studio tidak menyertakan seluruh berkas Agent Office. Pada peluncuran pertama, `Mulai Kantor Virtual.cmd` menjalankan `setup_office.py` untuk mengambil rilis v1.20.0 dari repositori asal dan memasang tautan studio. Langkah ini memerlukan Git dan internet. Jika folder Agent Office sudah ada, skrip memeriksa versinya dan mempertahankan instalasi tersebut.

Python diperlukan untuk studio dan Node.js untuk Agent Office. Render memerlukan Pillow serta FFmpeg yang tersedia di PATH atau paket `imageio-ffmpeg`.

## Alur produksi

Tinjau naskah karya aktif, minta revisi bila perlu, lalu setujui versi yang benar. Dashboard menyediakan render enam adegan, QC per adegan, persetujuan paket, jadwal rencana, dan pencatatan metrik. Paket tersimpan di `Data/Siap unggah`. Jadwal bersifat lokal dan tidak mengunggah konten otomatis. Data utama berada di `Data/studio.sqlite`.

Sesudah mengunggah secara manual, catat URL dan waktu tayang pada bagian **Konten yang sudah tayang**. Setiap metrik harus memilih URL tayang tersebut. Waktu pengamatan harus berada setelah waktu tayang. Catatan lama yang dibuat sebelum fitur ini tetap tersimpan tanpa kaitan URL.

## Kantor 3D

Agent Office menerima status ringkas dari studio melalui API lokal. Nara menunjukkan permintaan tindakan untuk naskah dan render, Bima untuk QC, dan Citra untuk jadwal paket yang belum dicatat. Saat render berjalan, Nara mendapat event aktivitas. Status dikirim ketika tindakan berubah dan diperbarui berkala. Isi naskah tidak dikirim ke kantor.

Karakter editorial mencerminkan alur kerja lokal. Koneksi akun AI dan eksekusi otomatis tiap peran belum tersedia. Kantor tropis di halaman utama juga memiliki simulasi interaktif tersendiri. Agent Office dapat menampilkan sesi coding yang terhubung melalui hook masing-masing.

Sumber Agent Office adalah [iskandarputra/agents_office](https://github.com/iskandarputra/agents_office), versi 1.20.0. Perubahan tautan studio berada di `agents_office_app/site/index.html` dan `site/js/main.js`. Pembaruan upstream dapat menimpa perubahan tersebut.

## Pengujian

Jalankan `python test_a1.py`. Pengujian menggunakan database sementara. Uji transisi status Agent Office dijalankan bila Node.js tersedia.
