"""Video rendering engine for Sin Studio 21 (1080x1920 Studio Shorts with ambient glass visuals, audio & captions)."""
import base64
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

# Studio Malam palettes: (base_rgb, glow1_rgba, glow2_rgba, accent_rgb, accent2_rgb, fg_rgb, muted_rgb)
STUDIO_PALETTES = (
    ((7, 13, 24), (14, 165, 233, 95), (16, 185, 129, 75), (34, 211, 238), (16, 185, 129), (244, 248, 255), (148, 163, 184)),
    ((9, 14, 26), (244, 63, 94, 88), (59, 130, 246, 80), (251, 113, 133), (96, 165, 250), (244, 248, 255), (148, 163, 184)),
    ((7, 16, 22), (16, 185, 129, 98), (34, 211, 238, 72), (52, 211, 153), (34, 211, 238), (244, 248, 255), (148, 163, 184)),
    ((8, 14, 28), (59, 130, 246, 98), (245, 158, 11, 70), (96, 165, 250), (251, 191, 36), (244, 248, 255), (148, 163, 184)),
    ((6, 15, 21), (16, 185, 129, 105), (59, 130, 246, 68), (52, 211, 153), (251, 191, 36), (244, 248, 255), (148, 163, 184)),
    ((10, 15, 26), (245, 158, 11, 90), (14, 165, 233, 82), (251, 191, 36), (34, 211, 238), (244, 248, 255), (148, 163, 184)),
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
        ["segoeuib.ttf", "arialbd.ttf", "LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf"]
        if bold
        else ["segoeui.ttf", "arial.ttf", "LiberationSans-Regular.ttf", "DejaVuSans.ttf"]
    )
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def mono_font(size):
    """Pick a crisp monospace font for code/metric badges."""
    from PIL import ImageFont
    for name in ["consolab.ttf", "DejaVuSansMono-Bold.ttf", "LiberationMono-Bold.ttf"]:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return font(size, bold=True)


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


def _studio_backdrop(size, base_rgb, glow1_rgba, glow2_rgba):
    """Generate a smooth atmospheric dark-studio backdrop with Gaussian-blurred light pools."""
    from PIL import Image, ImageDraw, ImageFilter

    W, H = size
    sw, sh = max(120, W // 4), max(210, H // 4)
    img = Image.new("RGBA", (sw, sh), (*base_rgb, 255))
    d = ImageDraw.Draw(img)

    # Subtle vertical luminance falloff
    for y in range(sh):
        t = y / max(1, sh - 1)
        r = min(255, int(base_rgb[0] + 10 * (1 - abs(t - 0.35) * 1.4)))
        g = min(255, int(base_rgb[1] + 14 * (1 - abs(t - 0.35) * 1.4)))
        b = min(255, int(base_rgb[2] + 24 * (1 - abs(t - 0.35) * 1.4)))
        d.line([(0, y), (sw, y)], fill=(max(0, r), max(0, g), max(0, b), 255))

    # Two soft studio ambient glow pools
    blob = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    bd = ImageDraw.Draw(blob)
    bd.ellipse((int(-sw * 0.25), int(sh * 0.04), int(sw * 0.78), int(sh * 0.56)), fill=glow1_rgba)
    bd.ellipse((int(sw * 0.28), int(sh * 0.44), int(sw * 1.28), int(sh * 0.96)), fill=glow2_rgba)
    blob = blob.filter(ImageFilter.GaussianBlur(radius=32))
    img = Image.alpha_composite(img, blob)

    # Upscale smoothly to target resolution
    return img.resize((W, H), Image.Resampling.BILINEAR)


def _glass_panel(base_rgba, box, radius=32, fill_rgba=(15, 23, 42, 188), border_rgba=(148, 163, 184, 58), border_w=2, glow_rgba=None):
    """Composite a translucent glass panel with optional ambient edge shadow onto base_rgba."""
    from PIL import Image, ImageDraw, ImageFilter

    W, H = base_rgba.size
    x0, y0, x1, y1 = [int(v) for v in box]
    if glow_rgba is not None:
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        sd.rounded_rectangle((x0 + 6, y0 + 18, x1 + 6, y1 + 18), radius=radius, fill=glow_rgba)
        sh = sh.filter(ImageFilter.GaussianBlur(radius=22))
        base_rgba = Image.alpha_composite(base_rgba, sh)

    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.rounded_rectangle((x0, y0, x1, y1), radius=radius, fill=fill_rgba, outline=border_rgba, width=border_w)
    # Subtle top specular highlight edge
    od.line([(x0 + radius, y0 + 2), (x1 - radius, y0 + 2)], fill=(255, 255, 255, 48), width=2)
    return Image.alpha_composite(base_rgba, ov)


def _draw_studio_visual(base_rgba, box, scene_idx, accent, accent2, fg, muted):
    """Draw a sleek IT/editorial visual dashboard card tailored to each Shorts scene role."""
    from PIL import Image, ImageDraw, ImageFilter

    x0, y0, x1, y1 = [int(v) for v in box]
    w, h = x1 - x0, y1 - y0
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2

    base_rgba = _glass_panel(
        base_rgba,
        box,
        radius=36,
        fill_rgba=(13, 21, 37, 206),
        border_rgba=(*accent, 95),
        border_w=3,
        glow_rgba=(0, 0, 0, 120),
    )

    ov = Image.new("RGBA", base_rgba.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # Top macOS-style subtle window bar inside visual card
    bar_y = y0 + 54
    for k, col in enumerate(((244, 63, 94, 210), (245, 158, 11, 210), (16, 185, 129, 210))):
        dot_x = x0 + 44 + k * 28
        d.ellipse((dot_x - 7, bar_y - 7, dot_x + 7, bar_y + 7), fill=col)
    titles = ("LIVE SIGNAL", "DIAGNOSTIC CHART", "BENCHMARK · A", "BENCHMARK · B", "VERIFIED SUMMARY", "SAVE & FOLLOW")
    lbl = titles[scene_idx % len(titles)]
    d.text((x1 - 42, bar_y), lbl, font=mono_font(22), fill=(*muted, 210), anchor="rm")
    d.line([(x0 + 34, y0 + 88), (x1 - 34, y0 + 88)], fill=(148, 163, 184, 38), width=2)

    if scene_idx == 0:
        # Hook: luminous radar ring + audio waveform bars + play icon
        glow = Image.new("RGBA", base_rgba.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.ellipse((cx - 135, cy - 115, cx + 135, cy + 155), fill=(*accent, 92))
        glow = glow.filter(ImageFilter.GaussianBlur(radius=38))
        base_rgba = Image.alpha_composite(base_rgba, glow)

        for r, alpha, width in ((185, 42, 3), (140, 88, 3), (96, 190, 4)):
            d.ellipse((cx - r, cy + 20 - r, cx + r, cy + 20 + r), outline=(*accent, alpha), width=width)
        d.ellipse((cx - 72, cy - 52, cx + 72, cy + 92), fill=(*accent, 255))
        d.polygon([(cx - 16, cy - 12), (cx + 28, cy + 20), (cx - 16, cy + 52)], fill=(7, 13, 24, 255))

        # Flanking subtle waveform bars
        heights = [26, 48, 72, 40, 62, 34]
        for j, bh in enumerate(heights):
            lx = x0 + 70 + j * 24
            rx = x1 - 70 - j * 24
            d.rounded_rectangle((lx - 5, cy + 20 - bh, lx + 5, cy + 20 + bh), radius=5, fill=(*accent2, 165))
            d.rounded_rectangle((rx - 5, cy + 20 - bh, rx + 5, cy + 20 + bh), radius=5, fill=(*accent, 165))

    elif scene_idx == 1:
        # Problem: clean analytics bar chart with horizontal gridlines
        gx0, gx1 = x0 + 78, x1 - 78
        gy0, gy1 = y0 + 165, y1 - 110
        for step in range(4):
            yy = gy0 + int((gy1 - gy0) * step / 3)
            d.line([(gx0, yy), (gx1, yy)], fill=(148, 163, 184, 38), width=2)
        ratios = [0.34, 0.58, 0.42, 0.88, 0.52]
        n = len(ratios)
        slot_w = (gx1 - gx0) // n
        bw = int(slot_w * 0.58)
        for j, rat in enumerate(ratios):
            bx = gx0 + j * slot_w + (slot_w - bw) // 2
            bh = int((gy1 - gy0) * rat)
            col = (*accent, 245) if j == 3 else (*accent2, 135)
            d.rounded_rectangle((bx, gy1 - bh, bx + bw, gy1), radius=14, fill=col)
        # Peak dot pill
        px = gx0 + 3 * slot_w + slot_w // 2
        py = gy1 - int((gy1 - gy0) * 0.88) - 28
        d.rounded_rectangle((px - 52, py - 20, px + 52, py + 16), radius=18, fill=(*accent, 255))
        d.text((px, py - 2), "FOKUS", font=mono_font(20), fill=(12, 18, 30, 255), anchor="mm")

    elif scene_idx in (2, 3):
        # Demo / Evidence: crisp side-by-side comparison cards A vs B
        pad = 54
        gap = 34
        cw = (w - 2 * pad - gap) // 2
        cy0, cy1 = y0 + 138, y1 - 68
        active_left = scene_idx == 2

        for idx_c, (side_x, label, is_act) in enumerate((
            (x0 + pad, "A", active_left),
            (x0 + pad + cw + gap, "B", not active_left),
        )):
            fill = (18, 34, 52, 240) if is_act else (11, 18, 32, 180)
            bcol = (*accent, 220) if is_act else (148, 163, 184, 55)
            d.rounded_rectangle((side_x, cy0, side_x + cw, cy1), radius=26, fill=fill, outline=bcol, width=3 if is_act else 2)
            # Label badge
            pill_col = (*accent, 255) if is_act else (51, 65, 85, 220)
            pill_txt = (7, 13, 24, 255) if is_act else (*fg, 220)
            d.rounded_rectangle((side_x + 28, cy0 + 28, side_x + 114, cy0 + 82), radius=16, fill=pill_col)
            d.text((side_x + 71, cy0 + 55), f"DATA {label}", font=mono_font(20), fill=pill_txt, anchor="mm")
            # Visual data bars inside card
            bars = [0.85, 0.72, 0.92] if idx_c == 0 else [0.32, 0.18, 0.28]
            for k, ratio in enumerate(bars):
                ly = cy0 + 146 + k * 64
                max_bw = cw - 56
                d.rounded_rectangle((side_x + 28, ly, side_x + 28 + max_bw, ly + 24), radius=12, fill=(30, 41, 59, 200))
                fill_b = (*accent, 245) if is_act else (*accent2, 195)
                d.rounded_rectangle((side_x + 28, ly, side_x + 28 + int(max_bw * ratio), ly + 24), radius=12, fill=fill_b)
            # Status line
            d.text(
                (side_x + 28, cy1 - 46),
                "TERUJI" if is_act else "PEMBANDING",
                font=mono_font(20),
                fill=(*(accent if is_act else muted), 235),
                anchor="lm",
            )

    elif scene_idx == 4:
        # Result: radial glow checkmark shield + 3 crisp status chips
        glow = Image.new("RGBA", base_rgba.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.ellipse((cx - 140, y0 + 145, cx + 140, y0 + 425), fill=(*accent, 88))
        glow = glow.filter(ImageFilter.GaussianBlur(radius=38))
        base_rgba = Image.alpha_composite(base_rgba, glow)

        sh_cy = y0 + 285
        d.ellipse((cx - 102, sh_cy - 102, cx + 102, sh_cy + 102), fill=(*accent, 42), outline=(*accent, 220), width=5)
        d.ellipse((cx - 76, sh_cy - 76, cx + 76, sh_cy + 76), fill=(*accent, 255))
        d.line([(cx - 34, sh_cy + 4), (cx - 8, sh_cy + 30), (cx + 38, sh_cy - 24)], fill=(7, 13, 24, 255), width=14, joint="curve")

        # Horizontal metric pill bar below checkmark
        bar_w = int((w - 150) / 3) - 12
        for j, txt in enumerate(("BUKTI OK", "VERIFIKASI", "JUJUR")):
            bx = x0 + 75 + j * (bar_w + 18)
            by = y1 - 124
            d.rounded_rectangle((bx, by, bx + bar_w, by + 62), radius=20, fill=(22, 36, 54, 220), outline=(*accent2, 120), width=2)
            d.text((bx + bar_w // 2, by + 31), txt, font=mono_font(20), fill=(*fg, 235), anchor="mm")

    else:
        # CTA: bold luminous action emblem
        glow = Image.new("RGBA", base_rgba.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.ellipse((cx - 150, cy - 115, cx + 150, cy + 165), fill=(*accent, 85))
        glow = glow.filter(ImageFilter.GaussianBlur(radius=40))
        base_rgba = Image.alpha_composite(base_rgba, glow)

        for k, (dy, alpha) in enumerate(((-64, 110), (-8, 175), (48, 255))):
            d.line(
                [(cx - 94, cy + dy - 26), (cx, cy + dy + 34), (cx + 94, cy + dy - 26)],
                fill=(*(accent if k == 2 else fg), alpha),
                width=14,
                joint="curve",
            )
        d.rounded_rectangle((cx - 170, y1 - 122, cx + 170, y1 - 56), radius=33, fill=(*accent, 255))
        d.text((cx, y1 - 89), "SIMPAN TIPS INI", font=font(28), fill=(8, 14, 24, 255), anchor="mm")

    return Image.alpha_composite(base_rgba, ov)


def _draw_scene_image(base_rgba, box, scene_image_path, accent):
    """Frame a user-provided proof screenshot inside a sleek glass bezel with drop shadow."""
    from PIL import Image, ImageDraw, ImageOps

    base_rgba = _glass_panel(
        base_rgba,
        box,
        radius=36,
        fill_rgba=(13, 21, 37, 220),
        border_rgba=(*accent, 145),
        border_w=4,
        glow_rgba=(0, 0, 0, 145),
    )
    x0, y0, x1, y1 = [int(v) for v in box]
    pad = 14
    ix0, iy0, ix1, iy1 = x0 + pad, y0 + pad, x1 - pad, y1 - pad
    iw, ih = ix1 - ix0, iy1 - iy0

    img = Image.open(scene_image_path).convert("RGBA")
    fitted = ImageOps.fit(img, (iw, ih), method=Image.Resampling.LANCZOS)
    mask = Image.new("L", (iw, ih), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, iw, ih), radius=24, fill=255)
    base_rgba.paste(fitted, (ix0, iy0), mask)

    ov = Image.new("RGBA", base_rgba.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.rounded_rectangle((ix0 + 22, iy0 + 22, ix0 + 240, iy0 + 74), radius=26, fill=(7, 13, 24, 215), outline=(*accent, 210), width=2)
    od.text((ix0 + 131, iy0 + 48), "BUKTI NYATA", font=mono_font(22), fill=(244, 248, 255, 255), anchor="mm")
    return Image.alpha_composite(base_rgba, ov)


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
    """Render one crisp 1080x1920 vertical Shorts frame in Studio Malam aesthetic."""
    from PIL import Image, ImageDraw

    W, H = size
    sx, sy = W / 1080.0, H / 1920.0
    base_rgb, glow1, glow2, accent, accent2, fg, muted = STUDIO_PALETTES[scene_idx % len(STUDIO_PALETTES)]
    total = len(v["lines"])
    brand = str(v.get("brand", "Sin Studio 21"))[:26]
    series = str(v.get("series", "TIPS IT")).upper()[:22]

    # Always compose at 1080x1920 for razor-sharp antialiasing & typography, resize only if 720p requested
    CW, CH = 1080, 1920
    canvas = _studio_backdrop((CW, CH), base_rgb, glow1, glow2)
    ov = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    pad = 72
    # Header brand badge
    d.rounded_rectangle((pad, 96, pad + 62, 158), radius=16, fill=(*accent, 255))
    d.text((pad + 31, 127), "S", font=font(36), fill=(7, 13, 24, 255), anchor="mm")
    d.text((pad + 80, 127), brand, font=font(34), fill=(*fg, 255), anchor="lm")

    # Right scene pill
    d.rounded_rectangle((CW - pad - 154, 100, CW - pad, 154), radius=27, fill=(15, 23, 42, 195), outline=(*accent, 140), width=2)
    d.text((CW - pad - 77, 127), f"{scene_idx + 1:02d} / {total:02d}", font=mono_font(26), fill=(*accent, 255), anchor="mm")

    # Scene role pill
    role_label = SCENE_ROLE_LABELS[scene_idx] if scene_idx < len(SCENE_ROLE_LABELS) else f"ADEGAN {scene_idx + 1}"
    badge_text = f"{series}  ·  {role_label}"
    bf = mono_font(24)
    tw = d.textlength(badge_text, font=bf)
    d.rounded_rectangle((pad, 210, min(CW - pad, int(pad + tw + 52)), 266), radius=28, fill=(*accent, 34), outline=(*accent, 185), width=2)
    d.text((pad + 26, 238), badge_text, font=bf, fill=(*accent, 255), anchor="lm")
    canvas = Image.alpha_composite(canvas, ov)

    # Upper-middle visual card
    visual_box = (pad, 314, CW - pad, 1018)
    drawn_img = False
    if scene_image_path and Path(scene_image_path).is_file():
        try:
            canvas = _draw_scene_image(canvas, visual_box, scene_image_path, accent)
            drawn_img = True
        except Exception:
            drawn_img = False
    if not drawn_img:
        canvas = _draw_studio_visual(canvas, visual_box, scene_idx, accent, accent2, fg, muted)

    # Frosted dark-glass Shorts caption capsule (stays safely above YouTube bottom UI)
    text_to_show = caption_chunk if caption_chunk is not None else v["lines"][scene_idx]
    if burn_captions:
        cap_box = (pad, 1094, CW - pad, 1528)
        canvas = _glass_panel(
            canvas,
            cap_box,
            radius=34,
            fill_rgba=(8, 14, 26, 214),
            border_rgba=(255, 255, 255, 52),
            border_w=2,
            glow_rgba=(0, 0, 0, 125),
        )
        cov = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
        cd = ImageDraw.Draw(cov)
        # Subtle top accent indicator line centered inside capsule
        cd.rounded_rectangle((CW // 2 - 44, 1120, CW // 2 + 44, 1128), radius=4, fill=(*accent, 230))
        max_w = (CW - 2 * pad) - 96
        max_h = (1528 - 1094) - 108
        lines, f = wrap_lines(cd, text_to_show, max_w, max_h, start_size=72, min_size=34, line_spacing=1.26)
        total_text_h = len(lines) * f.size * 1.26
        top = 1094 + (1528 - 1094 - total_text_h) / 2 - 2
        for j, line in enumerate(lines):
            cd.text(
                (CW // 2, top + j * f.size * 1.26),
                line,
                font=f,
                anchor="mt",
                fill=(248, 251, 255, 255),
                stroke_width=3,
                stroke_fill=(5, 9, 18, 230),
            )
        if chunk_total > 1:
            dot_gap = 22
            start_dx = CW // 2 - ((chunk_total - 1) * dot_gap) // 2
            dy = 1492
            for k in range(chunk_total):
                r = 8 if k == chunk_idx else 5
                cd.ellipse(
                    (start_dx + k * dot_gap - r, dy - r, start_dx + k * dot_gap + r, dy + r),
                    fill=(*accent, 255) if k == chunk_idx else (148, 163, 184, 110),
                )
        canvas = Image.alpha_composite(canvas, cov)

    # Bottom segmented progress indicator
    pov = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pov)
    bar_y = 1612
    bar_gap = 12
    usable_w = CW - 2 * pad - bar_gap * (total - 1)
    seg_w = max(8, usable_w // total)
    for j in range(total):
        bx = pad + j * (seg_w + bar_gap)
        col = (*accent, 245) if j <= scene_idx else (148, 163, 184, 52)
        pd.rounded_rectangle((bx, bar_y, bx + seg_w, bar_y + 12), radius=6, fill=col)
    pd.text((CW // 2, 1656), "Simpan & ikuti untuk tips IT berbasis bukti", font=font(24, bold=False), fill=(*muted, 230), anchor="mt")
    canvas = Image.alpha_composite(canvas, pov)

    out_rgb = canvas.convert("RGB")
    if (W, H) != (CW, CH):
        out_rgb = out_rgb.resize((W, H), Image.Resampling.LANCZOS)
    return out_rgb


def render_cover(v, size=(1080, 1920), scene_image_path=None):
    """Create a sleek high-contrast studio thumbnail/cover PNG."""
    from PIL import Image, ImageDraw, ImageFilter

    CW, CH = 1080, 1920
    canvas = _studio_backdrop((CW, CH), (7, 13, 24), (14, 165, 233, 120), (16, 185, 129, 98))
    accent = (34, 211, 238)
    accent2 = (16, 185, 129)
    pad = 84

    # Soft title backlight
    glow = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((120, 620, 960, 1340), fill=(59, 130, 246, 72))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=60))
    canvas = Image.alpha_composite(canvas, glow)

    ov = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # Series pill
    series = str(v.get("series", "TIPS IT INDONESIA")).upper()[:24]
    sf = mono_font(30)
    sw = d.textlength(series, font=sf)
    px0 = int((CW - sw) / 2 - 42)
    px1 = int((CW + sw) / 2 + 42)
    d.rounded_rectangle((px0, 210, px1, 286), radius=38, fill=(*accent, 38), outline=(*accent, 220), width=3)
    d.text((CW // 2, 248), series, font=sf, fill=(*accent, 255), anchor="mm")
    canvas = Image.alpha_composite(canvas, ov)

    if scene_image_path and Path(scene_image_path).is_file():
        try:
            canvas = _draw_scene_image(canvas, (pad, 344, CW - pad, 868), scene_image_path, accent)
            title_y0, title_y1 = 916, 1480
        except Exception:
            title_y0, title_y1 = 440, 1360
    else:
        title_y0, title_y1 = 440, 1360

    tov = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    td = ImageDraw.Draw(tov)
    title_text = str(v.get("title") or (v["lines"][0] if v.get("lines") else "Sin Studio 21")).strip()
    lines, f = wrap_lines(td, title_text, CW - 2 * pad, title_y1 - title_y0, start_size=104, min_size=46, line_spacing=1.2)
    th = len(lines) * f.size * 1.2
    top = title_y0 + (title_y1 - title_y0 - th) / 2
    for j, line in enumerate(lines):
        td.text(
            (CW // 2, top + j * f.size * 1.2),
            line,
            font=f,
            fill=(248, 251, 255, 255),
            anchor="mt",
            stroke_width=4,
            stroke_fill=(5, 9, 18, 220),
        )
    canvas = Image.alpha_composite(canvas, tov)

    # Bottom studio bar
    canvas = _glass_panel(
        canvas,
        (pad, 1546, CW - pad, 1676),
        radius=34,
        fill_rgba=(15, 23, 42, 220),
        border_rgba=(*accent2, 165),
        border_w=3,
    )
    bov = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bov)
    bd.text((CW // 2, 1611), str(v.get("brand", "Sin Studio 21"))[:26], font=font(42), fill=(244, 248, 255, 255), anchor="mm")
    canvas = Image.alpha_composite(canvas, bov)

    out_rgb = canvas.convert("RGB")
    if size != (CW, CH):
        out_rgb = out_rgb.resize(size, Image.Resampling.LANCZOS)
    return out_rgb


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


def _concat_scene_audio(exe, wd, voice_files, pad_sec=0.25):
    """Concatenate per-scene MP3s with short natural pauses into a single WAV track."""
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
    list_file.write_text("\n".join(f"file {p.name}" for p in wav_parts) + "\n", encoding="ascii")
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
    """Render vertical MP4 + cover PNG + 6-cue SRT synced to actual voiceover duration."""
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

        points = [0.0]
        for dur in scene_durations:
            points.append(round((points[-1] + max(1.0, dur)) * fps) / fps)
        total_duration = points[-1]

        if progress_cb:
            progress_cb(50, "Menggambar bingkai studio & takarir…")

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

        if use_motion:
            vf = (
                f"fps={fps},format=yuv420p,"
                f"scale=w='iw*(1+0.024*(0.5-0.5*cos(2*PI*t/6)))':h=-2:eval=frame,"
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
