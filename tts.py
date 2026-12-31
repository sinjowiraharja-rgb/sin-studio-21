"""Indonesian text-to-speech (edge-tts) and audio duration probing helpers."""
import asyncio
import hashlib
import re
import subprocess
from pathlib import Path

VOICES = {
    "id-ID-ArdiNeural": "Ardi (Pria Indonesia — Tegas & Jelas)",
    "id-ID-GadisNeural": "Gadis (Wanita Indonesia — Ramah & Jelas)",
}

ALLOWED_RATES = ("-20%", "-10%", "+0%", "+10%", "+20%")


def available():
    """Return True if edge-tts can be imported."""
    try:
        import edge_tts  # noqa: F401
        return True
    except ImportError:
        return False


def _probe_with_mutagen(path):
    try:
        from mutagen import File as MutagenFile
        audio = MutagenFile(str(path))
        if audio is not None and getattr(audio, "info", None) is not None:
            length = float(getattr(audio.info, "length", 0) or 0)
            if length > 0:
                return length
    except Exception:
        pass
    return 0.0


def _probe_with_ffmpeg(path):
    try:
        import media
        exe = media.ffmpeg()
        proc = subprocess.run(
            [exe, "-v", "info", "-nostdin", "-i", str(path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr or "")
        if match:
            h, m, s = match.groups()
            return int(h) * 3600 + int(m) * 60 + float(s)
    except Exception:
        pass
    return 0.0


def probe_audio_duration(path):
    """Measure audio file duration in seconds without relying on ffprobe."""
    p = Path(path)
    if not p.is_file():
        return 0.0
    duration = _probe_with_mutagen(p)
    if duration > 0:
        return duration
    return _probe_with_ffmpeg(p)


def normalize_voice(voice):
    return voice if voice in VOICES else "id-ID-ArdiNeural"


def normalize_rate(rate):
    value = str(rate or "+0%").strip()
    if value in ALLOWED_RATES:
        return value
    if re.fullmatch(r"[+-]\d{1,2}%", value):
        return value
    return "+0%"


async def _save_edge_tts(text, out_path, voice, rate):
    import edge_tts
    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await communicate.save(str(out_path))


def synthesize_text(text, out_path, voice="id-ID-ArdiNeural", rate="+0%", cache_dir=None):
    """Generate MP3 speech with edge-tts inside a fresh event loop.

    Uses SHA-256 caching when cache_dir is provided so unchanged scenes
    do not hit the network repeatedly.
    """
    clean_text = " ".join(str(text or "").split()).strip()
    if not clean_text:
        raise ValueError("Teks narasi kosong.")
    if not available():
        raise ValueError(
            "Paket edge-tts belum terpasang. Jalankan Siapkan Studio.cmd "
            "atau unggah rekaman suara MP3 Anda sendiri."
        )
    voice = normalize_voice(voice)
    rate = normalize_rate(rate)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    cache_file = None
    if cache_dir is not None:
        cdir = Path(cache_dir)
        cdir.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(f"{voice}|{rate}|{clean_text}".encode("utf-8")).hexdigest()[:24]
        cache_file = cdir / f"tts-{digest}.mp3"
        if cache_file.is_file() and cache_file.stat().st_size > 256:
            if out.resolve() != cache_file.resolve():
                out.write_bytes(cache_file.read_bytes())
            return cache_file if out.resolve() == cache_file.resolve() else out

    tmp_file = out.with_suffix(".tmp.mp3")
    try:
        asyncio.run(_save_edge_tts(clean_text, tmp_file, voice, rate))
        if not tmp_file.is_file() or tmp_file.stat().st_size < 128:
            raise RuntimeError("Berkas audio hasil TTS kosong.")
        tmp_file.replace(out)
        if cache_file is not None and out.resolve() != cache_file.resolve():
            cache_file.write_bytes(out.read_bytes())
        return out
    except Exception as exc:
        if tmp_file.exists():
            tmp_file.unlink(missing_ok=True)
        detail = str(exc).strip() or type(exc).__name__
        raise ValueError(
            f"Gagal membuat suara AI ({detail}). Pastikan laptop terhubung internet, "
            "atau pilih opsi 'Unggah rekaman sendiri' (MP3/WAV)."
        ) from exc


def generate_scene_voices(lines, cache_dir, voice="id-ID-ArdiNeural", rate="+0%", progress_cb=None):
    """Synthesize one MP3 per scene line and return list of (mp3_path, duration_sec)."""
    voice = normalize_voice(voice)
    rate = normalize_rate(rate)
    cdir = Path(cache_dir)
    cdir.mkdir(parents=True, exist_ok=True)
    results = []
    total = len(lines)
    for i, line in enumerate(lines):
        if progress_cb:
            progress_cb(i, total, f"Membuat suara AI adegan {i + 1} dari {total}…")
        digest = hashlib.sha256(f"{voice}|{rate}|{' '.join(line.split())}".encode("utf-8")).hexdigest()[:24]
        target = cdir / f"tts-{digest}.mp3"
        synthesize_text(line, target, voice=voice, rate=rate, cache_dir=cdir)
        dur = probe_audio_duration(target)
        if dur <= 0:
            dur = max(2.2, len(line.split()) / 2.5)
        results.append((target, dur))
    if progress_cb:
        progress_cb(total, total, "Suara AI selesai dibuat.")
    return results
