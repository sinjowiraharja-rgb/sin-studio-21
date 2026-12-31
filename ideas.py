"""Curated local ideas. Verification plans are prompts for the editor, not evidence."""

POOL = [
    ('Data', 'Kenapa CSV bisa lebih kecil setelah dikompres?', 'Bandingkan dua CSV dengan ukuran awal sama.', 'Buat data sintetis, catat ukuran dan pengaturan kompresi.'),
    ('Keamanan digital', 'Cara mengenali pesan phishing palsu', 'Bedah contoh pesan simulasi dan tanda mencurigakan.', 'Cocokkan tanda dengan panduan resmi penyedia layanan.'),
    ('Produktivitas', 'Folder proyek berantakan? Coba struktur ini', 'Tunjukkan sebelum dan sesudah dengan folder contoh.', 'Uji struktur pada proyek contoh dan dokumentasikan langkah.'),
    ('AI', 'Kapan ringkasan AI perlu diperiksa ulang?', 'Bandingkan ringkasan dengan dokumen sumber buatan sendiri.', 'Periksa setiap klaim terhadap dokumen sumber.'),
    ('Perangkat', 'Apa arti kapasitas RAM saat banyak tab terbuka?', 'Perlihatkan pengamatan penggunaan memori pada perangkat sendiri.', 'Catat perangkat, aplikasi, dan hasil pengukuran.'),
    ('Pemrograman', 'Kenapa Git meminta menyelesaikan konflik?', 'Tampilkan konflik sederhana pada repositori latihan.', 'Ulangi contoh di repositori sementara dan cek dokumentasi Git.'),
    ('Web', 'Apa yang terjadi ketika halaman web dimuat?', 'Ikuti urutan permintaan pada halaman demo lokal.', 'Periksa tab jaringan dan dokumentasi browser.'),
    ('Data', 'Bedanya rata-rata dan median dalam data gaji contoh', 'Gunakan angka sintetis dengan satu nilai ekstrem.', 'Hitung ulang kedua ukuran dan tandai data sebagai simulasi.'),
    ('AI', 'Prompt yang jelas membantu hasil AI seperti apa?', 'Bandingkan dua instruksi untuk tugas ringkasan yang sama.', 'Simpan instruksi dan hasil aktual beserta batasannya.'),
    ('Produktivitas', 'Shortcut yang mempercepat kerja spreadsheet', 'Demonstrasikan tiga pintasan pada lembar latihan.', 'Uji pintasan pada aplikasi dan sistem operasi yang disebut.'),
    ('Perangkat', 'Mengapa baterai laptop bisa cepat habis?', 'Tunjukkan cara membaca laporan baterai perangkat sendiri.', 'Periksa laporan perangkat dan panduan resmi sistem operasi.'),
    ('Web', 'Apa fungsi cache di browser?', 'Bandingkan pemuatan ulang halaman demo lokal.', 'Catat pengaturan cache dan hasil pada alat pengembang.'),
    ('Pemrograman', 'Apa gunanya pengujian otomatis?', 'Tampilkan satu tes gagal lalu perbaikan pada fungsi latihan.', 'Jalankan tes pada contoh dan catat hasilnya.'),
    ('Keamanan digital', 'Mengapa autentikasi dua langkah berguna?', 'Jelaskan alur masuk menggunakan diagram ilustrasi.', 'Cocokkan penjelasan dengan dokumentasi resmi layanan.'),
    ('AI', 'Apa itu halusinasi pada jawaban AI?', 'Periksa contoh jawaban terhadap sumber yang dapat diverifikasi.', 'Gunakan contoh yang aman dan verifikasi klaim dengan sumber primer.'),
]

MONETIZATION = {
    'Data': 'Seri latihan data dengan contoh yang dapat diunduh.',
    'Keamanan digital': 'Kelas keamanan dasar setelah materi dan klaimnya diuji.',
    'Produktivitas': 'Afiliasi alat kerja yang benar-benar digunakan dan diungkapkan.',
    'AI': 'Seri evaluasi alat AI dengan kriteria uji yang terbuka.',
    'Perangkat': 'Ulasan perangkat dengan pengukuran sendiri dan pengungkapan afiliasi.',
    'Pemrograman': 'Paket latihan atau kelas pemrograman berbasis proyek contoh.',
    'Web': 'Seri praktik web dengan proyek contoh yang dapat dicoba penonton.',
}
OLD_MONETIZATION = 'Potensi seri edukasi atau sponsor relevan setelah audiens terbentuk.'

def options(batch):
    start = ((batch - 1) * 5) % len(POOL)
    result = []
    for i in range(5):
        category, title, angle, check = POOL[(start + i) % len(POOL)]
        result.append(dict(category=category, title=title, angle=angle, verification=check,
                           channel='YouTube Shorts',
                           monetization=MONETIZATION[category]))
    return result

def draft(idea):
    script = (f"{idea['title']}\n{idea['angle']}\n"
              "[Masukkan hasil uji yang benar-benar diamati.]\n"
              "[Jelaskan satu batasan atau kondisi saat tips ini tidak berlaku.]\n"
              "[Tutup dengan langkah yang bisa dicoba penonton.]")
    proof = 'Belum diverifikasi. ' + idea['verification']
    if idea.get('research_note'): proof += '\nCatatan riset: ' + idea['research_note']
    for source in idea.get('sources', []):
        proof += '\nReferensi untuk ditinjau: ' + source['title'] + ' — ' + source['url']
    return script, proof
