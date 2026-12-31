# Sin Studio 21

Studio produksi konten **YouTube Shorts IT tanpa tampil wajah** lokal dengan dashboard **Kantor Tropis**, mesin video vertikal **1080×1920 bersuara** (`edge-tts` suara Indonesia atau rekaman sendiri), takarir tertanam + SRT, editor metadata SEO, asisten AI salin-tempel (agen **Muse / Meta AI**, ChatGPT, Gemini) + konektor API opsional, integrasi **YouTube Data API v3** (unggah otomatis & sinkron statistik), kalender lintas karya, dan dukungan Agent Office 3D.

> **Panduan ramah pemula:** baca [PANDUAN-PEMULA.md](PANDUAN-PEMULA.md) untuk langkah dari nol sampai video tayang dan cara setup YouTube API (Google Cloud Console).

## Yang Baru di v2

- **Perbaikan bug kritis:** jadwal/URL ganda mengembalikan pesan yang jelas (HTTP 409, bukan lagi "koneksi terputus"), tombol **Kembalikan ke Revisi Naskah** setelah QC gagal atau paket jadi, antrean render latar dengan progres live (UI tidak hang), dukungan HTTP *Range request* untuk pemutaran video di semua browser, serta penanda merah untuk jadwal yang terlewat.
- **Mesin video YouTube Shorts 1080×1920:** resolusi penuh 1080×1920, H.264 + AAC, **selalu bersuara** (narasi AI Indonesia `edge-tts`: Ardi/Gadis atau unggah rekaman MP3/WAV sendiri, fallback trek hening untuk uji cepat), musik latar opsional, gambar bukti/screenshot per adegan S1–S6, takarir besar gaya Shorts tertanam di video + SRT 6 adegan, cover PNG khusus, dan gerak zoom halus.
- **Naskah 6 Adegan & SEO YouTube:** editor terstruktur (*Hook → Masalah → Bukti 1 → Bukti 2 → Hasil & Batasan → Ajakan*), penghitung karakter judul (ideal ≤60, maks 100), 3 variasi hook, deskripsi, hashtag (`#Shorts`), tag, dan paket `Data/Siap unggah/...` berisi `video.mp4`, `cover.png`, `takarir.srt`, `youtube.txt`, `metadata.json`, dan `siap.json`.
- **Asisten AI Fleksibel:** mode bawaan **salin-tempel gratis** dengan prompt siap pakai untuk agen **Muse (Meta AI)**, ChatGPT, atau Gemini (baik riset 5 ide, draf naskah+SEO, maupun review retensi). Mode API opsional mendukung Meta Model API (`META_API_KEY`), Gemini (`GEMINI_API_KEY`), dan OpenAI (`OPENAI_API_KEY` + pencarian web) melalui file `.env` lokal.
- **YouTube Data API v3:** login Google OAuth lokal, unggah video resumable (Privat / Tidak Publik / Publik / Terjadwal `publishAt`), unggah cover PNG & SRT opsional, pencatatan URL tayang otomatis, dan tombol **Ambil Statistik YouTube** (tayangan, suka, komentar).
- **Dashboard Kantor Tropis untuk Pemula:** sidebar yang dapat diciutkan (drawer di ponsel), kartu **"Langkah Berikutnya"**, stepper 7 langkah, 4 kartu statistik, grafik batang SVG performa, modal bantuan `?`, serta tombol **Buat Cadangan Sekarang** (SQLite backup).

## Menjalankan di Windows

1. Jalankan **`Siapkan Studio.cmd`** sekali untuk memasang paket Python di `.venv` (`Pillow`, `imageio-ffmpeg`, `edge-tts`, `mutagen`, `google-api-python-client`, `google-auth-oauthlib`). Gunakan `python check_ready.py` untuk memeriksa kesiapan tanpa mengubah data.
2. (Opsional) Jalankan **`Mulai Kantor Virtual.cmd`** untuk membuka Agent Office 3D di `http://127.0.0.1:4400/`.
3. Jalankan **`Mulai.cmd`** lalu buka:
   - **`http://127.0.0.1:8791/dashboard`** untuk dashboard produksi **Kantor Tropis**.
   - **`http://127.0.0.1:8791/`** untuk kantor tropis 3D.
4. Biarkan jendela terminal berjalan selama studio dipakai.

Python 3.10+ diperlukan untuk studio dan Node.js 20+ untuk Agent Office (opsional).

## Konfigurasi AI API Opsional (`.env`)

Mode bawaan adalah **salin-tempel gratis** (tanpa API key). Jika ingin memakai API langsung, buat file `.env` di folder utama repo (file ini otomatis diabaikan oleh `.gitignore`):

```env
# Meta Model API (Muse) — catatan: public preview di luar AS mungkin terbatas
SIN_AI_PROVIDER=meta
META_API_KEY=kunci_meta_model_api
SIN_META_MODEL=muse-spark-1.3

# Atau OpenAI API (riset ide + pencarian web)
# SIN_OPENAI_ENABLED=1
# OPENAI_API_KEY=kunci_openai_api
# SIN_OPENAI_MODEL=nama_model_yang_mendukung_web_search

# Atau Google Gemini API
# SIN_AI_PROVIDER=gemini
# GEMINI_API_KEY=kunci_gemini_api
# SIN_GEMINI_MODEL=gemini-2.5-flash
```

Jangan pernah menaruh API key, `client_secret*.json`, atau token OAuth ke GitHub.

## Keamanan & Alur Persetujuan

- Sistem tetap mewajibkan **bukti nyata** dan **dua persetujuan manusia** (Persetujuan 1 untuk naskah, Persetujuan 2 untuk hasil video & QC 6 adegan) sebelum paket dibuat atau diunggah ke YouTube.
- Tidak ada unggahan otomatis ke YouTube tanpa klik konfirmasi pemilik.
- Kredensial YouTube OAuth tersimpan hanya di folder lokal `Data/` yang diabaikan Git.
- Akses media lokal dilindungi dari *path traversal* dan dibatasi ke loopback (`127.0.0.1` / `localhost`).

## Pengujian

```bash
python3 test_a1.py
python3 test_v2.py
python3 check_ready.py
node --check dashboard.js && node --check planning.js && node --check distribution.js
```

## Kantor 3D (Agent Office)

Agent Office menerima status ringkas dari studio melalui API lokal. Sumber Agent Office adalah [iskandarputra/agents_office](https://github.com/iskandarputra/agents_office) v1.20.0. Enam karakter mencerminkan peran alur kerja lokal.
