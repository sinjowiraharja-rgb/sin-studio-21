"""Local HTTP server, SQLite state store, background render queue, and YouTube bridge for Sin Studio 21."""
import base64
import datetime as dt
import json
import math
import os
import re
import secrets
import shutil
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit

import env_loader

ROOT = Path(__file__).resolve().parent
env_loader.load_local_env(ROOT)

import ai_ideas
import bridge
import ideas
import tts
import youtube_api
from media import available, probe_media, render

DATA = Path(os.environ.get('SIN_DATA', ROOT / 'Data'))
DATA.mkdir(parents=True, exist_ok=True)
DB = DATA / 'studio.sqlite'
PORT = int(os.environ.get('SIN_PORT', '8791'))
HOST = f'127.0.0.1:{PORT}'
TOKEN = secrets.token_urlsafe(24)
LOCK = threading.RLock()
RENDERING = threading.Event()
GENERATION_LOCK = threading.Lock()
JOB_LOCK = threading.Lock()

SCRIPT = (
    'Dua tabel ini sama besar. Kenapa ukuran ZIP-nya beda jauh? '
    'Pada data latihan, ZIP A acak 20.078 byte dan ZIP B terurut 1.121 byte. '
    'Keduanya menggunakan DEFLATE tingkat 6. Hasil ini berlaku untuk data yang diuji.'
)
PROOF = 'Dua CSV masing-masing 220.021 byte. ZIP A acak 20.078 byte dan ZIP B terurut 1.121 byte. DEFLATE tingkat 6.'
CHANNELS = ('YouTube Shorts', 'TikTok', 'Instagram Reels', 'Facebook Reels')
SERIES_LIST = ('Langsung Beres', 'Saya Uji', 'IT di Baliknya')
METRIC_UNITS = {
    'tayangan': 'count',
    'tayangan_terlibat': 'count',
    'persen_ditonton': 'percent',
    'subscriber_baru': 'count',
    'pendapatan': 'IDR',
    'ditonton_vs_dilewati': 'percent',
    'durasi_rata_detik': 'seconds',
    'suka': 'count',
    'komentar': 'count',
}
MAX_UPLOAD_BYTES = 25 * 1024 * 1024
ALLOWED_AUDIO_EXT = {'.mp3', '.wav', '.m4a', '.ogg'}
ALLOWED_IMAGE_EXT = {'.png', '.jpg', '.jpeg', '.webp'}


class Conflict(Exception):
    pass


def _data_dir():
    """Always derive parent dir from current DB path so test overrides work smoothly."""
    return Path(DB).parent if DB else DATA


@contextmanager
def conn():
    c = sqlite3.connect(DB, timeout=15)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    try:
        yield c
        c.commit()
    finally:
        c.close()


def initialize():
    _data_dir().mkdir(parents=True, exist_ok=True)
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS work(
            id INTEGER PRIMARY KEY,
            code TEXT UNIQUE NOT NULL,
            title TEXT NOT NULL,
            current_version INTEGER NOT NULL,
            revision INTEGER NOT NULL,
            stage TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS script_versions(
            work_id INTEGER NOT NULL REFERENCES work(id),
            version INTEGER NOT NULL,
            script TEXT NOT NULL,
            proof TEXT NOT NULL,
            created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(work_id, version)
        );
        CREATE TABLE IF NOT EXISTS decisions(
            id INTEGER PRIMARY KEY,
            work_id INTEGER NOT NULL REFERENCES work(id),
            version INTEGER NOT NULL,
            decision TEXT NOT NULL,
            reason TEXT NOT NULL DEFAULT '',
            created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS requests(
            request_id TEXT PRIMARY KEY,
            body TEXT NOT NULL,
            result TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS events(
            id INTEGER PRIMARY KEY,
            work_id INTEGER NOT NULL,
            kind TEXT NOT NULL,
            version INTEGER NOT NULL,
            detail TEXT NOT NULL,
            created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS scene_checks(
            work_id INTEGER NOT NULL,
            version INTEGER NOT NULL,
            scene_key TEXT NOT NULL,
            status TEXT NOT NULL,
            note TEXT NOT NULL DEFAULT '',
            updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(work_id, version, scene_key)
        );
        CREATE TABLE IF NOT EXISTS schedules(
            id INTEGER PRIMARY KEY,
            work_id INTEGER NOT NULL,
            version INTEGER NOT NULL,
            channel TEXT NOT NULL,
            planned TEXT NOT NULL,
            state TEXT NOT NULL DEFAULT 'rencana',
            UNIQUE(work_id, version, channel, planned)
        );
        CREATE TABLE IF NOT EXISTS metrics(
            id INTEGER PRIMARY KEY,
            work_id INTEGER NOT NULL,
            channel TEXT NOT NULL,
            metric TEXT NOT NULL,
            value REAL,
            unit TEXT NOT NULL,
            observed_at TEXT NOT NULL,
            source TEXT NOT NULL DEFAULT 'manual'
        );
        CREATE TABLE IF NOT EXISTS publications(
            id INTEGER PRIMARY KEY,
            work_id INTEGER NOT NULL,
            version INTEGER NOT NULL,
            channel TEXT NOT NULL,
            url TEXT NOT NULL UNIQUE,
            published_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS studio_settings(
            id INTEGER PRIMARY KEY,
            active_work INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS idea_batches(
            id INTEGER PRIMARY KEY,
            options TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS idea_selections(
            batch INTEGER NOT NULL,
            slot INTEGER NOT NULL,
            work_id INTEGER NOT NULL,
            PRIMARY KEY(batch, slot)
        );
        CREATE TABLE IF NOT EXISTS idea_batch_meta(
            batch INTEGER PRIMARY KEY,
            source TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS work_seo(
            work_id INTEGER PRIMARY KEY REFERENCES work(id),
            series TEXT NOT NULL DEFAULT 'Langsung Beres',
            seo_title TEXT NOT NULL DEFAULT '',
            description TEXT NOT NULL DEFAULT '',
            hashtags TEXT NOT NULL DEFAULT '#Shorts #Teknologi #TipsIT',
            tags TEXT NOT NULL DEFAULT 'teknologi,tips it,shorts indonesia',
            hooks TEXT NOT NULL DEFAULT '[]',
            selected_hook INTEGER NOT NULL DEFAULT 0,
            visual_notes TEXT NOT NULL DEFAULT '[]',
            category_id TEXT NOT NULL DEFAULT '28',
            privacy_default TEXT NOT NULL DEFAULT 'private',
            updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS work_production(
            work_id INTEGER PRIMARY KEY REFERENCES work(id),
            voice_mode TEXT NOT NULL DEFAULT 'edge_tts',
            voice_name TEXT NOT NULL DEFAULT 'id-ID-ArdiNeural',
            voice_rate TEXT NOT NULL DEFAULT '+0%',
            audio_file TEXT NOT NULL DEFAULT '',
            bgm_file TEXT NOT NULL DEFAULT '',
            bgm_volume REAL NOT NULL DEFAULT 0.14,
            burn_captions INTEGER NOT NULL DEFAULT 1,
            motion INTEGER NOT NULL DEFAULT 1,
            resolution TEXT NOT NULL DEFAULT '1080p',
            scene_images TEXT NOT NULL DEFAULT '{}',
            updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS render_jobs(
            id TEXT PRIMARY KEY,
            work_id INTEGER NOT NULL,
            version INTEGER NOT NULL,
            kind TEXT NOT NULL DEFAULT 'render',
            status TEXT NOT NULL,
            progress INTEGER NOT NULL DEFAULT 0,
            step TEXT NOT NULL DEFAULT '',
            error TEXT NOT NULL DEFAULT '',
            result TEXT NOT NULL DEFAULT '{}',
            created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        """)
        metric_cols = {x['name'] for x in c.execute('PRAGMA table_info(metrics)')}
        if 'publication_id' not in metric_cols:
            c.execute('ALTER TABLE metrics ADD COLUMN publication_id INTEGER REFERENCES publications(id)')
        if 'checkpoint' not in metric_cols:
            c.execute("ALTER TABLE metrics ADD COLUMN checkpoint TEXT NOT NULL DEFAULT 'manual'")

        c.execute('INSERT OR IGNORE INTO studio_settings VALUES(1,1)')
        c.execute('INSERT OR IGNORE INTO idea_batches VALUES(1,?)', (json.dumps(ideas.options(1), ensure_ascii=False),))
        for batch in c.execute('SELECT id,options FROM idea_batches').fetchall():
            if c.execute('SELECT 1 FROM idea_batch_meta WHERE batch=?', (batch['id'],)).fetchone():
                continue
            opts = json.loads(batch['options'])
            changed = False
            for idea in opts:
                if idea.get('monetization') == ideas.OLD_MONETIZATION:
                    idea['monetization'] = ideas.MONETIZATION.get(idea.get('category'), ideas.OLD_MONETIZATION)
                    changed = True
            if changed:
                c.execute('UPDATE idea_batches SET options=? WHERE id=?', (json.dumps(opts, ensure_ascii=False), batch['id']))

        if not c.execute('SELECT 1 FROM work WHERE id=1').fetchone():
            c.execute("INSERT INTO work VALUES(1,'IT-001','Ukuran CSV sama, kok ZIP-nya beda jauh?',1,1,'review')")
            c.execute('INSERT INTO script_versions(work_id,version,script,proof) VALUES(1,1,?,?)', (SCRIPT, PROOF))

        # Ensure metadata/production defaults exist for every work
        for row in c.execute('SELECT id, title FROM work').fetchall():
            _ensure_work_defaults(c, row['id'], row['title'])

        # Recover any jobs interrupted by server shutdown
        c.execute(
            "UPDATE render_jobs SET status='interrupted', "
            "error='Proses terputus saat server dimatikan. Jalankan ulang jika perlu.', "
            "updated=CURRENT_TIMESTAMP WHERE status IN ('queued','running')"
        )


def _ensure_work_defaults(c, work_id, title=''):
    c.execute(
        'INSERT OR IGNORE INTO work_seo(work_id, seo_title, description, hashtags, tags) VALUES(?,?,?,?,?)',
        (
            work_id,
            str(title)[:100],
            f'{title}\n\nPenjelasan singkat berbasis bukti uji lokal oleh Sin Studio 21.',
            '#Shorts #Teknologi #TipsIT',
            'teknologi,tips it,shorts indonesia,belajar it',
        ),
    )
    c.execute('INSERT OR IGNORE INTO work_production(work_id) VALUES(?)', (work_id,))


def script_scenes(script):
    # Keep the six QC slots aligned with the approved script, including revisions.
    parts = [p.strip() for p in re.split(r'(?<=[.!?])\s+|\n+', script) if p.strip()]
    if len(script.split()) < 6:
        raise ValueError('Naskah perlu minimal enam kata untuk enam adegan.')
    while len(parts) > 6:
        i = min(range(len(parts) - 1), key=lambda n: len((parts[n] + ' ' + parts[n + 1]).split()))
        parts[i : i + 2] = [parts[i] + ' ' + parts[i + 1]]
    while len(parts) < 6:
        i = max(range(len(parts)), key=lambda n: len(parts[n].split()))
        words = parts[i].split()
        mid = len(words) // 2
        parts[i : i + 1] = [' '.join(words[:mid]), ' '.join(words[mid:])]
    return parts


def active_id(c):
    return c.execute('SELECT active_work FROM studio_settings WHERE id=1').fetchone()[0]


def media_path(version=1, code='IT-001'):
    return _data_dir() / 'media' / f'{code}-v{version}.mp4'


def _audio_dir():
    return _data_dir() / 'audio'


def _assets_dir():
    return _data_dir() / 'assets'


def _backup_dir():
    return _data_dir() / 'Cadangan'


def _safe_filename(name):
    base = Path(str(name or 'file')).name
    cleaned = re.sub(r'[^A-Za-z0-9._-]+', '-', base).strip('.-')
    return cleaned[:90] or 'file'


def _get_seo_row(c, work_id, title=''):
    _ensure_work_defaults(c, work_id, title)
    row = dict(c.execute('SELECT * FROM work_seo WHERE work_id=?', (work_id,)).fetchone())
    try:
        row['hooks'] = json.loads(row['hooks'] or '[]')
    except json.JSONDecodeError:
        row['hooks'] = []
    try:
        row['visual_notes'] = json.loads(row['visual_notes'] or '[]')
    except json.JSONDecodeError:
        row['visual_notes'] = []
    return row


def _get_prod_row(c, work_id):
    _ensure_work_defaults(c, work_id)
    row = dict(c.execute('SELECT * FROM work_production WHERE work_id=?', (work_id,)).fetchone())
    row['burn_captions'] = bool(row['burn_captions'])
    row['motion'] = bool(row['motion'])
    try:
        row['scene_images'] = json.loads(row['scene_images'] or '{}')
    except json.JSONDecodeError:
        row['scene_images'] = {}
    return row


def _parse_job(row):
    if not row:
        return None
    item = dict(row)
    try:
        item['result'] = json.loads(item.get('result') or '{}')
    except json.JSONDecodeError:
        item['result'] = {}
    return item


def _update_job(job_id, status=None, progress=None, step=None, error=None, result=None):
    fields = ['updated=CURRENT_TIMESTAMP']
    vals = []
    if status is not None:
        fields.append('status=?')
        vals.append(status)
    if progress is not None:
        fields.append('progress=?')
        vals.append(int(max(0, min(100, progress))))
    if step is not None:
        fields.append('step=?')
        vals.append(str(step)[:240])
    if error is not None:
        fields.append('error=?')
        vals.append(str(error)[:800])
    if result is not None:
        fields.append('result=?')
        vals.append(json.dumps(result, ensure_ascii=False))
    vals.append(job_id)
    with LOCK, conn() as c:
        c.execute(f"UPDATE render_jobs SET {', '.join(fields)} WHERE id=?", vals)


def _work_progress_pct(stage, has_pub=False, has_metrics=False):
    if has_metrics:
        return 100
    if has_pub:
        return 90
    return {
        'revision': 25,
        'review': 40,
        'approved': 55,
        'rendered': 70,
        'ready': 82,
    }.get(stage, 15)


def _is_schedule_missed(planned_str, state, published_channels):
    if state != 'rencana':
        return False
    try:
        planned_dt = dt.datetime.fromisoformat(str(planned_str))
        return planned_dt < dt.datetime.now()
    except ValueError:
        return False


def _list_backups():
    bdir = _backup_dir()
    if not bdir.is_dir():
        return []
    items = []
    for entry in sorted(bdir.iterdir(), reverse=True):
        if entry.is_dir() and entry.name.startswith('backup-'):
            db_copy = entry / 'studio.sqlite'
            items.append({
                'name': entry.name,
                'has_db': db_copy.is_file(),
                'size_kb': round(db_copy.stat().st_size / 1024, 1) if db_copy.is_file() else 0,
            })
    return items[:12]


def get_state(work_id=None):
    dd = _data_dir()
    with conn() as c:
        wid = active_id(c) if work_id is None else int(work_id)
        row = c.execute('SELECT * FROM work WHERE id=?', (wid,)).fetchone()
        if not row:
            raise ValueError('Karya tidak ditemukan.')
        w = dict(row)
        ver = c.execute(
            'SELECT script,proof FROM script_versions WHERE work_id=? AND version=?',
            (wid, w['current_version']),
        ).fetchone()
        w.update(dict(ver))
        mp = media_path(w['current_version'], w['code'])
        w['media'] = f'/media/{w["code"]}-v{w["current_version"]}.mp4' if mp.is_file() else ''
        w['media_info'] = probe_media(mp) if mp.is_file() else None
        pkg = dd / 'Siap unggah' / f'{w["code"]}-v{w["current_version"]}'
        w['package'] = str(pkg.relative_to(dd)) if pkg.is_dir() else ''
        w['decisions'] = [
            dict(x)
            for x in c.execute(
                'SELECT version,decision,reason,created FROM decisions WHERE work_id=? ORDER BY id DESC LIMIT 20',
                (wid,),
            )
        ]
        try:
            scene_lines = script_scenes(w['script'])
        except ValueError:
            scene_lines = [p.strip() for p in w['script'].splitlines() if p.strip()][:6]
        checks = {
            r['scene_key']: dict(r)
            for r in c.execute(
                'SELECT scene_key,status,note FROM scene_checks WHERE work_id=? AND version=?',
                (wid, w['current_version']),
            )
        }
        w['scenes'] = [
            dict(
                scene_key=f'S{i + 1}',
                text=t,
                **{k: checks.get(f'S{i + 1}', {}).get(k, v) for k, v in [('status', 'pending'), ('note', '')]},
            )
            for i, t in enumerate(scene_lines)
        ]
        w['publications'] = [
            dict(x)
            for x in c.execute(
                'SELECT id,version,channel,url,published_at FROM publications WHERE work_id=? ORDER BY published_at DESC',
                (wid,),
            )
        ]
        pub_channels = {p['channel'] for p in w['publications']}
        raw_schedules = [
            dict(x)
            for x in c.execute(
                'SELECT id,version,channel,planned,state FROM schedules WHERE work_id=? ORDER BY planned',
                (wid,),
            )
        ]
        for s_item in raw_schedules:
            s_item['missed'] = _is_schedule_missed(s_item['planned'], s_item['state'], pub_channels)
        w['schedules'] = raw_schedules

        w['metrics'] = [
            dict(x)
            for x in c.execute(
                'SELECT id,publication_id,channel,metric,value,unit,observed_at,source,checkpoint '
                'FROM metrics WHERE work_id=? ORDER BY observed_at DESC',
                (wid,),
            )
        ]

        # All works summary with progress %
        pub_by_work = {r['work_id']: r['cnt'] for r in c.execute('SELECT work_id, COUNT(*) AS cnt FROM publications GROUP BY work_id')}
        met_by_work = {r['work_id']: r['cnt'] for r in c.execute('SELECT work_id, COUNT(*) AS cnt FROM metrics GROUP BY work_id')}
        works_list = []
        for x in c.execute('SELECT id,code,title,stage,current_version FROM work ORDER BY id DESC'):
            item = dict(x)
            item['progress'] = _work_progress_pct(
                item['stage'],
                has_pub=pub_by_work.get(item['id'], 0) > 0,
                has_metrics=met_by_work.get(item['id'], 0) > 0,
            )
            works_list.append(item)
        w['works'] = works_list

        # Schedules across all works for Kalender view
        all_sched = []
        for x in c.execute(
            'SELECT s.id,s.work_id,w.code,w.title,s.version,s.channel,s.planned,s.state '
            'FROM schedules s JOIN work w ON w.id=s.work_id ORDER BY s.planned'
        ):
            item = dict(x)
            item['missed'] = _is_schedule_missed(item['planned'], item['state'], set())
            all_sched.append(item)
        w['all_schedules'] = all_sched

        # Recent activity across studio
        w['events'] = [
            dict(x)
            for x in c.execute(
                'SELECT e.id,e.work_id,w.code,e.kind,e.version,e.detail,e.created '
                'FROM events e LEFT JOIN work w ON w.id=e.work_id ORDER BY e.id DESC LIMIT 15'
            )
        ]

        # Global KPI summary
        total_works = c.execute('SELECT COUNT(*) FROM work').fetchone()[0]
        ready_count = c.execute("SELECT COUNT(*) FROM work WHERE stage='ready'").fetchone()[0]
        published_count = c.execute('SELECT COUNT(*) FROM publications').fetchone()[0]
        total_views = c.execute("SELECT COALESCE(SUM(value),0) FROM metrics WHERE metric='tayangan'").fetchone()[0]
        missed_count = sum(1 for x in all_sched if x['missed'])
        w['summary_stats'] = {
            'total_works': total_works,
            'ready_count': ready_count,
            'published_count': published_count,
            'total_views': int(total_views or 0),
            'missed_schedules': missed_count,
        }

        w['seo'] = _get_seo_row(c, wid, w['title'])
        w['production'] = _get_prod_row(c, wid)

        # Jobs
        w['render_job'] = _parse_job(
            c.execute(
                "SELECT * FROM render_jobs WHERE work_id=? AND kind='render' ORDER BY rowid DESC LIMIT 1",
                (wid,),
            ).fetchone()
        )
        w['upload_job'] = _parse_job(
            c.execute(
                "SELECT * FROM render_jobs WHERE work_id=? AND kind='youtube_upload' ORDER BY rowid DESC LIMIT 1",
                (wid,),
            ).fetchone()
        )
        w['recent_jobs'] = [
            _parse_job(r) for r in c.execute('SELECT * FROM render_jobs ORDER BY rowid DESC LIMIT 10')
        ]

        batch = c.execute('SELECT * FROM idea_batches ORDER BY id DESC LIMIT 1').fetchone()
        selected = {r['slot']: r['work_id'] for r in c.execute('SELECT slot,work_id FROM idea_selections WHERE batch=?', (batch['id'],))}
        meta = c.execute('SELECT source FROM idea_batch_meta WHERE batch=?', (batch['id'],)).fetchone()
        w['planning'] = {
            'batch': batch['id'],
            'source': meta['source'] if meta else 'Kurasi lokal',
            'options': [dict(x, slot=i, work_id=selected.get(i)) for i, x in enumerate(json.loads(batch['options']))],
        }
        w['ai'] = {'enabled': ai_ideas.configuration()['enabled'], 'prompt': ai_ideas.prompt()}
        w['ai_providers'] = ai_ideas.provider_status()
        w['youtube'] = youtube_api.status(dd)
        w['voice_options'] = [{'id': k, 'label': v} for k, v in tts.VOICES.items()]
        w['system'] = {
            'ffmpeg_ok': available(),
            'tts_ok': tts.available(),
            'youtube_sdk_ok': youtube_api.packages_available(),
            'office_installed': (ROOT / 'agents_office_app' / 'package.json').is_file(),
            'backups': _list_backups(),
        }
        return w


def require_verified_proof(proof):
    if proof.strip().casefold().startswith('belum diverifikasi'):
        raise ValueError('Ganti catatan Belum diverifikasi dengan hasil pemeriksaan dan sumber yang benar-benar Anda cek.')


def require_specific_script(script):
    markers = (
        '[Masukkan ',
        '[Jelaskan ',
        '[Tutup ',
        'Tunjukkan contoh langkah demi langkah. Jelaskan hasil yang benar-benar diamati.',
    )
    if any(marker in script for marker in markers):
        raise ValueError('Lengkapi contoh, hasil, dan batasan pada naskah. Hapus semua kalimat panduan.')


def render_work(w, prod=None, seo=None, progress_cb=None):
    """Render approved work to MP4 + PNG + SRT.

    Preserves exact compatibility with test_a1.py when called as render_work(w).
    """
    if w['stage'] not in ('approved', 'rendered'):
        raise Conflict('Render ditolak. Setujui versi naskah terlebih dahulu.')
    if not available():
        raise ValueError('FFmpeg atau Pillow belum tersedia.')
    parts = script_scenes(w['script'])
    out = media_path(w['current_version'], w['code'])
    out.parent.mkdir(parents=True, exist_ok=True)

    payload = dict(
        brand='Sin Studio 21',
        title=w.get('title', 'Sin Studio 21'),
        series=(seo or {}).get('series', 'Langsung Beres'),
        lines=parts,
        seconds=28,
        resolution='1080p',
        burn_captions=True,
        motion=False,
    )

    if prod:
        payload['resolution'] = prod.get('resolution', '1080p')
        payload['burn_captions'] = bool(prod.get('burn_captions', True))
        payload['motion'] = bool(prod.get('motion', True))
        payload['bgm_volume'] = float(prod.get('bgm_volume', 0.14) or 0.14)

        voice_mode = prod.get('voice_mode', 'edge_tts')
        if voice_mode == 'edge_tts':
            if tts.available():
                if progress_cb:
                    progress_cb(10, 'Membuat narasi suara Indonesia (edge-tts)…')

                def _tts_cb(done, total, msg):
                    if progress_cb:
                        pct = 10 + int((done / max(1, total)) * 22)
                        progress_cb(pct, msg)

                payload['voice_files'] = tts.generate_scene_voices(
                    parts,
                    _audio_dir() / 'tts_cache',
                    voice=prod.get('voice_name', 'id-ID-ArdiNeural'),
                    rate=prod.get('voice_rate', '+0%'),
                    progress_cb=_tts_cb,
                )
            else:
                raise ValueError('Suara AI (edge-tts) belum terpasang. Pilih Unggah rekaman sendiri atau Tanpa suara.')
        elif voice_mode == 'upload':
            fname = prod.get('audio_file', '')
            apath = _audio_dir() / Path(fname).name if fname else None
            if not apath or not apath.is_file():
                raise ValueError('File rekaman suara belum diunggah. Unggah MP3/WAV di halaman Produksi terlebih dahulu.')
            payload['audio_path'] = str(apath)
            payload['seconds'] = None
        else:
            # Silent AAC fallback with word-proportional duration
            payload['seconds'] = None

        if prod.get('bgm_file'):
            bpath = _audio_dir() / Path(prod['bgm_file']).name
            if bpath.is_file():
                payload['bgm_path'] = str(bpath)

        raw_imgs = prod.get('scene_images') or {}
        resolved_imgs = {}
        for skey, fname in raw_imgs.items():
            if not fname:
                continue
            ipath = _assets_dir() / Path(fname).name
            if ipath.is_file():
                resolved_imgs[skey] = str(ipath)
        payload['scene_images'] = resolved_imgs

    render(payload, out) if progress_cb is None else render(payload, out, progress_cb=progress_cb)
    return out


def _format_youtube_txt(w, seo):
    title = (seo.get('seo_title') or w['title']).strip()[:100]
    desc = (seo.get('description') or '').strip()
    hashtags = (seo.get('hashtags') or '#Shorts #Teknologi #TipsIT').strip()
    tags = (seo.get('tags') or '').strip()
    lines = [
        '=== SIAP SALIN-TEMPEL KE YOUTUBE STUDIO ===',
        '',
        'JUDUL:',
        title,
        '',
        'DESKRIPSI:',
        desc,
        '',
        hashtags,
        '',
        'TAG (pisahkan koma):',
        tags,
        '',
        'KATEGORI: Science & Technology (ID 28)',
        'AUDIENS: Tidak dibuat untuk anak-anak',
        'BAHASA: Bahasa Indonesia',
    ]
    return '\n'.join(lines) + '\n'


def _write_ready_package(w, script_text, seo):
    out = media_path(w['current_version'], w['code'])
    folder = _data_dir() / 'Siap unggah' / f'{w["code"]}-v{w["current_version"]}'
    folder.mkdir(parents=True, exist_ok=True)
    for ext in ('.mp4', '.srt', '.png'):
        src = out.with_suffix(ext)
        if src.is_file():
            shutil.copyfile(src, folder / f'video{ext}')
    if out.with_suffix('.png').is_file():
        shutil.copyfile(out.with_suffix('.png'), folder / 'cover.png')
    if out.with_suffix('.srt').is_file():
        shutil.copyfile(out.with_suffix('.srt'), folder / 'takarir.srt')
    (folder / 'teks.txt').write_text(w['title'] + '\n\n' + script_text, encoding='utf-8')
    (folder / 'youtube.txt').write_text(_format_youtube_txt(w, seo), encoding='utf-8')
    meta = {
        'code': w['code'],
        'version': w['current_version'],
        'title': seo.get('seo_title') or w['title'],
        'description': seo.get('description') or '',
        'hashtags': seo.get('hashtags') or '#Shorts #Teknologi #TipsIT',
        'tags': [t.strip() for t in str(seo.get('tags') or '').split(',') if t.strip()],
        'series': seo.get('series') or 'Langsung Beres',
        'category_id': seo.get('category_id') or '28',
        'approved': dt.datetime.now().isoformat(timespec='minutes'),
        'media_info': probe_media(out) if out.is_file() else None,
    }
    (folder / 'metadata.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
    (folder / 'siap.json').write_text(
        json.dumps(
            {
                'code': w['code'],
                'version': w['current_version'],
                'approved': meta['approved'],
                'title': meta['title'],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding='utf-8',
    )
    return folder


def _run_background_render(job_id, work_state, prod, seo):
    RENDERING.set()
    try:
        _update_job(job_id, status='running', progress=5, step='Menyiapkan proses render…')
        if os.environ.get('SIN_BRIDGE', '1') == '1':
            bridge.send(bridge.render_event(work_state, 'turn.start'))
        out = render_work(
            work_state,
            prod=prod,
            seo=seo,
            progress_cb=lambda pct, msg: _update_job(job_id, progress=pct, step=msg),
        )
        info = probe_media(out)
        with LOCK, conn() as c:
            cur = c.execute('SELECT stage, current_version FROM work WHERE id=?', (work_state['id'],)).fetchone()
            if cur and cur['current_version'] == work_state['current_version'] and cur['stage'] in ('approved', 'rendered'):
                c.execute("UPDATE work SET stage='rendered', revision=revision+1 WHERE id=?", (work_state['id'],))
                c.execute(
                    "INSERT INTO events(work_id,kind,version,detail) VALUES(?,'render',?,?)",
                    (work_state['id'], work_state['current_version'], f"{out.name} ({info['width']}x{info['height']}, {info['duration']}d)"),
                )
                for i in range(1, 7):
                    c.execute(
                        "INSERT OR REPLACE INTO scene_checks(work_id,version,scene_key,status,note) VALUES(?,?,?,'pending','')",
                        (work_state['id'], work_state['current_version'], f'S{i}'),
                    )
        warnings = []
        if info['duration'] > 180:
            warnings.append('Durasi melebihi batas 3 menit YouTube Shorts. Persingkat naskah.')
        elif info['duration'] > 60:
            warnings.append('Durasi di atas 60 detik. Untuk retensi optimal Shorts, idealnya 30–55 detik.')
        _update_job(
            job_id,
            status='completed',
            progress=100,
            step='Video selesai dibuat dan siap diperiksa.',
            result={'file': out.name, 'media_info': info, 'warnings': warnings},
        )
        if os.environ.get('SIN_BRIDGE', '1') == '1':
            bridge.send(bridge.snapshot(get_state()))
    except Exception as exc:
        _update_job(job_id, status='failed', step='Render gagal.', error=str(exc))
        if os.environ.get('SIN_BRIDGE', '1') == '1':
            bridge.send(bridge.render_event(work_state, 'turn.failed'))
    finally:
        RENDERING.clear()


def _run_background_youtube_upload(job_id, work_state, upload_meta, video_file, cover_file, srt_file, dd):
    try:
        _update_job(job_id, status='running', progress=5, step='Menghubungi YouTube Data API…')
        res = youtube_api.upload_video(
            dd,
            video_file,
            upload_meta,
            cover_path=cover_file,
            srt_path=srt_file,
            progress_cb=lambda pct, msg: _update_job(job_id, progress=pct, step=msg),
        )
        now_local = dt.datetime.now().isoformat(timespec='minutes')
        with LOCK, conn() as c:
            existing = c.execute('SELECT id FROM publications WHERE url=?', (res['url'],)).fetchone()
            if not existing:
                c.execute(
                    'INSERT INTO publications(work_id,version,channel,url,published_at) VALUES(?,?,?,?,?)',
                    (work_state['id'], work_state['current_version'], 'YouTube Shorts', res['url'], now_local),
                )
            c.execute(
                "INSERT INTO events(work_id,kind,version,detail) VALUES(?,'youtube_upload',?,?)",
                (work_state['id'], work_state['current_version'], f"Unggah YouTube ({res['privacy']}): {res['url']}"),
            )
            c.execute('UPDATE work SET revision=revision+1 WHERE id=?', (work_state['id'],))
        _update_job(job_id, status='completed', progress=100, step='Berhasil diunggah ke YouTube.', result=res)
        if os.environ.get('SIN_BRIDGE', '1') == '1':
            bridge.send(bridge.snapshot(get_state()))
    except Exception as exc:
        _update_job(job_id, status='failed', step='Unggah YouTube gagal.', error=str(exc))


def _create_backup():
    dd = _data_dir()
    stamp = dt.datetime.now().strftime('%Y%m%d-%H%M%S')
    dest = _backup_dir() / f'backup-{stamp}'
    dest.mkdir(parents=True, exist_ok=True)
    with conn() as src:
        dst = sqlite3.connect(dest / 'studio.sqlite')
        try:
            src.backup(dst)
        finally:
            dst.close()
    for folder_name in ('media', 'Siap unggah'):
        src_dir = dd / folder_name
        if src_dir.is_dir():
            shutil.copytree(src_dir, dest / folder_name, dirs_exist_ok=True)
    return dest.name


def generate_batch(d):
    if not isinstance(d.get('request_id'), str) or not 8 <= len(d['request_id']) <= 80:
        raise ValueError('Permintaan tidak valid.')
    if d.get('confirm_cost') is not True:
        raise ValueError('Konfirmasi biaya API diperlukan.')
    if not GENERATION_LOCK.acquire(blocking=False):
        raise Conflict('Riset API lain sedang berjalan.')
    try:
        with conn() as c:
            old = c.execute('SELECT body,result FROM requests WHERE request_id=?', (d['request_id'],)).fetchone()
            if old:
                if old['body'] != json.dumps(d, sort_keys=True, ensure_ascii=False):
                    raise Conflict('ID permintaan sudah dipakai.')
                return json.loads(old['result'])
            w = c.execute('SELECT * FROM work WHERE id=?', (active_id(c),)).fetchone()
            if d.get('work_id') != w['id'] or d.get('revision') != w['revision'] or d.get('version') != w['current_version']:
                raise Conflict('Karya aktif berubah. Muat ulang.')
        generated = ai_ideas.generate(d.get('focus'))
        return act(d, generated=generated)
    finally:
        GENERATION_LOCK.release()


def act(d, generated=None):
    if isinstance(d, dict) and d.get('op') == 'generate_ideas' and generated is None:
        return generate_batch(d)
    if not isinstance(d, dict) or not isinstance(d.get('request_id'), str) or not 8 <= len(d['request_id']) <= 80:
        raise ValueError('Permintaan tidak valid.')

    # Handle synchronous render without holding LOCK across slow FFmpeg execution
    if d.get('op') == 'render':
        return _act_sync_render(d)

    # Handle start_render (background thread)
    if d.get('op') == 'start_render':
        return _act_start_render(d)

    # Handle youtube_upload (background thread)
    if d.get('op') == 'youtube_upload':
        return _act_youtube_upload(d)

    with LOCK, conn() as c:
        c.execute('BEGIN IMMEDIATE')
        old = c.execute('SELECT body,result FROM requests WHERE request_id=?', (d['request_id'],)).fetchone()
        body = json.dumps(d, sort_keys=True, ensure_ascii=False)
        if old:
            if old['body'] != body:
                raise Conflict('ID permintaan sudah dipakai untuk tindakan lain.')
            return json.loads(old['result'])
        wid = active_id(c)
        w = c.execute('SELECT * FROM work WHERE id=?', (wid,)).fetchone()
        if d.get('work_id', wid) != wid:
            raise Conflict('Karya aktif berubah. Muat ulang sebelum melanjutkan.')
        if d.get('revision') != w['revision'] or d.get('version') != w['current_version']:
            raise Conflict('Versi telah berubah. Muat ulang dan periksa versi terbaru.')
        op = d.get('op')
        result = {'ok': True}

        if op in ('import_ideas', 'generate_ideas'):
            options = generated if op == 'generate_ideas' else ai_ideas.validate(d.get('payload'))
            if options is None:
                raise ValueError('Hasil riset kosong.')
            batch = c.execute('SELECT MAX(id)+1 FROM idea_batches').fetchone()[0]
            c.execute('INSERT INTO idea_batches VALUES(?,?)', (batch, json.dumps(options, ensure_ascii=False)))
            source = 'OpenAI + pencarian web' if op == 'generate_ideas' else 'Impor manual'
            c.execute('INSERT INTO idea_batch_meta VALUES(?,?)', (batch, source))
            c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'ideas',?,?)", (wid, w['current_version'], f'5 ide baru ({source})'))

        elif op == 'next_ideas':
            batch = c.execute('SELECT MAX(id)+1 FROM idea_batches').fetchone()[0]
            c.execute('INSERT INTO idea_batches VALUES(?,?)', (batch, json.dumps(ideas.options(batch), ensure_ascii=False)))

        elif op == 'select_idea':
            batch, slot = d.get('batch'), d.get('slot')
            latest = c.execute('SELECT * FROM idea_batches ORDER BY id DESC LIMIT 1').fetchone()
            if batch != latest['id'] or type(slot) is not int or not 0 <= slot < 5:
                raise Conflict('Pilihan ide berubah. Muat ulang.')
            picked = c.execute('SELECT work_id FROM idea_selections WHERE batch=? AND slot=?', (batch, slot)).fetchone()
            if picked:
                target = picked['work_id']
            else:
                idea = json.loads(latest['options'])[slot]
                target = c.execute('SELECT COALESCE(MAX(id),0)+1 FROM work').fetchone()[0]
                code = f'IT-{target:03}'
                script, proof = ideas.draft(idea)
                c.execute("INSERT INTO work VALUES(?,?,?,1,1,'revision')", (target, code, idea['title']))
                c.execute('INSERT INTO script_versions(work_id,version,script,proof) VALUES(?,1,?,?)', (target, script, proof))
                _ensure_work_defaults(c, target, idea['title'])
                c.execute('INSERT INTO idea_selections VALUES(?,?,?)', (batch, slot, target))
                c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'idea_selected',1,?)", (target, idea['category']))
            c.execute('UPDATE studio_settings SET active_work=? WHERE id=1', (target,))

        elif op == 'create_work':
            title = str(d.get('title', '')).strip()
            category = str(d.get('category', 'Tips IT')).strip() or 'Tips IT'
            series = str(d.get('series', 'Langsung Beres')).strip()
            if series not in SERIES_LIST:
                series = 'Langsung Beres'
            angle = str(d.get('angle', '')).strip()
            verification = str(d.get('verification', '')).strip() or 'Catat langkah dan bukti uji langsung.'
            if len(title) < 5 or len(title) > 180:
                raise ValueError('Judul ide harus 5 sampai 180 karakter.')
            target = c.execute('SELECT COALESCE(MAX(id),0)+1 FROM work').fetchone()[0]
            code = f'IT-{target:03}'
            script, proof = ideas.draft({
                'title': title,
                'angle': angle or 'Tunjukkan masalah dan solusi praktis langkah demi langkah.',
                'verification': verification,
            })
            c.execute("INSERT INTO work VALUES(?,?,?,1,1,'revision')", (target, code, title))
            c.execute('INSERT INTO script_versions(work_id,version,script,proof) VALUES(?,1,?,?)', (target, script, proof))
            _ensure_work_defaults(c, target, title)
            c.execute('UPDATE work_seo SET series=? WHERE work_id=?', (series, target))
            c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'idea_manual',1,?)", (target, f'{category} · {series}'))
            c.execute('UPDATE studio_settings SET active_work=? WHERE id=1', (target,))
            result = {'ok': True, 'work_id': target, 'code': code}

        elif op == 'activate':
            target = d.get('target')
            if type(target) is not int or not c.execute('SELECT 1 FROM work WHERE id=?', (target,)).fetchone():
                raise ValueError('Karya tidak ditemukan.')
            c.execute('UPDATE studio_settings SET active_work=? WHERE id=1', (target,))

        elif op == 'revise':
            reason = str(d.get('reason', '')).strip()
            if not reason or len(reason) > 500:
                raise ValueError('Isi alasan revisi, maksimal 500 karakter.')
            if w['stage'] != 'review':
                raise Conflict('Naskah tidak sedang menunggu tinjauan.')
            c.execute("INSERT INTO decisions(work_id,version,decision,reason) VALUES(?,?,'revisi',?)", (wid, w['current_version'], reason))
            c.execute("UPDATE work SET stage='revision',revision=revision+1 WHERE id=?", (wid,))
            c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'revision',?,?)", (wid, w['current_version'], reason))

        elif op == 'reopen_revision':
            if w['stage'] not in ('approved', 'rendered', 'ready'):
                raise Conflict('Karya sudah berada di tahap revisi atau tinjauan.')
            reason = str(d.get('reason', '')).strip() or 'Dibuka kembali untuk revisi naskah atau bukti.'
            if len(reason) > 500:
                raise ValueError('Alasan maksimal 500 karakter.')
            c.execute("INSERT INTO decisions(work_id,version,decision,reason) VALUES(?,?,'revisi',?)", (wid, w['current_version'], reason))
            c.execute("UPDATE work SET stage='revision',revision=revision+1 WHERE id=?", (wid,))
            c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'reopen_revision',?,?)", (wid, w['current_version'], reason))

        elif op == 'save_draft':
            if w['stage'] != 'revision':
                raise Conflict('Draf hanya dapat disimpan saat tahap revisi. Klik Kembalikan ke Revisi terlebih dahulu.')
            script = str(d.get('script', '')).strip()
            proof = str(d.get('proof', '')).strip()
            if len(script) > 5000 or len(proof) > 3000:
                raise ValueError('Naskah maksimal 5000 karakter dan bukti maksimal 3000 karakter.')
            c.execute(
                'UPDATE script_versions SET script=?, proof=? WHERE work_id=? AND version=?',
                (script, proof, wid, w['current_version']),
            )
            c.execute('UPDATE work SET revision=revision+1 WHERE id=?', (wid,))
            c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'save_draft',?,'Draf disimpan')", (wid, w['current_version']))

        elif op == 'submit':
            if w['stage'] != 'revision':
                raise Conflict('Karya tidak dalam revisi.')
            script = str(d.get('script', '')).strip()
            proof = str(d.get('proof', '')).strip()
            if len(script.split()) < 6 or not proof or len(script) > 5000 or len(proof) > 3000:
                raise ValueError('Lengkapi naskah (minimal enam kata) dan bukti.')
            require_specific_script(script)
            require_verified_proof(proof)
            version = w['current_version'] + 1
            c.execute('INSERT INTO script_versions(work_id,version,script,proof) VALUES(?,?,?,?)', (wid, version, script, proof))
            c.execute("UPDATE work SET stage='review',current_version=?,revision=revision+1 WHERE id=?", (version, wid))
            c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'submit',?,'Naskah diajukan untuk ditinjau')", (wid, version))

        elif op == 'approve':
            if w['stage'] != 'review':
                raise Conflict('Naskah tidak sedang menunggu tinjauan.')
            row_ver = c.execute('SELECT script,proof FROM script_versions WHERE work_id=? AND version=?', (wid, w['current_version'])).fetchone()
            require_specific_script(row_ver['script'])
            require_verified_proof(row_ver['proof'])
            c.execute("INSERT INTO decisions(work_id,version,decision) VALUES(?,?,'setuju')", (wid, w['current_version']))
            c.execute("UPDATE work SET stage='approved',revision=revision+1 WHERE id=?", (wid,))
            c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'approve',?,'Naskah disetujui')", (wid, w['current_version']))

        elif op == 'update_seo':
            _ensure_work_defaults(c, wid, w['title'])
            series = str(d.get('series', 'Langsung Beres')).strip()
            if series not in SERIES_LIST:
                series = 'Langsung Beres'
            seo_title = str(d.get('seo_title', '')).strip()
            if len(seo_title) > 100:
                raise ValueError('Judul SEO YouTube maksimal 100 karakter.')
            description = str(d.get('description', '')).strip()[:5000]
            hashtags = str(d.get('hashtags', '')).strip()[:400]
            tags = str(d.get('tags', '')).strip()[:500]
            hooks = d.get('hooks', [])
            if not isinstance(hooks, list):
                hooks = []
            hooks = [' '.join(str(x).split())[:180] for x in hooks if str(x).strip()][:3]
            sel_hook = int(d.get('selected_hook', 0) or 0)
            if not 0 <= sel_hook < max(1, len(hooks)):
                sel_hook = 0
            visual_notes = d.get('visual_notes', [])
            if not isinstance(visual_notes, list):
                visual_notes = []
            visual_notes = [str(x).strip()[:300] for x in visual_notes][:6]
            privacy_default = str(d.get('privacy_default', 'private')).strip()
            if privacy_default not in ('private', 'unlisted', 'public', 'scheduled'):
                privacy_default = 'private'
            c.execute(
                'UPDATE work_seo SET series=?, seo_title=?, description=?, hashtags=?, tags=?, '
                'hooks=?, selected_hook=?, visual_notes=?, privacy_default=?, updated=CURRENT_TIMESTAMP WHERE work_id=?',
                (
                    series,
                    seo_title,
                    description,
                    hashtags,
                    tags,
                    json.dumps(hooks, ensure_ascii=False),
                    sel_hook,
                    json.dumps(visual_notes, ensure_ascii=False),
                    privacy_default,
                    wid,
                ),
            )
            c.execute('UPDATE work SET revision=revision+1 WHERE id=?', (wid,))
            c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'seo',?,'Metadata SEO diperbarui')", (wid, w['current_version']))

        elif op == 'apply_ai_draft':
            draft = ai_ideas.validate_script_draft(d.get('payload'))
            _ensure_work_defaults(c, wid, w['title'])
            c.execute(
                'UPDATE work_seo SET seo_title=?, description=?, hashtags=?, tags=?, '
                'hooks=?, selected_hook=0, visual_notes=?, updated=CURRENT_TIMESTAMP WHERE work_id=?',
                (
                    draft['seo_title'],
                    draft['description'],
                    draft['hashtags'],
                    ', '.join(draft['tags']),
                    json.dumps(draft['hooks'], ensure_ascii=False),
                    json.dumps(draft['visual_notes'], ensure_ascii=False),
                    wid,
                ),
            )
            joined_script = '\n'.join(draft['scenes'])
            if w['stage'] == 'revision':
                c.execute(
                    'UPDATE script_versions SET script=? WHERE work_id=? AND version=?',
                    (joined_script, wid, w['current_version']),
                )
            else:
                new_ver = w['current_version'] + 1
                old_proof = c.execute(
                    'SELECT proof FROM script_versions WHERE work_id=? AND version=?',
                    (wid, w['current_version']),
                ).fetchone()['proof']
                c.execute(
                    'INSERT INTO script_versions(work_id,version,script,proof) VALUES(?,?,?,?)',
                    (wid, new_ver, joined_script, old_proof),
                )
                c.execute("UPDATE work SET stage='revision', current_version=? WHERE id=?", (new_ver, wid))
            c.execute('UPDATE work SET revision=revision+1 WHERE id=?', (wid,))
            c.execute(
                "INSERT INTO events(work_id,kind,version,detail) VALUES(?,'ai_draft',?,'Draf AI diterapkan (perlu ditinjau)')",
                (wid, w['current_version']),
            )
            result = {'ok': True, 'draft': draft}

        elif op == 'set_production':
            _ensure_work_defaults(c, wid)
            cur = _get_prod_row(c, wid)
            voice_mode = str(d.get('voice_mode', cur['voice_mode']))
            if voice_mode not in ('edge_tts', 'upload', 'silent'):
                raise ValueError('Mode suara tidak valid.')
            voice_name = tts.normalize_voice(d.get('voice_name', cur['voice_name']))
            voice_rate = tts.normalize_rate(d.get('voice_rate', cur['voice_rate']))
            bgm_volume = float(d.get('bgm_volume', cur['bgm_volume']) or 0.14)
            bgm_volume = max(0.03, min(0.45, bgm_volume))
            burn_captions = 1 if d.get('burn_captions', cur['burn_captions']) else 0
            motion = 1 if d.get('motion', cur['motion']) else 0
            resolution = str(d.get('resolution', cur['resolution']))
            if resolution not in ('1080p', '720p'):
                resolution = '1080p'
            audio_file = '' if d.get('clear_audio') else cur['audio_file']
            bgm_file = '' if d.get('clear_bgm') else cur['bgm_file']
            scene_images = dict(cur['scene_images'])
            clear_scene = d.get('clear_scene_image')
            if clear_scene in scene_images:
                del scene_images[clear_scene]
            c.execute(
                'UPDATE work_production SET voice_mode=?, voice_name=?, voice_rate=?, audio_file=?, '
                'bgm_file=?, bgm_volume=?, burn_captions=?, motion=?, resolution=?, scene_images=?, '
                'updated=CURRENT_TIMESTAMP WHERE work_id=?',
                (
                    voice_mode,
                    voice_name,
                    voice_rate,
                    audio_file,
                    bgm_file,
                    bgm_volume,
                    burn_captions,
                    motion,
                    resolution,
                    json.dumps(scene_images, ensure_ascii=False),
                    wid,
                ),
            )
            c.execute('UPDATE work SET revision=revision+1 WHERE id=?', (wid,))

        elif op == 'qc_scene':
            if w['stage'] not in ('rendered', 'ready'):
                raise Conflict('QC adegan tersedia setelah render.')
            key = str(d.get('scene_key', ''))
            status = str(d.get('status', ''))
            note = str(d.get('note', '')).strip()[:300]
            if key not in {f'S{i}' for i in range(1, 7)} or status not in ('pass', 'fail'):
                raise ValueError('Adegan atau status QC tidak valid.')
            c.execute(
                'INSERT OR REPLACE INTO scene_checks(work_id,version,scene_key,status,note) VALUES(?,?,?,?,?)',
                (wid, w['current_version'], key, status, note),
            )
            c.execute("UPDATE work SET stage='rendered',revision=revision+1 WHERE id=?", (wid,))
            c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'qc_scene',?,?)", (wid, w['current_version'], key + ' ' + status))

        elif op == 'approve_video':
            if w['stage'] != 'rendered':
                raise Conflict('Video belum selesai dirender.')
            if d.get('checked') != 'on':
                raise ValueError('Konfirmasi peninjauan video diperlukan.')
            qc = [x['status'] for x in c.execute('SELECT status FROM scene_checks WHERE work_id=? AND version=?', (wid, w['current_version']))]
            if len(qc) != 6 or any(x != 'pass' for x in qc):
                raise Conflict('Semua enam adegan harus lulus QC sebelum paket disetujui.')
            script_text = c.execute('SELECT script FROM script_versions WHERE work_id=? AND version=?', (wid, w['current_version'])).fetchone()['script']
            seo = _get_seo_row(c, wid, w['title'])
            _write_ready_package(dict(w), script_text, seo)
            c.execute("UPDATE work SET stage='ready',revision=revision+1 WHERE id=?", (wid,))
            c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'approve_video',?,'Paket siap unggah dibuat')", (wid, w['current_version']))

        elif op == 'schedule':
            if w['stage'] != 'ready':
                raise Conflict('Buat paket siap unggah terlebih dahulu.')
            channel = str(d.get('channel', '')).strip()
            planned = str(d.get('planned', '')).strip()
            if channel not in CHANNELS or not planned:
                raise ValueError('Kanal dan waktu wajib diisi.')
            try:
                planned_dt = dt.datetime.fromisoformat(planned)
            except ValueError as exc:
                raise ValueError('Format tanggal/jam jadwal tidak valid.') from exc
            if planned_dt <= dt.datetime.now():
                raise ValueError('Pilih waktu yang akan datang.')
            try:
                c.execute('INSERT INTO schedules(work_id,version,channel,planned) VALUES(?,?,?,?)', (wid, w['current_version'], channel, planned))
            except sqlite3.IntegrityError:
                raise Conflict('Jadwal untuk kanal dan waktu tersebut sudah ada. Pilih jam lain.')
            c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'schedule',?,?)", (wid, w['current_version'], channel + ' ' + planned))
            c.execute('UPDATE work SET revision=revision+1 WHERE id=?', (wid,))

        elif op == 'update_schedule':
            sid = d.get('schedule_id')
            planned = str(d.get('planned', '')).strip()
            if type(sid) is not int or not planned:
                raise ValueError('ID jadwal dan waktu baru wajib diisi.')
            try:
                planned_dt = dt.datetime.fromisoformat(planned)
            except ValueError as exc:
                raise ValueError('Format tanggal/jam tidak valid.') from exc
            if planned_dt <= dt.datetime.now():
                raise ValueError('Pilih waktu baru yang akan datang.')
            row_s = c.execute('SELECT * FROM schedules WHERE id=?', (sid,)).fetchone()
            if not row_s:
                raise ValueError('Jadwal tidak ditemukan.')
            try:
                c.execute("UPDATE schedules SET planned=?, state='rencana' WHERE id=?", (planned, sid))
            except sqlite3.IntegrityError:
                raise Conflict('Slot jadwal tersebut sudah terisi. Pilih waktu lain.')
            c.execute('UPDATE work SET revision=revision+1 WHERE id=?', (wid,))

        elif op == 'delete_schedule':
            sid = d.get('schedule_id')
            if type(sid) is not int:
                raise ValueError('ID jadwal tidak valid.')
            c.execute('DELETE FROM schedules WHERE id=?', (sid,))
            c.execute('UPDATE work SET revision=revision+1 WHERE id=?', (wid,))

        elif op == 'publish':
            if w['stage'] != 'ready':
                raise Conflict('Setujui paket sebelum mencatat unggahan.')
            channel = str(d.get('channel', '')).strip()
            url = str(d.get('url', '')).strip()
            published = str(d.get('published_at', '')).strip()
            if channel not in CHANNELS:
                raise ValueError('Kanal tidak valid.')
            try:
                parsed = urlsplit(url)
                published_time = dt.datetime.fromisoformat(published)
            except ValueError as exc:
                raise ValueError('URL atau waktu tayang tidak valid.') from exc
            if len(url) > 2048 or parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
                raise ValueError('URL tayang harus HTTP atau HTTPS tanpa kredensial.')
            if published_time.tzinfo or published_time > dt.datetime.now():
                raise ValueError('Waktu tayang harus waktu lokal yang sudah berlalu.')
            try:
                c.execute('INSERT INTO publications(work_id,version,channel,url,published_at) VALUES(?,?,?,?,?)', (wid, w['current_version'], channel, url, published))
            except sqlite3.IntegrityError:
                raise Conflict('URL tayang ini sudah pernah dicatat sebelumnya.')
            c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'publish',?,?)", (wid, w['current_version'], channel))
            c.execute('UPDATE work SET revision=revision+1 WHERE id=?', (wid,))

        elif op == 'metric':
            publication = c.execute('SELECT * FROM publications WHERE id=? AND work_id=?', (d.get('publication_id'), wid)).fetchone()
            if not publication:
                raise ValueError('Pilih URL konten yang sudah tayang.')
            channel = publication['channel']
            metric = str(d.get('metric', '')).strip()
            unit = str(d.get('unit', '')).strip()
            observed = str(d.get('observed_at', '')).strip()
            checkpoint = str(d.get('checkpoint', 'manual')).strip()
            if checkpoint not in ('24h', '7d', 'manual'):
                checkpoint = 'manual'
            if metric not in METRIC_UNITS:
                raise ValueError('Metrik tidak valid.')
            if unit not in ('count', 'percent', 'IDR', 'seconds'):
                raise ValueError('Satuan tidak valid.')
            expected = METRIC_UNITS[metric]
            if unit != expected or not observed or d.get('value', '') == '':
                raise ValueError('Satuan, waktu dan nilai wajib sesuai metrik.')
            try:
                value = float(d['value'])
                observed_time = dt.datetime.fromisoformat(observed)
            except ValueError as exc:
                raise ValueError('Nilai atau waktu pengamatan tidak valid.') from exc
            if not math.isfinite(value) or value < 0 or (unit == 'percent' and value > 100) or (unit == 'count' and not value.is_integer()):
                raise ValueError('Nilai metrik di luar rentang yang valid.')
            if observed_time.tzinfo or observed_time > dt.datetime.now() or observed_time < dt.datetime.fromisoformat(publication['published_at']):
                raise ValueError('Waktu pengamatan harus setelah tayang dan tidak di masa depan.')
            c.execute(
                'INSERT INTO metrics(work_id,channel,metric,value,unit,observed_at,source,publication_id,checkpoint) '
                'VALUES(?,?,?,?,?,?,?,?,?)',
                (wid, channel, metric, value, unit, observed, 'manual', publication['id'], checkpoint),
            )
            c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'metric',?,?)", (wid, w['current_version'], 'Metrik ' + metric))
            c.execute('UPDATE work SET revision=revision+1 WHERE id=?', (wid,))

        elif op == 'youtube_sync_stats':
            pub = c.execute('SELECT * FROM publications WHERE id=? AND work_id=?', (d.get('publication_id'), wid)).fetchone()
            if not pub:
                raise ValueError('Pilih URL YouTube yang sudah tayang.')
            stats = youtube_api.fetch_video_stats(_data_dir(), pub['url'])
            now_local = dt.datetime.now().isoformat(timespec='minutes')
            pub_dt = dt.datetime.fromisoformat(pub['published_at'])
            age_hours = (dt.datetime.now() - pub_dt).total_seconds() / 3600
            checkpoint = '7d' if age_hours >= 144 else '24h' if age_hours >= 20 else 'manual'
            for m_key, s_key in (('tayangan', 'views'), ('suka', 'likes'), ('komentar', 'comments')):
                val = stats.get(s_key)
                if val is not None:
                    c.execute(
                        'INSERT INTO metrics(work_id,channel,metric,value,unit,observed_at,source,publication_id,checkpoint) '
                        'VALUES(?,?,?,?,?,?,?,?,?)',
                        (wid, pub['channel'], m_key, float(val), 'count', now_local, 'youtube_api', pub['id'], checkpoint),
                    )
            c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'yt_stats',?,?)", (wid, w['current_version'], f"Statistik YouTube disinkronkan ({stats.get('views')} tayangan)"))
            c.execute('UPDATE work SET revision=revision+1 WHERE id=?', (wid,))
            result = {'ok': True, 'stats': stats}

        elif op == 'youtube_disconnect':
            youtube_api.disconnect(_data_dir())
            c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'yt_disconnect',?,'Koneksi YouTube diputuskan')", (wid, w['current_version']))
            c.execute('UPDATE work SET revision=revision+1 WHERE id=?', (wid,))

        elif op == 'create_backup':
            backup_name = _create_backup()
            c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'backup',?,?)", (wid, w['current_version'], backup_name))
            result = {'ok': True, 'backup': backup_name}

        else:
            raise ValueError('Tindakan tidak dikenal.')

        c.execute('INSERT INTO requests VALUES(?,?,?)', (d['request_id'], body, json.dumps(result, ensure_ascii=False)))

    if os.environ.get('SIN_BRIDGE', '1') == '1':
        bridge.send(bridge.snapshot(get_state()))
    return result


def _act_sync_render(d):
    """Synchronous render kept for test_a1.py while releasing LOCK during FFmpeg work."""
    with LOCK, conn() as c:
        old = c.execute('SELECT body,result FROM requests WHERE request_id=?', (d['request_id'],)).fetchone()
        body = json.dumps(d, sort_keys=True, ensure_ascii=False)
        if old:
            if old['body'] != body:
                raise Conflict('ID permintaan sudah dipakai untuk tindakan lain.')
            return json.loads(old['result'])
        wid = active_id(c)
        w = c.execute('SELECT * FROM work WHERE id=?', (wid,)).fetchone()
        if d.get('work_id', wid) != wid:
            raise Conflict('Karya aktif berubah. Muat ulang sebelum melanjutkan.')
        if d.get('revision') != w['revision'] or d.get('version') != w['current_version']:
            raise Conflict('Versi telah berubah. Muat ulang dan periksa versi terbaru.')
        if w['stage'] not in ('approved', 'rendered'):
            raise Conflict('Render ditolak. Setujui versi naskah terlebih dahulu.')
        script = c.execute('SELECT script FROM script_versions WHERE work_id=? AND version=?', (wid, w['current_version'])).fetchone()['script']
        render_state = dict(w, script=script)

    RENDERING.set()
    try:
        if os.environ.get('SIN_BRIDGE', '1') == '1':
            bridge.send(bridge.render_event(render_state, 'turn.start'))
        out = render_work(render_state)
    except Exception:
        if os.environ.get('SIN_BRIDGE', '1') == '1':
            bridge.send(bridge.render_event(render_state, 'turn.failed'))
        raise
    finally:
        RENDERING.clear()

    result = {'ok': True}
    with LOCK, conn() as c:
        c.execute('BEGIN IMMEDIATE')
        c.execute("UPDATE work SET stage='rendered',revision=revision+1 WHERE id=?", (wid,))
        c.execute("INSERT INTO events(work_id,kind,version,detail) VALUES(?,'render',?,?)", (wid, w['current_version'], str(out.name)))
        for i in range(1, 7):
            c.execute("INSERT OR REPLACE INTO scene_checks(work_id,version,scene_key,status,note) VALUES(?,?,?,'pending','')", (wid, w['current_version'], f'S{i}'))
        c.execute('INSERT OR REPLACE INTO requests VALUES(?,?,?)', (d['request_id'], body, json.dumps(result)))
    if os.environ.get('SIN_BRIDGE', '1') == '1':
        bridge.send(bridge.snapshot(get_state()))
    return result


def _act_start_render(d):
    with JOB_LOCK:
        with LOCK, conn() as c:
            c.execute('BEGIN IMMEDIATE')
            old = c.execute('SELECT body,result FROM requests WHERE request_id=?', (d['request_id'],)).fetchone()
            body = json.dumps(d, sort_keys=True, ensure_ascii=False)
            if old:
                if old['body'] != body:
                    raise Conflict('ID permintaan sudah dipakai untuk tindakan lain.')
                return json.loads(old['result'])
            wid = active_id(c)
            w = c.execute('SELECT * FROM work WHERE id=?', (wid,)).fetchone()
            if d.get('work_id', wid) != wid:
                raise Conflict('Karya aktif berubah. Muat ulang sebelum melanjutkan.')
            if d.get('revision') != w['revision'] or d.get('version') != w['current_version']:
                raise Conflict('Versi telah berubah. Muat ulang dan periksa versi terbaru.')
            if w['stage'] not in ('approved', 'rendered'):
                raise Conflict('Setujui naskah terlebih dahulu sebelum membuat video.')
            active_job = c.execute(
                "SELECT id FROM render_jobs WHERE kind='render' AND status IN ('queued','running') LIMIT 1"
            ).fetchone()
            if active_job:
                raise Conflict('Masih ada proses render yang sedang berjalan. Tunggu sampai selesai.')
            script = c.execute('SELECT script FROM script_versions WHERE work_id=? AND version=?', (wid, w['current_version'])).fetchone()['script']
            work_state = dict(w, script=script)
            prod = _get_prod_row(c, wid)
            seo = _get_seo_row(c, wid, w['title'])
            job_id = 'job-' + uuid.uuid4().hex[:12]
            c.execute(
                "INSERT INTO render_jobs(id,work_id,version,kind,status,progress,step) VALUES(?,?,?,'render','queued',2,'Menunggu antrean render…')",
                (job_id, wid, w['current_version']),
            )
            result = {'ok': True, 'job_id': job_id}
            c.execute('INSERT INTO requests VALUES(?,?,?)', (d['request_id'], body, json.dumps(result)))

    t = threading.Thread(target=_run_background_render, args=(job_id, work_state, prod, seo), daemon=True)
    t.start()
    return result


def _act_youtube_upload(d):
    dd = _data_dir()
    with JOB_LOCK:
        with LOCK, conn() as c:
            c.execute('BEGIN IMMEDIATE')
            old = c.execute('SELECT body,result FROM requests WHERE request_id=?', (d['request_id'],)).fetchone()
            body = json.dumps(d, sort_keys=True, ensure_ascii=False)
            if old:
                if old['body'] != body:
                    raise Conflict('ID permintaan sudah dipakai untuk tindakan lain.')
                return json.loads(old['result'])
            wid = active_id(c)
            w = c.execute('SELECT * FROM work WHERE id=?', (wid,)).fetchone()
            if d.get('work_id', wid) != wid:
                raise Conflict('Karya aktif berubah. Muat ulang.')
            if d.get('revision') != w['revision'] or d.get('version') != w['current_version']:
                raise Conflict('Versi berubah. Muat ulang terlebih dahulu.')
            if w['stage'] != 'ready':
                raise Conflict('Video wajib disetujui (Persetujuan 2) sebelum diunggah ke YouTube.')
            if d.get('confirm_upload') is not True:
                raise ValueError('Centang konfirmasi unggah ke YouTube terlebih dahulu.')
            if not youtube_api.status(dd)['connected']:
                raise ValueError('Akun YouTube belum terhubung. Hubungkan di menu Pengaturan terlebih dahulu.')
            active_job = c.execute(
                "SELECT id FROM render_jobs WHERE kind='youtube_upload' AND status IN ('queued','running') LIMIT 1"
            ).fetchone()
            if active_job:
                raise Conflict('Proses unggah YouTube lain sedang berjalan. Tunggu sampai selesai.')
            seo = _get_seo_row(c, wid, w['title'])
            work_state = dict(w)
            upload_meta = {
                'title': str(d.get('title') or seo.get('seo_title') or w['title']).strip()[:100],
                'description': str(d.get('description') if d.get('description') is not None else seo.get('description', '')),
                'hashtags': str(d.get('hashtags') if d.get('hashtags') is not None else seo.get('hashtags', '')),
                'tags': d.get('tags') if d.get('tags') is not None else seo.get('tags', ''),
                'category_id': seo.get('category_id', '28'),
                'privacy': str(d.get('privacy') or 'private'),
                'publish_at': str(d.get('publish_at') or ''),
                'upload_cover': bool(d.get('upload_cover', True)),
                'upload_captions': bool(d.get('upload_captions', True)),
            }
            vfile = media_path(w['current_version'], w['code'])
            if not vfile.is_file():
                raise ValueError('Berkas video MP4 belum ditemukan.')
            job_id = 'yt-' + uuid.uuid4().hex[:12]
            c.execute(
                "INSERT INTO render_jobs(id,work_id,version,kind,status,progress,step) VALUES(?,?,?,'youtube_upload','queued',2,'Menyiapkan unggahan YouTube…')",
                (job_id, wid, w['current_version']),
            )
            result = {'ok': True, 'job_id': job_id}
            c.execute('INSERT INTO requests VALUES(?,?,?)', (d['request_id'], body, json.dumps(result)))

    t = threading.Thread(
        target=_run_background_youtube_upload,
        args=(job_id, work_state, upload_meta, vfile, vfile.with_suffix('.png'), vfile.with_suffix('.srt'), dd),
        daemon=True,
    )
    t.start()
    return result


def _handle_upload(kind, filename, raw_bytes, scene_key=''):
    if not raw_bytes or len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise ValueError('Ukuran file kosong atau melebihi batas 25 MB.')
    dd = _data_dir()
    ext = Path(str(filename or '')).suffix.lower()

    if kind == 'youtube_secret':
        youtube_api.save_client_secret(dd, raw_bytes)
        return {'ok': True, 'kind': kind}

    with LOCK, conn() as c:
        wid = active_id(c)
        _ensure_work_defaults(c, wid)

        if kind in ('voice', 'bgm'):
            if ext not in ALLOWED_AUDIO_EXT:
                raise ValueError('Format audio harus MP3, WAV, M4A, atau OGG.')
            adir = _audio_dir()
            adir.mkdir(parents=True, exist_ok=True)
            safe_name = f'{kind}-w{wid}-{uuid.uuid4().hex[:8]}{ext}'
            dest = adir / safe_name
            dest.write_bytes(raw_bytes)
            dur = tts.probe_audio_duration(dest)
            if kind == 'voice':
                c.execute(
                    "UPDATE work_production SET audio_file=?, voice_mode='upload', updated=CURRENT_TIMESTAMP WHERE work_id=?",
                    (safe_name, wid),
                )
            else:
                c.execute(
                    'UPDATE work_production SET bgm_file=?, updated=CURRENT_TIMESTAMP WHERE work_id=?',
                    (safe_name, wid),
                )
            c.execute('UPDATE work SET revision=revision+1 WHERE id=?', (wid,))
            return {'ok': True, 'file': safe_name, 'duration': round(dur, 2)}

        if kind == 'scene_image':
            if scene_key not in {f'S{i}' for i in range(1, 7)}:
                raise ValueError('Pilih slot adegan S1 sampai S6.')
            if ext not in ALLOWED_IMAGE_EXT:
                raise ValueError('Format gambar harus PNG, JPG, JPEG, atau WEBP.')
            idir = _assets_dir()
            idir.mkdir(parents=True, exist_ok=True)
            safe_name = f'img-w{wid}-{scene_key}-{uuid.uuid4().hex[:8]}{ext}'
            (idir / safe_name).write_bytes(raw_bytes)
            cur = _get_prod_row(c, wid)
            images = dict(cur['scene_images'])
            images[scene_key] = safe_name
            c.execute(
                'UPDATE work_production SET scene_images=?, updated=CURRENT_TIMESTAMP WHERE work_id=?',
                (json.dumps(images, ensure_ascii=False), wid),
            )
            c.execute('UPDATE work SET revision=revision+1 WHERE id=?', (wid,))
            return {'ok': True, 'file': safe_name, 'scene_key': scene_key}

    raise ValueError('Jenis unggahan tidak dikenal.')


class Handler(BaseHTTPRequestHandler):
    def reply(self, b, code=200, kind='application/json; charset=utf-8', extra_headers=None, head_only=False):
        if not isinstance(b, bytes):
            b = json.dumps(b, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(b)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, str(v))
        self.end_headers()
        if not head_only:
            self.wfile.write(b)

    def _serve_file_ranged(self, target, mime, head_only=False):
        if not target.is_file():
            return self.send_error(404)
        size = target.stat().st_size
        range_hdr = self.headers.get('Range', '')
        start, end, status = 0, max(0, size - 1), 200
        if range_hdr.startswith('bytes=') and size > 0:
            spec = range_hdr[6:].split(',', 1)[0].strip()
            parts = spec.split('-', 1)
            try:
                if parts[0]:
                    start = int(parts[0])
                if len(parts) > 1 and parts[1]:
                    end = int(parts[1])
                if not parts[0] and len(parts) > 1 and parts[1]:
                    suffix_len = int(parts[1])
                    start = max(0, size - suffix_len)
                    end = size - 1
            except ValueError:
                return self.send_error(416)
            if start < 0 or start >= size or end < start:
                self.send_response(416)
                self.send_header('Content-Range', f'bytes */{size}')
                self.end_headers()
                return
            end = min(end, size - 1)
            status = 206

        length = (end - start + 1) if size > 0 else 0
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Length', str(length))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        if status == 206:
            self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
        self.end_headers()
        if head_only or length == 0:
            return
        with open(target, 'rb') as fh:
            fh.seek(start)
            remaining = length
            while remaining > 0:
                chunk = fh.read(min(65536, remaining))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)

    def _safe_route_file(self, url_path, prefix, base_dir, mime_map):
        raw = url_path.removeprefix(prefix)
        if not raw or '/' in raw or '\\' in raw or '..' in raw:
            return None, None
        target = (base_dir / raw).resolve()
        if target.parent != base_dir.resolve() or not target.is_file():
            return None, None
        return target, mime_map.get(target.suffix.lower(), 'application/octet-stream')

    def do_HEAD(self):
        return self._handle_get(head_only=True)

    def do_GET(self):
        return self._handle_get(head_only=False)

    def _allowed_hosts(self):
        port = str(HOST.split(':')[-1])
        return {HOST, f'127.0.0.1:{port}', f'localhost:{port}'}

    def _valid_host(self):
        h = (self.headers.get('Host') or '').strip().lower()
        return h in {x.lower() for x in self._allowed_hosts()}

    def _handle_get(self, head_only=False):
        if not self._valid_host():
            return self.send_error(403)
        parsed = urlsplit(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == '/favicon.ico':
            self.send_response(204)
            self.end_headers()
            return

        if path == '/':
            office_html = (ROOT / 'office.html').read_text(encoding='utf-8')
            integ_html = (ROOT / 'integration.html').read_text(encoding='utf-8').replace('__TOKEN__', TOKEN)
            return self.reply(office_html.replace('</body>', integ_html + '</body>').encode('utf-8'), kind='text/html; charset=utf-8', head_only=head_only)

        if path == '/api/state':
            return self.reply(get_state(), head_only=head_only)

        if path == '/api/prompts':
            w = get_state()
            focus = (qs.get('focus') or ['IT untuk audiens Indonesia'])[0][:300]
            return self.reply(
                {
                    'ideas': ai_ideas.prompt(focus),
                    'script': ai_ideas.script_prompt(w),
                    'review': ai_ideas.review_prompt(w),
                },
                head_only=head_only,
            )

        if path.startswith('/api/jobs/'):
            jid = path.removeprefix('/api/jobs/').strip()
            with conn() as c:
                row = c.execute('SELECT * FROM render_jobs WHERE id=?', (jid,)).fetchone()
            if not row:
                return self.reply({'error': 'Tugas tidak ditemukan.'}, 404, head_only=head_only)
            return self.reply(_parse_job(row), head_only=head_only)

        if path == '/api/voice-preview':
            voice = tts.normalize_voice((qs.get('voice') or ['id-ID-ArdiNeural'])[0])
            try:
                sample = tts.synthesize_text(
                    'Halo, ini contoh suara narasi bahasa Indonesia di Sin Studio 21.',
                    _audio_dir() / 'tts_cache' / f'preview-{voice}.mp3',
                    voice=voice,
                    cache_dir=_audio_dir() / 'tts_cache',
                )
                return self._serve_file_ranged(sample, 'audio/mpeg', head_only=head_only)
            except Exception as exc:
                return self.reply({'error': str(exc)}, 400, head_only=head_only)

        if path == '/api/youtube/auth/start':
            try:
                redirect_uri = f'http://{HOST}/api/youtube/callback'
                auth_url, _ = youtube_api.build_auth_url(_data_dir(), redirect_uri)
                return self.reply({'auth_url': auth_url}, head_only=head_only)
            except Exception as exc:
                return self.reply({'error': str(exc)}, 400, head_only=head_only)

        if path == '/api/youtube/callback':
            code = (qs.get('code') or [''])[0]
            state = (qs.get('state') or [''])[0]
            err = (qs.get('error') or [''])[0]
            if err:
                msg = quote('Login Google dibatalkan: ' + err)
                self.send_response(302)
                self.send_header('Location', f'/dashboard?yt=err&msg={msg}#pengaturan')
                self.end_headers()
                return
            try:
                youtube_api.finish_auth(_data_dir(), code, state, redirect_uri=f'http://{HOST}/api/youtube/callback')
                self.send_response(302)
                self.send_header('Location', '/dashboard?yt=ok#pengaturan')
                self.end_headers()
                return
            except Exception as exc:
                msg = quote(str(exc)[:200])
                self.send_response(302)
                self.send_header('Location', f'/dashboard?yt=err&msg={msg}#pengaturan')
                self.end_headers()
                return

        if path.startswith('/media/'):
            target, mime = self._safe_route_file(
                path, '/media/', _data_dir() / 'media',
                {'.mp4': 'video/mp4', '.srt': 'application/x-subrip', '.png': 'image/png'},
            )
            if not target:
                return self.send_error(404)
            return self._serve_file_ranged(target, mime, head_only=head_only)

        if path.startswith('/audio/'):
            target, mime = self._safe_route_file(
                path, '/audio/', _audio_dir(),
                {'.mp3': 'audio/mpeg', '.wav': 'audio/wav', '.m4a': 'audio/mp4', '.ogg': 'audio/ogg'},
            )
            if not target:
                return self.send_error(404)
            return self._serve_file_ranged(target, mime, head_only=head_only)

        if path.startswith('/assets/'):
            target, mime = self._safe_route_file(
                path, '/assets/', _assets_dir(),
                {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp'},
            )
            if not target:
                return self.send_error(404)
            return self._serve_file_ranged(target, mime, head_only=head_only)

        if path == '/dashboard':
            html = (ROOT / 'dashboard.html').read_text(encoding='utf-8').replace('__TOKEN__', TOKEN)
            return self.reply(html.encode('utf-8'), kind='text/html; charset=utf-8', head_only=head_only)

        static_map = {
            '/dashboard.css': ('dashboard.css', 'text/css; charset=utf-8'),
            '/dashboard.js': ('dashboard.js', 'text/javascript; charset=utf-8'),
            '/planning.js': ('planning.js', 'text/javascript; charset=utf-8'),
            '/distribution.js': ('distribution.js', 'text/javascript; charset=utf-8'),
        }
        if path in static_map:
            fname, mime = static_map[path]
            return self.reply((ROOT / fname).read_bytes(), kind=mime, head_only=head_only)

        self.send_error(404)

    def _authorized_post(self):
        origin = (self.headers.get('Origin') or '').strip().lower()
        allowed_origins = {'http://' + x.lower() for x in self._allowed_hosts()}
        return (
            self._valid_host()
            and origin in allowed_origins
            and self.headers.get('X-Sin-Token') == TOKEN
        )

    def do_POST(self):
        if self.path == '/api/upload':
            if not self._authorized_post():
                return self.reply({'error': 'Sesi server berubah. Muat ulang halaman sebelum melanjutkan.'}, 403)
            try:
                n = int(self.headers.get('Content-Length', '0'))
                if not 0 < n <= MAX_UPLOAD_BYTES + 200_000:
                    raise ValueError('Ukuran file tidak valid (maksimal 25 MB).')
                ct = (self.headers.get('Content-Type') or '').split(';', 1)[0].strip().lower()
                raw = self.rfile.read(n)
                if ct == 'application/json':
                    payload = json.loads(raw)
                    kind = str(payload.get('kind', ''))
                    filename = str(payload.get('filename', 'file'))
                    scene_key = str(payload.get('scene_key', ''))
                    data_b64 = str(payload.get('data_base64', ''))
                    if ',' in data_b64 and data_b64.startswith('data:'):
                        data_b64 = data_b64.split(',', 1)[1]
                    file_bytes = base64.b64decode(data_b64, validate=True)
                else:
                    kind = str(self.headers.get('X-Upload-Kind', ''))
                    filename = unquote(str(self.headers.get('X-Filename', 'file')))
                    scene_key = str(self.headers.get('X-Scene-Key', ''))
                    file_bytes = raw
                return self.reply(_handle_upload(kind, filename, file_bytes, scene_key=scene_key))
            except (ValueError, TypeError, json.JSONDecodeError) as exc:
                return self.reply({'error': str(exc)}, 400)
            except Exception as exc:
                return self.reply({'error': f'Gagal mengunggah file: {exc}'}, 500)

        if self.path != '/api/action' or not self._authorized_post() or (self.headers.get('Content-Type') or '').split(';', 1)[0].strip() != 'application/json':
            return self.reply({'error': 'Sesi server berubah. Muat ulang halaman sebelum melanjutkan.'}, 403)
        try:
            n = int(self.headers.get('Content-Length', '0'))
            if not 0 < n <= 200_000:
                raise ValueError('Ukuran permintaan tidak valid.')
            return self.reply(act(json.loads(self.rfile.read(n))))
        except Conflict as exc:
            return self.reply({'error': str(exc)}, 409)
        except sqlite3.IntegrityError:
            return self.reply({'error': 'Data yang sama sudah tercatat. Periksa kembali isian Anda.'}, 409)
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            return self.reply({'error': str(exc)}, 400)
        except Exception as exc:
            return self.reply({'error': f'Terjadi gangguan internal: {exc}'}, 500)

    def log_message(self, *args):
        pass


if __name__ == '__main__':
    initialize()
    if os.environ.get('SIN_BRIDGE', '1') == '1':
        bridge.send(bridge.snapshot(get_state()))

        def keep_office_updated():
            import time
            while True:
                time.sleep(300)
                if not RENDERING.is_set():
                    bridge.send(bridge.snapshot(get_state()))

        threading.Thread(target=keep_office_updated, daemon=True).start()
    print('Sin Studio 21 · http://' + HOST, flush=True)
    ThreadingHTTPServer(('127.0.0.1', PORT), Handler).serve_forever()
