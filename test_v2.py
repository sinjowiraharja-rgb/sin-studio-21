"""Automated v2 tests: bug fixes, 1080p audio render, SEO, AI drafts, YouTube API mocks, HTTP Range, backups."""
import datetime as dt
import io
import json
import os
import sqlite3
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import uuid
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

TEMP_DIR = tempfile.mkdtemp(prefix='sin-v2-')
os.environ['SIN_DATA'] = TEMP_DIR
os.environ['SIN_BRIDGE'] = '0'

import ai_ideas
import media
import server as s
import tts
import youtube_api


def _act(op, **extra):
    w = s.get_state()
    return s.act(dict(
        op=op,
        request_id=uuid.uuid4().hex,
        work_id=w['id'],
        revision=w['revision'],
        version=w['current_version'],
        **extra,
    ))


class StudioV2Tests(unittest.TestCase):
    def setUp(self):
        Path(s.DB).unlink(missing_ok=True)
        for name in ('youtube_client_secret.json', 'youtube_token.json'):
            (Path(s.DATA) / name).unlink(missing_ok=True)
        s.initialize()

    def test_duplicate_schedule_and_url_return_conflict(self):
        _act('approve')
        _act('render')
        for i in range(1, 7):
            _act('qc_scene', scene_key=f'S{i}', status='pass', note='OK')
        _act('approve_video', checked='on')
        future = (dt.datetime.now() + dt.timedelta(days=2)).isoformat(timespec='minutes')
        _act('schedule', channel='YouTube Shorts', planned=future)
        with self.assertRaises(s.Conflict):
            _act('schedule', channel='YouTube Shorts', planned=future)
        past = (dt.datetime.now() - dt.timedelta(hours=2)).isoformat(timespec='minutes')
        _act('publish', channel='YouTube Shorts', url='https://www.youtube.com/shorts/abc12345678', published_at=past)
        with self.assertRaises(s.Conflict):
            _act('publish', channel='TikTok', url='https://www.youtube.com/shorts/abc12345678', published_at=past)

    def test_reopen_revision_from_rendered_and_ready(self):
        _act('approve')
        _act('render')
        _act('qc_scene', scene_key='S2', status='fail', note='Teks kurang tepat')
        _act('reopen_revision', reason='Perbaiki S2')
        self.assertEqual(s.get_state()['stage'], 'revision')
        _act('submit', script='Hook menarik. Masalah jelas. Bukti satu. Bukti dua. Hasil nyata. Ajak simpan.', proof='Uji lokal selesai.')
        _act('approve')
        _act('render')
        for i in range(1, 7):
            _act('qc_scene', scene_key=f'S{i}', status='pass', note='OK')
        _act('approve_video', checked='on')
        self.assertEqual(s.get_state()['stage'], 'ready')
        _act('reopen_revision', reason='Cek ulang setelah paket jadi')
        self.assertEqual(s.get_state()['stage'], 'revision')

    def test_missed_schedule_flagged_and_rescheduled(self):
        _act('approve')
        _act('render')
        for i in range(1, 7):
            _act('qc_scene', scene_key=f'S{i}', status='pass', note='OK')
        _act('approve_video', checked='on')
        past = (dt.datetime.now() - dt.timedelta(hours=3)).isoformat(timespec='minutes')
        with s.conn() as c:
            c.execute("INSERT INTO schedules(work_id,version,channel,planned,state) VALUES(1,1,'YouTube Shorts',?,'rencana')", (past,))
        st = s.get_state()
        self.assertTrue(st['schedules'][0]['missed'])
        self.assertEqual(st['summary_stats']['missed_schedules'], 1)
        sid = st['schedules'][0]['id']
        future = (dt.datetime.now() + dt.timedelta(days=1)).isoformat(timespec='minutes')
        _act('update_schedule', schedule_id=sid, planned=future)
        self.assertFalse(s.get_state()['schedules'][0]['missed'])
        _act('delete_schedule', schedule_id=sid)
        self.assertEqual(len(s.get_state()['schedules']), 0)

    def test_render_1080p_has_audio_cover_srt_and_package_metadata(self):
        _act('approve')
        _act('update_seo', series='Saya Uji', seo_title='Kenapa ZIP Bisa Lebih Kecil?', description='Bukti nyata uji CSV.', hashtags='#Shorts #Data', tags='zip,csv,it')
        out = s.media_path(1, 'IT-001')
        # Render at 1080p with silent fallback + motion off for speed, then verify stream specs
        payload = {
            'brand': 'Sin Studio 21',
            'title': 'Kenapa ZIP Bisa Lebih Kecil?',
            'series': 'Saya Uji',
            'lines': s.script_scenes(s.SCRIPT),
            'seconds': 6,
            'resolution': '1080p',
            'burn_captions': True,
            'motion': False,
        }
        info = media.render(payload, out)
        self.assertEqual((info['width'], info['height']), (1080, 1920))
        self.assertTrue(info['has_audio'])
        self.assertEqual(info['audio_codec'], 'aac')
        self.assertEqual(out.with_suffix('.srt').read_text(encoding='utf-8').count('\n\n'), 6)
        self.assertTrue(out.with_suffix('.png').is_file())
        with s.conn() as c:
            c.execute("UPDATE work SET stage='rendered' WHERE id=1")
        for i in range(1, 7):
            _act('qc_scene', scene_key=f'S{i}', status='pass', note='OK')
        _act('approve_video', checked='on')
        pkg = Path(s.DATA) / 'Siap unggah' / 'IT-001-v1'
        self.assertTrue((pkg / 'youtube.txt').is_file())
        self.assertTrue((pkg / 'metadata.json').is_file())
        self.assertTrue((pkg / 'cover.png').is_file())
        self.assertIn('Kenapa ZIP Bisa Lebih Kecil?', (pkg / 'youtube.txt').read_text(encoding='utf-8'))

    def test_background_render_queue_and_interrupted_recovery(self):
        with s.conn() as c:
            c.execute("INSERT INTO render_jobs(id,work_id,version,kind,status,progress) VALUES('stuck-1',1,1,'render','running',40)")
        s.initialize()
        with s.conn() as c:
            row = c.execute("SELECT status FROM render_jobs WHERE id='stuck-1'").fetchone()
        self.assertEqual(row['status'], 'interrupted')

        _act('approve')
        _act('set_production', voice_mode='silent', resolution='720p', motion=False, burn_captions=True)
        res = _act('start_render')
        job_id = res['job_id']
        for _ in range(90):
            with s.conn() as c:
                j = dict(c.execute('SELECT * FROM render_jobs WHERE id=?', (job_id,)).fetchone())
            if j['status'] in ('completed', 'failed'):
                break
            time.sleep(0.25)
        self.assertEqual(j['status'], 'completed', msg=j.get('error'))
        self.assertEqual(s.get_state()['stage'], 'rendered')
        self.assertTrue(s.get_state()['media_info']['has_audio'])

    def test_create_work_save_draft_and_ai_fenced_json(self):
        res = _act('create_work', title='Cara cek kesehatan baterai laptop', category='Perangkat', series='Langsung Beres', angle='Pakai powercfg /batteryreport', verification='Uji di Windows 11')
        self.assertEqual(res['code'], 'IT-002')
        _act('save_draft', script='Draf awal sementara.', proof='Belum diverifikasi. Cek powercfg.')
        self.assertEqual(s.get_state()['stage'], 'revision')
        fenced = '```json\n' + json.dumps({
            'hooks': ['Baterai laptop boros? Cek ini!', 'Cuma 10 detik cek baterai', 'Jangan ganti baterai sebelum cek ini'],
            'scenes': [
                'Baterai laptopmu cepat habis? Cek kesehatannya sekarang.',
                'Banyak orang langsung ganti baterai padahal belum cek kapasitas asli.',
                'Buka Terminal Windows lalu ketik powercfg garis miring batteryreport.',
                'Buka file HTML laporan yang muncul di folder pengguna.',
                'Bandingkan Design Capacity dengan Full Charge Capacity.',
                'Simpan video ini supaya gampang dicoba nanti!',
            ],
            'seo_title': 'Cara Cek Kesehatan Baterai Laptop Windows Tanpa Aplikasi',
            'description': 'Langkah cepat cek battery report bawaan Windows.',
            'hashtags': '#Teknologi #Laptop',
            'tags': ['baterai laptop', 'windows 11', 'tips laptop'],
            'visual_notes': ['Screenshot laptop', 'Ikon baterai', 'Terminal', 'File HTML', 'Angka kapasitas', 'CTA'],
        }) + '\n```'
        _act('apply_ai_draft', payload=fenced)
        st = s.get_state()
        self.assertEqual(st['stage'], 'revision')  # Never auto-approved
        self.assertIn('#Shorts', st['seo']['hashtags'])
        self.assertEqual(len(st['seo']['hooks']), 3)
        self.assertEqual(st['seo']['seo_title'], 'Cara Cek Kesehatan Baterai Laptop Windows Tanpa Aplikasi')

    def test_meta_muse_and_gemini_provider_detection(self):
        with patch.dict(os.environ, {'SIN_AI_PROVIDER': 'meta', 'META_API_KEY': 'fake-key', 'SIN_META_MODEL': 'muse-spark-1.3'}, clear=False):
            ps = ai_ideas.provider_status()
            self.assertEqual(ps['mode'], 'api')
            self.assertEqual(ps['active_provider'], 'meta')
            self.assertTrue(ps['providers']['meta']['configured'])

    def test_youtube_api_validation_upload_and_stats_mock(self):
        bad = b'{"hello":"world"}'
        with self.assertRaises(ValueError):
            youtube_api.save_client_secret(s.DATA, bad)
        good = json.dumps({'installed': {'client_id': 'id123', 'client_secret': 'sec123', 'auth_uri': 'https://a', 'token_uri': 'https://b'}}).encode()
        youtube_api.save_client_secret(s.DATA, good)
        self.assertTrue(youtube_api.status(s.DATA)['has_client_secret'])
        self.assertEqual(youtube_api.extract_video_id('https://www.youtube.com/shorts/AbCdEf12345'), 'AbCdEf12345')
        self.assertEqual(youtube_api.extract_video_id('https://youtu.be/XyZ98765432'), 'XyZ98765432')

        # Upload blocked before stage == ready
        with self.assertRaises(s.Conflict):
            _act('youtube_upload', confirm_upload=True, title='Test')

        # Fake YouTube service for resumable upload + thumbnail + captions + stats
        class FakeInsertReq:
            def next_chunk(self):
                return None, {'id': 'AbCdEf12345'}

        class FakeExec:
            def __init__(self, ret):
                self._ret = ret

            def execute(self):
                return self._ret

        class FakeVideos:
            def insert(self, **kw):
                return FakeInsertReq()

            def list(self, **kw):
                return FakeExec({'items': [{'id': 'AbCdEf12345', 'snippet': {'title': 'Demo'}, 'status': {'privacyStatus': 'public'}, 'statistics': {'viewCount': '1250', 'likeCount': '88', 'commentCount': '12'}}]})

        class FakeThumbs:
            def set(self, **kw):
                return FakeExec({'items': []})

        class FakeCaps:
            def insert(self, **kw):
                return FakeExec({'id': 'cap1'})

        class FakeService:
            def videos(self):
                return FakeVideos()

            def thumbnails(self):
                return FakeThumbs()

            def captions(self):
                return FakeCaps()

        fake_mp4 = Path(s.DATA) / 'media' / 'tmp.mp4'
        fake_mp4.parent.mkdir(parents=True, exist_ok=True)
        fake_mp4.write_bytes(b'fake')
        fake_png = fake_mp4.with_suffix('.png')
        fake_png.write_bytes(b'png')
        fake_srt = fake_mp4.with_suffix('.srt')
        fake_srt.write_text('1\n00:00:00,000 --> 00:00:02,000\nHalo\n\n', encoding='utf-8')

        up = youtube_api.upload_video(
            s.DATA,
            fake_mp4,
            {'title': 'Judul Uji', 'description': 'Desc', 'hashtags': '#Shorts', 'tags': 'it,tips', 'privacy': 'private'},
            cover_path=fake_png,
            srt_path=fake_srt,
            service=FakeService(),
        )
        self.assertEqual(up['url'], 'https://www.youtube.com/shorts/AbCdEf12345')
        self.assertEqual(up['warnings'], [])

        # Sync stats via server action
        with s.conn() as c:
            c.execute("UPDATE work SET stage='ready' WHERE id=1")
        past = (dt.datetime.now() - dt.timedelta(days=1)).isoformat(timespec='minutes')
        _act('publish', channel='YouTube Shorts', url=up['url'], published_at=past)
        pub_id = s.get_state()['publications'][0]['id']
        with patch.object(youtube_api, 'fetch_video_stats', return_value={'video_id': 'AbCdEf12345', 'views': 1250, 'likes': 88, 'comments': 12}):
            _act('youtube_sync_stats', publication_id=pub_id)
        metrics = {m['metric']: m['value'] for m in s.get_state()['metrics']}
        self.assertEqual(metrics['tayangan'], 1250)
        self.assertEqual(metrics['suka'], 88)
        self.assertEqual(metrics['komentar'], 12)

    def test_http_range_and_path_traversal_protection(self):
        _act('approve')
        _act('render')
        httpd = ThreadingHTTPServer(('127.0.0.1', 0), s.Handler)
        port = httpd.server_address[1]
        old_host = s.HOST
        s.HOST = f'127.0.0.1:{port}'
        th = threading.Thread(target=httpd.serve_forever, daemon=True)
        th.start()
        try:
            req = urllib.request.Request(f'http://127.0.0.1:{port}/media/IT-001-v1.mp4', headers={'Range': 'bytes=0-15'})
            with urllib.request.urlopen(req, timeout=5) as resp:
                self.assertEqual(resp.status, 206)
                self.assertEqual(len(resp.read()), 16)
                self.assertIn('bytes 0-15/', resp.headers.get('Content-Range', ''))

            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(f'http://127.0.0.1:{port}/media/..%2Fstudio.sqlite', timeout=5)
            self.assertEqual(ctx.exception.code, 404)

            with urllib.request.urlopen(f'http://127.0.0.1:{port}/dashboard.js', timeout=5) as resp:
                self.assertEqual(resp.status, 200)
            with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/prompts', timeout=5) as resp:
                data = json.loads(resp.read())
                self.assertIn('script', data)
        finally:
            s.HOST = old_host
            httpd.shutdown()
            httpd.server_close()

    def test_backup_creates_valid_sqlite_copy(self):
        res = _act('create_backup')
        backup_db = Path(s.DATA) / 'Cadangan' / res['backup'] / 'studio.sqlite'
        self.assertTrue(backup_db.is_file())
        c = sqlite3.connect(backup_db)
        cnt = c.execute('SELECT COUNT(*) FROM work').fetchone()[0]
        c.close()
        self.assertEqual(cnt, 1)


if __name__ == '__main__':
    unittest.main()
