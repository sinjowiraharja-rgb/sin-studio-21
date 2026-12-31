"""Video rendering engine for Sin Studio 21 (1080x1920 vertical Shorts with audio & captions)."""
import base64
import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

SCENE_ROLE_LABELS = (
    "HOOK · PEMBUKA",
    "MASALAH",
    "BUKTI & DEMO 1",
    "BUKTI & DEMO 2",
    "HASIL & BATASAN",
    "LANGKAH BERIKUTNYA",
)

# Tropical Kantor editorial palettes: (bg, fg, accent, card_bg, tag_bg, tag_fg)
PALETTES = (
    ("#153328", "#fdfaf2", "#e8b84b", "#1e4637", "#e8b84b", "#153328"),
    ("#fdfaf2", "#153328", "#2a7a56", "#edf3e8", "#153328", "#fdfaf2"),
    ("#1e4637", "#fdfaf2", "#d96b3d", "#153328", "#d96b3d", "#fdfaf2"),
    ("#f3ede0", "#153328", "#c85a32", "#ffffff", "#c85a32", "#fdfaf2"),
    ("#122b22", "#fdfaf2", "#8ec983", "#1e4637", "#8ec983", "#122b22"),
    ("#2a7a56", "#fdfaf2", "#e8b84b", "#1a5239", "#e8b84b", "#153328"),
)


def ffmpeg():
    """Return path to system FFmpeg or bundled imageio-ffmpeg binary."""
    found = shutil.which("ffmpeg")
    if found:
        return found
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def available():
    """Return True if Pillow and FFmpeg are available."""
    try:
        from PIL import Image  # noqa: F401
        return bool(ffmpeg())
    except Exception:
        return False


def font(size, bold=True):
    """Pick a clean sans-serif TrueType font across Windows and Linux."""
    from PIL import ImageFont
    candidates = (
        ["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"]
        if bold
        else ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"]
    )
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def probe_media(path):
    """Inspect video/audio file metadata using ffmpeg -i stderr (no ffprobe required)."""
    p = Path(path)
    info = {
        "exists": p.is_file(),
        "size_bytes": p.stat().st_size if p.is_file() else 0,
        "duration": 0.0,
        "width": 0,
        "height": 0,
        "fps": 0.0,
        "video_codec": "",
        "audio_codec": "",
        "has_audio": False,
    }
    if not info["exists"]:
        return info
    try:
        proc = subprocess.run(
            [ffmpeg(), "-v", "info", "-nostdin", "-i", str(p)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=20,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        err = proc.stderr or ""
        m_dur = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", err)
        if m_dur:
            h, m, s = m_dur.groups()
            info["duration"] = round(int(h) * 3600 + int(m) * 60 + float(s), 2)
        m_vid = re.search(r"Video:\s*([a-zA-Z0-9_]+).*?(\d{2,5})x(\d{2,5})", err)
        if m_vid:
            info["video_codec"] = m_vid.group(1)
            info["width"] = int(m_vid.group(2))
            info["height"] = int(m_vid.group(3))
        m_fps = re.search(r"(\d+(?:\.\d+)?)\s*fps", err)
        if m_fps:
            info["fps"] = float(m_fps.group(1))
        m_aud = re.search(r"Audio:\s*([a-zA-Z0-9_]+)", err)
        if m_aud:
            info["audio_codec"] = m_aud.group(1)
            info["has_audio"] = True
    except Exception:
        pass
    return info


def wrap_lines(draw, msg, max_width, max_height, start_size=64, min_size=26, line_spacing=1.28):
    """Wrap text into lines fitting within max_width and max_height."""
    text = " ".join(str(msg or "").split())
    if not text:
        return [""], font(start_size)
    for size in range(start_size, min_size - 1, -2):
        f = font(size)
        lines = [""]
        for word in text.split():
            trial = (lines[-1] + " " + word).strip()
            if draw.textlength(trial, font=f) <= max_width:
                lines[-1] = trial
            else:
                if lines[-1]:
                    lines.append("")
                if draw.textlength(word, font=f) <= max_width:
                    lines[-1] = word
                else:
                    for ch in word:
                        if draw.textlength(lines[-1] + ch, font=f) > max_width and lines[-1]:
                            lines.append("")
                        lines[-1] += ch
        if len(lines) * size * line_spacing <= max_height:
            return lines, f
    raise ValueError("Persingkat teks pada kartu video.")


def wrap(draw, msg, width):
    """Legacy wrapper retained for compatibility."""
    return wrap_lines(draw, msg, width, 575, start_size=73, min_size=24, line_spacing=1.32)


def split_caption_chunks(text, max_words=6):
    """Split a scene line into punchy 4-6 word caption beats for Shorts readability."""
    words = str(text or "").split()
    if len(words) <= max_words:
        return [" ".join(words)] if words else [""]
    chunks = []
    idx = 0
    while idx < len(words):
        remaining = len(words) - idx
        take = max_words
        if remaining == max_words + 1:
            take = max_words - 2
        elif remaining <= max_words:
            take = remaining
        chunks.append(" ".join(words[idx : idx + take]))
        idx += take
    return chunks


def _draw_motif(draw, box, scene_idx, fg, accent, card_bg):
    """Draw a clean editorial visual illustration inside the upper-middle frame."""
    x0, y0, x1, y1 = box
    w = x1 - x0
    h = y1 - y0
    cx = (x0 + x1) // 2
    cy = (y0 + y1) // 2
    draw.rounded_rectangle(box, radius=38, fill=card_bg, outline=accent, width=4)

    if scene_idx == 0:
        # Hook: layered bold concentric signal rings + spark triangle
        for r, width in ((220, 4), (165, 5), (112, 6)):
            draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=accent if r == 165 else fg, width=width)
        draw.ellipse((cx - 72, cy - 72, cx + 72, cy + 72), fill=accent)
        pts = [(cx - 18, cy - 30), (cx + 30, cy), (cx - 18, cy + 30)]
        draw.polygon(pts, fill=card_bg)
    elif scene_idx == 1:
        # Problem: asymmetric comparison bars
        bar_w = int(w * 0.14)
        base_y = y1 - int(h * 0.20)
        heights = [0.28, 0.56, 0.36, 0.64, 0.42]
        start_x = cx - int(bar_w * 2.8)
        for j, ratio in enumerate(heights):
            bx = start_x + j * int(bar_w * 1.15)
            bh = int(h * ratio)
            fill = accent if j == 3 else fg
            draw.rounded_rectangle((bx, base_y - bh, bx + bar_w, base_y), radius=14, fill=fill)
        draw.line((x0 + 90, base_y + 10, x1 - 90, base_y + 10), fill=fg, width=5)
    elif scene_idx in (2, 3):
        # Demo / Evidence cards side-by-side
        pad = 64
        gap = 36
        cw = (w - 2 * pad - gap) // 2
        cy0 = y0 + 96
        cy1 = y1 - 96
        left_fill = accent if scene_idx == 2 else card_bg
        right_fill = card_bg if scene_idx == 2 else accent
        draw.rounded_rectangle((x0 + pad, cy0, x0 + pad + cw, cy1), radius=26, fill=left_fill, outline=fg, width=5)
        draw.rounded_rectangle((x0 + pad + cw + gap, cy0, x1 - pad, cy1), radius=26, fill=right_fill, outline=fg, width=5)
        # Abstract lines representing data/comparison
        for side_x, color in ((x0 + pad + 34, card_bg if scene_idx == 2 else fg), (x0 + pad + cw + gap + 34, fg if scene_idx == 2 else card_bg)):
            line_count = 4 if side_x < cx else 2
            for k in range(line_count):
                ly = cy0 + 70 + k * 48
                lw = cw - 68 - (k % 2) * 34
                draw.rounded_rectangle((side_x, ly, side_x + lw, ly + 22), radius=10, fill=color)
        # Big label badges A / B
        draw.text((x0 + pad + cw // 2, cy1 - 56), "A", font=font(60), fill=card_bg if scene_idx == 2 else fg, anchor="mm")
        draw.text((x0 + pad + cw + gap + cw // 2, cy1 - 56), "B", font=font(60), fill=fg if scene_idx == 2 else card_bg, anchor="mm")
    elif scene_idx == 4:
        # Result: clean checkmark shield
        r = 150
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=accent)
        draw.line([(cx - 64, cy + 6), (cx - 16, cy + 56), (cx + 72, cy - 44)], fill=card_bg, width=22, joint="curve")
    else:
        # CTA: stacked arrow chevron badge
        for offset in (-52, 0, 52):
            draw.line(
                [(cx - 90, cy + offset - 34), (cx, cy + offset + 32), (cx + 90, cy + offset - 34)],
                fill=accent if offset == 52 else fg,
                width=18,
                joint="curve",
            )


def _draw_scene_image(base_img, draw, box, scene_image_path, accent, tag_bg, tag_fg):
    """Paste user-provided proof screenshot / image cleanly inside the rounded visual frame."""
    from PIL import Image, ImageOps
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    img = Image.open(scene_image_path).convert("RGB")
    fitted = ImageOps.fit(img, (w, h), method=Image.Resampling.LANCZOS)
    mask = Image.new("L", (w, h), 0)
    from PIL import ImageDraw
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w, h), radius=34, fill=255)
    base_img.paste(fitted, (x0, y0), mask)
    draw.rounded_rectangle(box, radius=34, outline=accent, width=6)
    # Small evidence pill inside top-left of screenshot
    pill = (x0 + 26, y0 + 26, x0 + 265, y0 + 78)
    draw.rounded_rectangle(pill, radius=20, fill=tag_bg)
    draw.text((x0 + 145, y0 + 52), "BUKTI / DEMO", font=font(24), fill=tag_fg, anchor="mm")


def render_frame(
    v,
    scene_idx,
    caption_chunk=None,
    chunk_idx=0,
    chunk_total=1,
    size=(1080, 1920),
    scene_image_path=None,
    burn_captions=True,
):
    """Render one vertical Shorts frame using Pillow (tropical editorial aesthetic)."""
    from PIL import Image, ImageDraw

    W, H = size
    sx = W / 1080.0
    sy = H / 1920.0
    bg, fg, accent, card_bg, tag_bg, tag_fg = PALETTES[scene_idx % len(PALETTES)]
    total = len(v["lines"])
    brand = str(v.get("brand", "Sin Studio 21"))[:26]
    series = str(v.get("series", "TIPS IT")).upper()[:22]

    im = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(im)

    # Subtle decorative tropical leaves / corner arcs for depth
    d.ellipse((int(-200 * sx), int(-220 * sy), int(340 * sx), int(280 * sy)), fill=card_bg)
    d.ellipse((int(W - 260 * sx), int(H - 310 * sy), int(W + 220 * sx), int(H + 170 * sy)), fill=card_bg)

    # Top header bar
    pad = int(76 * sx)
    d.rounded_rectangle((pad, int(102 * sy), pad + int(62 * sx), int(164 * sy)), radius=int(16 * sx), fill=accent)
    for j in range(3):
        lx = pad + int((16 + j * 14) * sx)
        d.line((lx, int(146 * sy) - int(j * 6 * sy), lx, int(122 * sy) + int(j * 2 * sy)), fill=tag_fg, width=max(3, int(7 * sx)))
    d.text((pad + int(82 * sx), int(133 * sy)), brand, font=font(max(18, int(34 * sx))), fill=fg, anchor="lm")
    d.text((W - pad, int(133 * sy)), f"{scene_idx + 1:02d} / {total:02d}", font=font(max(18, int(30 * sx))), fill=accent, anchor="rm")
    d.line((pad, int(196 * sy), W - pad, int(196 * sy)), fill=accent, width=max(2, int(3 * sx)))

    # Scene role badge
    role_label = SCENE_ROLE_LABELS[scene_idx] if scene_idx < len(SCENE_ROLE_LABELS) else f"ADEGAN {scene_idx + 1}"
    badge_text = f"{series}  ·  {role_label}"
    badge_font = font(max(16, int(25 * sx)))
    tw = d.textlength(badge_text, font=badge_font)
    badge_box = (pad, int(236 * sy), min(W - pad, int(pad + tw + 46 * sx)), int(294 * sy))
    d.rounded_rectangle(badge_box, radius=int(24 * sx), fill=tag_bg)
    d.text((pad + int(23 * sx), int(265 * sy)), badge_text, font=badge_font, fill=tag_fg, anchor="lm")

    # Visual area (upper-middle)
    visual_box = (pad, int(338 * sy), W - pad, int(1010 * sy))
    drawn_img = False
    if scene_image_path and Path(scene_image_path).is_file():
        try:
            _draw_scene_image(im, d, visual_box, scene_image_path, accent, tag_bg, tag_fg)
            drawn_img = True
        except Exception:
            drawn_img = False
    if not drawn_img:
        if W == 1080 and H == 1920:
            _draw_motif(d, visual_box, scene_idx, fg, accent, card_bg)
        else:
            # Render motif cleanly at canonical 1080x1920 crop ratio and resize for 720p
            tmp = Image.new("RGB", (1080, 1920), bg)
            td = ImageDraw.Draw(tmp)
            _draw_motif(td, (76, 338, 1004, 1010), scene_idx, fg, accent, card_bg)
            patch = tmp.crop((76, 338, 1004, 1010)).resize((visual_box[2] - visual_box[0], visual_box[3] - visual_box[1]), Image.Resampling.LANCZOS)
            im.paste(patch, (visual_box[0], visual_box[1]))

    # Caption / text area (Shorts safe zone: stays above bottom 22% UI)
    text_to_show = caption_chunk if caption_chunk is not None else v["lines"][scene_idx]
    if burn_captions:
        box_y0 = int(1078 * sy)
        box_y1 = int(1548 * sy)
        cap_bg = "#0f241c" if bg.startswith("#f") or bg.startswith("#e") else "#fdfaf2"
        cap_fg = "#fdfaf2" if cap_bg == "#0f241c" else "#153328"
        d.rounded_rectangle((pad, box_y0, W - pad, box_y1), radius=int(32 * sx), fill=cap_bg, outline=accent, width=max(2, int(4 * sx)))
        inner_pad = int(48 * sx)
        max_w = (W - 2 * pad) - 2 * inner_pad
        max_h = (box_y1 - box_y0) - int(72 * sy)
        lines, f = wrap_lines(
            d,
            text_to_show,
            max_w,
            max_h,
            start_size=max(28, int(74 * sx)),
            min_size=max(18, int(30 * sx)),
            line_spacing=1.28,
        )
        total_text_h = len(lines) * f.size * 1.28
        top = box_y0 + (box_y1 - box_y0 - total_text_h) / 2
        for j, line in enumerate(lines):
            d.text((W // 2, top + j * f.size * 1.28), line, font=f, anchor="mt", fill=cap_fg)
        if chunk_total > 1:
            dot_gap = int(20 * sx)
            start_dx = W // 2 - ((chunk_total - 1) * dot_gap) // 2
            dy = box_y1 - int(26 * sy)
            for k in range(chunk_total):
                r = int((7 if k == chunk_idx else 5) * sx)
                d.ellipse((start_dx + k * dot_gap - r, dy - r, start_dx + k * dot_gap + r, dy + r), fill=accent if k == chunk_idx else "#99aa9f")

    # Progress bar along bottom safe edge (above Shorts title overlay)
    bar_y = int(1622 * sy)
    bar_gap = int(12 * sx)
    usable_w = W - 2 * pad - bar_gap * (total - 1)
    seg_w = max(8, usable_w // total)
    for j in range(total):
        bx = pad + j * (seg_w + bar_gap)
        color = accent if j <= scene_idx else card_bg
        d.rounded_rectangle((bx, bar_y, bx + seg_w, bar_y + int(14 * sy)), radius=int(7 * sy), fill=color)

    d.text((W // 2, int(1668 * sy)), "Simpan & ikuti untuk tips IT praktis", font=font(max(14, int(24 * sx)), bold=False), fill=fg, anchor="mt")
    return im


def render_cover(v, size=(1080, 1920), scene_image_path=None):
    """Create a bold high-contrast thumbnail/cover PNG."""
    from PIL import Image, ImageDraw
    W, H = size
    sx = W / 1080.0
    sy = H / 1920.0
    bg, fg, accent, card_bg, tag_bg, tag_fg = "#153328", "#fdfaf2", "#e8b84b", "#1e4637", "#c85a32", "#fdfaf2"
    im = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(im)

    d.ellipse((int(-180 * sx), int(220 * sy), int(560 * sx), int(960 * sy)), fill=card_bg)
    d.ellipse((int(580 * sx), int(1120 * sy), int(1280 * sx), int(1820 * sy)), fill="#205540")

    pad = int(84 * sx)
    series = str(v.get("series", "TIPS IT INDONESIA")).upper()[:24]
    d.rounded_rectangle((pad, int(180 * sy), W - pad, int(268 * sy)), radius=int(44 * sx), fill=tag_bg)
    d.text((W // 2, int(224 * sy)), series, font=font(max(20, int(36 * sx))), fill=tag_fg, anchor="mm")

    if scene_image_path and Path(scene_image_path).is_file():
        try:
            _draw_scene_image(im, d, (pad, int(330 * sy), W - pad, int(860 * sy)), scene_image_path, accent, accent, bg)
            title_y0, title_y1 = int(910 * sy), int(1510 * sy)
        except Exception:
            title_y0, title_y1 = int(380 * sy), int(1380 * sy)
    else:
        title_y0, title_y1 = int(420 * sy), int(1360 * sy)

    title_text = str(v.get("title") or (v["lines"][0] if v.get("lines") else "Sin Studio 21")).strip()
    lines, f = wrap_lines(
        d,
        title_text,
        W - 2 * pad,
        title_y1 - title_y0,
        start_size=max(36, int(104 * sx)),
        min_size=max(26, int(44 * sx)),
        line_spacing=1.22,
    )
    th = len(lines) * f.size * 1.22
    top = title_y0 + (title_y1 - title_y0 - th) / 2
    for j, line in enumerate(lines):
        d.text((W // 2, top + j * f.size * 1.22), line, font=f, fill=fg, anchor="mt")

    # Bottom accent callout bar
    d.rounded_rectangle((pad, int(1560 * sy), W - pad, int(1690 * sy)), radius=int(28 * sx), fill=accent)
    d.text((W // 2, int(1625 * sy)), str(v.get("brand", "Sin Studio 21"))[:26], font=font(max(22, int(44 * sx))), fill=bg, anchor="mm")
    return im


def card(v, i):
    """Legacy-compatible single card generator (1080x1920 by default)."""
    res = v.get("resolution", "1080p")
    size = (720, 1280) if res == "720p" else (1080, 1920)
    return render_frame(v, i, size=size, burn_captions=bool(v.get("burn_captions", True)))


def srt_time(n):
    s, ms = divmod(max(0, round(n * 1000)), 1000)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def _build_silence_mp3(exe, out_path, seconds):
    subprocess.run(
        [
            exe, "-v", "error", "-y", "-nostdin",
            "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
            "-t", f"{max(0.1, seconds):.3f}",
            "-c:a", "libmp3lame", "-q:a", "5",
            str(out_path),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
        timeout=30,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def _concat_scene_audio(exe, wd, voice_files, pad_sec=0.25):
    """Concatenate per-scene MP3s with short natural pauses into a single WAV track."""
    # Convert each clip to uniform PCM WAV + trailing silence so concat never glitches
    wav_parts = []
    durations = []
    for i, (mp3_path, raw_dur) in enumerate(voice_files):
        dur = max(1.8, float(raw_dur) + pad_sec)
        durations.append(dur)
        wav_out = wd / f"voice_{i}.wav"
        subprocess.run(
            [
                exe, "-v", "error", "-y", "-nostdin",
                "-i", str(mp3_path),
                "-af", f"apad=pad_dur={pad_sec:.3f},atrim=0:{dur:.3f},asetpts=PTS-STARTPTS",
                "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le",
                str(wav_out),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
            timeout=60,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        wav_parts.append(wav_out)
    list_file = wd / "audio_list.txt"
    list_file.write_text(
        "\n".join(f"file {p.name}" for p in wav_parts) + "\n",
        encoding="ascii",
    )
    merged = wd / "voice_merged.wav"
    subprocess.run(
        [exe, "-v", "error", "-y", "-nostdin", "-f", "concat", "-safe", "1", "-i", str(list_file), "-c", "copy", str(merged)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
        timeout=60,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return merged, durations


def render(v, path, audio="", progress_cb=None):
    """Render vertical MP4 + cover PNG + 6-cue SRT synced to actual voiceover duration.

    Supports:
      - v['voice_files']: list of (mp3_path, duration_sec) per scene
      - v['audio_path']: single user-uploaded MP3/WAV path
      - audio: legacy base64-encoded MP3 string
      - fallback: silent AAC track so MP4 always contains valid audio
      - v['bgm_path']: optional looping background music with gentle volume & fade-out
      - v['scene_images']: dict mapping 'S1'..'S6' -> local image path
      - v['burn_captions']: bool (default True)
      - v['motion']: bool (default False; subtle zoom when True)
      - v['resolution']: '1080p' (default) or '720p'
    """
    exe = ffmpeg()
    lines = list(v["lines"])
    count = len(lines)
    if not 3 <= count <= 8:
        raise ValueError("Jumlah adegan harus 3 sampai 8.")
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    size = (720, 1280) if v.get("resolution") == "720p" else (1080, 1920)
    burn_captions = bool(v.get("burn_captions", True))
    use_motion = bool(v.get("motion", False))
    fps = 30 if use_motion else 24
    scene_images = v.get("scene_images") or {}
    bgm_path = Path(v["bgm_path"]) if v.get("bgm_path") and Path(v["bgm_path"]).is_file() else None
    bgm_volume = max(0.03, min(0.45, float(v.get("bgm_volume", 0.14) or 0.14)))

    if progress_cb:
        progress_cb(35, "Menyiapkan audio & durasi adegan…")

    with tempfile.TemporaryDirectory() as tmp:
        wd = Path(tmp)
        voice_wav = None
        scene_durations = None

        if v.get("voice_files"):
            voice_wav, scene_durations = _concat_scene_audio(exe, wd, v["voice_files"])
        elif v.get("audio_path") and Path(v["audio_path"]).is_file():
            import tts
            measured = tts.probe_audio_duration(v["audio_path"])
            if measured <= 0:
                raise ValueError("Durasi file audio tidak bisa dibaca. Gunakan format MP3 atau WAV standar.")
            voice_wav = Path(v["audio_path"])
            weights = [max(4, len(t.split())) for t in lines]
            total_w = sum(weights)
            scene_durations = [measured * w / total_w for w in weights]
        elif audio:
            narasi = wd / "narasi.bin"
            narasi.write_bytes(base64.b64decode(audio, validate=True))
            import tts
            measured = tts.probe_audio_duration(narasi)
            duration = measured if measured > 0 else float(v.get("seconds", 28))
            voice_wav = narasi
            weights = [max(4, len(t.split())) for t in lines]
            total_w = sum(weights)
            scene_durations = [duration * w / total_w for w in weights]
        else:
            total_words = sum(max(4, len(t.split())) for t in lines)
            duration = float(v["seconds"]) if v.get("seconds") else max(18.0, min(60.0, total_words / 2.6))
            weights = [max(4, len(t.split())) for t in lines]
            total_w = sum(weights)
            scene_durations = [duration * w / total_w for w in weights]

        # Snap scene boundaries to frame grid
        points = [0.0]
        for dur in scene_durations:
            points.append(round((points[-1] + max(1.0, dur)) * fps) / fps)
        total_duration = points[-1]

        if progress_cb:
            progress_cb(50, "Menggambar bingkai video & takarir…")

        srt_text = ""
        concat_lines = ["ffconcat version 1.0"]
        frame_idx = 0
        last_frame_name = ""

        for i in range(count):
            scene_dur = points[i + 1] - points[i]
            srt_text += f"{i + 1}\n{srt_time(points[i])} --> {srt_time(points[i + 1])}\n{lines[i]}\n\n"
            img_path = scene_images.get(f"S{i + 1}")
            chunks = split_caption_chunks(lines[i], max_words=6) if burn_captions else [lines[i]]
            chunk_weights = [max(1, len(c.split())) for c in chunks]
            cw_sum = sum(chunk_weights)
            for ci, chunk in enumerate(chunks):
                c_dur = scene_dur * chunk_weights[ci] / cw_sum
                fname = f"f_{frame_idx:03d}.png"
                render_frame(
                    v,
                    i,
                    caption_chunk=chunk,
                    chunk_idx=ci,
                    chunk_total=len(chunks),
                    size=size,
                    scene_image_path=img_path,
                    burn_captions=burn_captions,
                ).save(wd / fname)
                concat_lines.extend([f"file {fname}", f"duration {c_dur:.4f}"])
                last_frame_name = fname
                frame_idx += 1

        concat_lines.append(f"file {last_frame_name}")
        (wd / "list.txt").write_text("\n".join(concat_lines) + "\n", encoding="ascii")

        # Dedicated cover thumbnail PNG
        cover_img = scene_images.get("S1")
        cover_path = wd / "cover.png"
        render_cover(v, size=size, scene_image_path=cover_img).save(cover_path)

        if progress_cb:
            progress_cb(72, "Merakit video MP4 (H.264 + AAC)…")

        args = [exe, "-v", "error", "-y", "-nostdin", "-f", "concat", "-safe", "1", "-i", "list.txt"]
        if voice_wav is not None:
            args += ["-i", str(voice_wav)]
        else:
            args += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]

        if bgm_path is not None:
            args += ["-stream_loop", "-1", "-i", str(bgm_path)]

        # Subtle Ken Burns scale pulse or crisp static scaling
        if use_motion:
            # Fast smooth subtle zoom via scale+crop driven by frame time (much faster than zoompan on 1080p)
            vf = (
                f"fps={fps},format=yuv420p,"
                f"scale=w='iw*(1+0.025*(0.5-0.5*cos(2*PI*t/6)))':h=-2:eval=frame,"
                f"crop={size[0]}:{size[1]}"
            )
        else:
            vf = f"fps={fps},format=yuv420p"

        fade_start = max(0.0, total_duration - 1.5)
        if bgm_path is not None:
            fc = (
                f"[1:a]aresample=44100,aformat=channel_layouts=stereo,apad[vo];"
                f"[2:a]aresample=44100,aformat=channel_layouts=stereo,"
                f"volume={bgm_volume:.3f},afade=t=out:st={fade_start:.2f}:d=1.5[bg];"
                f"[vo][bg]amix=inputs=2:duration=first:dropout_transition=2,alimiter=limit=0.95[aout]"
            )
            args += ["-filter_complex", fc, "-map", "0:v:0", "-map", "[aout]"]
        else:
            args += ["-map", "0:v:0", "-map", "1:a:0", "-af", "aresample=44100,aformat=channel_layouts=stereo,apad"]

        args += [
            "-vf", vf,
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "20" if use_motion else "22",
            "-threads", "3",
            "-c:a", "aac",
            "-b:a", "160k",
            "-movflags", "+faststart",
            "-t", f"{total_duration:.3f}",
            "hasil.mp4",
        ]

        result = subprocess.run(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=wd,
            timeout=240,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if result.returncode:
            detail = (result.stderr or b"").decode("utf-8", errors="ignore").strip()[-300:]
            raise ValueError(
                "Gagal merakit video. Periksa format file audio/BGM/gambar dan pemasangan FFmpeg. "
                + (f"Detail: {detail}" if detail else "")
            )

        shutil.copyfile(cover_path, out_path.with_suffix(".png"))
        out_path.with_suffix(".srt").write_text(srt_text, encoding="utf-8")
        shutil.copyfile(wd / "hasil.mp4", out_path)

    if progress_cb:
        progress_cb(95, "Memeriksa hasil video…")
    return probe_media(out_path)
