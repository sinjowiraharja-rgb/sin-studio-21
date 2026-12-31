# Panduan Pemula — Sin Studio 21 v2

Panduan singkat berbahasa Indonesia untuk membuat video **YouTube Shorts IT tanpa tampil wajah** dari nol sampai tayang menggunakan dashboard **Kantor Tropis**.

---

## 1. Menyalakan Studio di Windows

1. Pastikan **Python 3.10+** sudah terpasang.
2. Dobel-klik **`Siapkan Studio.cmd`** (cukup sekali saat pertama kali). Ini memasang semua paket yang dibutuhkan:
   - `Pillow` & `imageio-ffmpeg` (merakit video 1080×1920)
   - `edge-tts` (suara AI bahasa Indonesia gratis: Ardi & Gadis)
   - `mutagen` (membaca durasi audio)
   - `google-api-python-client` & `google-auth-oauthlib` (unggah otomatis & statistik YouTube)
3. Dobel-klik **`Mulai.cmd`**, lalu buka browser di:
   - Dashboard utama: `http://127.0.0.1:8791/dashboard`
   - Kantor Tropis 3D (opsional): `http://127.0.0.1:8791/`

> **Catatan:** Jangan tutup jendela hitam (terminal) selama Anda menggunakan studio.

---

## 2. Alur Membuat 1 Video (7 Langkah)

| Langkah | Di Menu Dashboard | Yang Anda Lakukan |
|---|---|---|
| 1. Ide | **1. Ide & Riset** | Pilih ide kurasi, tulis ide sendiri, atau salin prompt ke agen **Muse (Meta AI)** / ChatGPT / Gemini. |
| 2. Naskah & SEO | **2. Naskah & SEO** | Susun 6 adegan (Hook → Masalah → Bukti 1 → Bukti 2 → Hasil & Batasan → Ajakan), isi **Bukti Nyata**, serta judul/deskripsi/hashtag. |
| 3. Setujui Naskah | **2. Naskah & SEO** | Baca ulang fakta dan angka. Klik **Setujui Naskah (Persetujuan 1)**. |
| 4. Buat Video | **3. Produksi Video** | Pilih suara AI (Ardi/Gadis) atau unggah rekaman suara MP3 Anda sendiri. Tambahkan screenshot bukti (opsional), lalu klik **Buat Video Sekarang**. |
| 5. Periksa (QC) | **4. Periksa (QC)** | Tonton videonya sampai habis. Tandai 6 adegan **Lulus** (atau klik **Kembalikan ke Revisi Naskah** bila ada yang salah). Centang konfirmasi lalu buat paket siap unggah. |
| 6. Unggah | **5. Unggah & Paket** | Unggah otomatis via YouTube API, atau salin judul/deskripsi/tag & unggah manual ke YouTube Studio. |
| 7. Evaluasi | **Performa** | Catat metrik 24 jam dan 7 hari (termasuk *Ditonton vs Dilewati* dan *Durasi Tonton*). |

---

## 3. Cara Memakai Agen Muse (Meta AI), ChatGPT, atau Gemini (Gratis)

Mode bawaan studio adalah **salin-tempel** (gratis, tidak butuh kartu kredit atau API key):

1. Buka **1. Ide & Riset** → tab **Bantuan AI** (atau **2. Naskah & SEO** → tab **Bantuan AI**).
2. Klik **Salin Prompt**.
3. Klik tautan **Buka Meta AI (Muse)**, **ChatGPT**, atau **Gemini**, lalu tempel prompt tersebut.
4. Salin jawaban JSON dari AI (boleh ikut tanda ```` ```json ````) dan tempel kembali ke kotak di dashboard.
5. Klik **Impor 5 Ide** atau **Terapkan ke Draf & SEO**.

> **Penting:** AI sering membuat angka atau sumber fiktif. Sistem sengaja tidak menyetujui naskah secara otomatis — selalu periksa dan masukkan bukti asli Anda sendiri.

### Opsional: Mode API Langsung (`.env`)

Jika Anda memiliki kunci API (Meta Model API / OpenAI / Gemini), buat file bernama `.env` di dalam folder utama repo (file ini otomatis diabaikan GitHub):

```env
# Meta Model API (Muse) — catatan: akses public preview di luar AS dapat terbatas
SIN_AI_PROVIDER=meta
META_API_KEY=kunci_anda_di_sini
SIN_META_MODEL=muse-spark-1.3

# Atau Gemini API
# SIN_AI_PROVIDER=gemini
# GEMINI_API_KEY=kunci_gemini_anda
# SIN_GEMINI_MODEL=gemini-2.5-flash

# Atau OpenAI API (riset ide + pencarian web)
# SIN_OPENAI_ENABLED=1
# OPENAI_API_KEY=kunci_openai_anda
# SIN_OPENAI_MODEL=nama_model_yang_mendukung_web_search
```

---

## 4. Setup Unggah Otomatis YouTube API (Sekali Saja, ±10 Menit)

Kuota gratis YouTube Data API v3 per project Google Cloud adalah **100 unggahan video per hari** dan 10.000 unit untuk statistik/metadata.

1. Buka [Google Cloud Console](https://console.cloud.google.com/) dan login dengan akun Google yang memiliki channel YouTube Anda.
2. Buat project baru (misal: **Sin Studio 21**).
3. Buka menu **APIs & Services → Library**, cari **YouTube Data API v3**, lalu klik **Enable**.
4. Buka **APIs & Services → OAuth consent screen**:
   - Pilih **External**.
   - Isi App name (`Sin Studio 21`) dan email Anda.
   - Di bagian **Test users**, klik **Add Users** dan masukkan **alamat email akun YouTube Anda** (wajib!).
5. Buka **APIs & Services → Credentials → Create Credentials → OAuth client ID**:
   - Application type: **Desktop app** (atau **Web application** dengan Authorized redirect URI `http://127.0.0.1:8791/api/youtube/callback`).
   - Klik **Create**, lalu **Download JSON**.
6. Di dashboard Sin Studio 21, buka menu **Pengaturan**:
   - Unggah file JSON tadi pada bagian **1. File OAuth client_secret.json**.
   - Klik **2. Hubungkan Akun YouTube**, login Google, lalu izinkan akses.
7. Selesai! Sekarang Anda bisa mengunggah video & menarik statistik tayangan/suka/komentar langsung dari dashboard.

> **Keamanan:** File `youtube_client_secret.json` dan `youtube_token.json` hanya tersimpan di folder lokal `Data/` pada komputer Anda dan tidak pernah diunggah ke GitHub.

---

## 5. Tips Agar Lolos Monetisasi YouTube (YPP)

- **Hindari konten massal/berulang:** Jangan hanya mengunggah slide teks polos tanpa narasi atau tanpa bukti nyata.
- **Sertakan bukti asli:** Unggah screenshot hasil percobaan, perbandingan, atau rekaman layar pada bagian **Gambar Bukti per Adegan**.
- **Gunakan narasi suara:** Rekaman suara Anda sendiri paling kuat; suara AI Indonesia (`edge-tts`) dapat dipakai sebagai pelengkap selama naskah dan buktinya orisinal.
- **Hook ≤3 detik & durasi 30–55 detik:** Langsung mulai dengan pertanyaan/masalah menarik tanpa intro panjang.
