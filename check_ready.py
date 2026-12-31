"""Read-only startup checks for the local studio."""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
issues = []

if sys.version_info < (3, 10):
    issues.append('Python 3.10 atau lebih baru diperlukan.')
try:
    from PIL import Image  # noqa: F401
except ImportError:
    issues.append('Pillow belum terpasang.')
try:
    import imageio_ffmpeg
except ImportError:
    if not shutil.which('ffmpeg'):
        issues.append('FFmpeg atau imageio-ffmpeg belum tersedia.')
else:
    try:
        imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        if not shutil.which('ffmpeg'):
            issues.append('Binary FFmpeg belum tersedia.')
for name in ('server.py', 'office.html', 'dashboard.html', 'dashboard.css', 'dashboard.js', 'planning.js', 'distribution.js'):
    if not (ROOT / name).is_file():
        issues.append('Berkas hilang: ' + name)

print('Sin Studio 21')
if issues:
    for issue in issues:
        print('PERLU DIPERBAIKI:', issue)
    sys.exit(1)

print('Studio lokal siap dijalankan.')

# Optional v2 capabilities (non-blocking)
try:
    import edge_tts  # noqa: F401
    print('Suara AI (edge-tts): siap')
except ImportError:
    print('Suara AI (edge-tts): belum terpasang (unggah rekaman sendiri tetap tersedia).')

try:
    import mutagen  # noqa: F401
    print('Pembaca durasi audio (mutagen): siap')
except ImportError:
    print('Pembaca durasi audio (mutagen): memakai fallback FFmpeg.')

try:
    import googleapiclient.discovery  # noqa: F401
    import google_auth_oauthlib.flow  # noqa: F401
    print('YouTube Data API SDK: siap')
except ImportError:
    print('YouTube Data API SDK: belum terpasang (unggah manual tetap tersedia).')

if shutil.which('node'):
    version = subprocess.run(['node', '--version'], capture_output=True, text=True, timeout=5)
    print('Node.js:', version.stdout.strip() if version.returncode == 0 else 'tidak dapat dibaca')
else:
    print('Agent Office 3D memerlukan Node.js 20 atau lebih baru.')

if (ROOT / 'agents_office_app' / 'package.json').is_file():
    print('Agent Office: terpasang')
else:
    print('Agent Office: jalankan Mulai Kantor Virtual.cmd untuk memasang.')
