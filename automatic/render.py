"""1080x1920 MP4 render: Pillow frames (word-by-word subtitle highlight)
+ ffmpeg concat. Voiceover ho to uski duration, warna shabd-ginti se
andaaza + silent DEMO audio.
"""
import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .core import split_lines

W, H = 1080, 1920
# Roman Hindi ke liye Latin font, Devanagari ke liye alag font —
# ek font dono script cover nahi karta (tofu boxes aa jate hain).
LATIN_BOLD = ["/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
LATIN_REGULAR = ["/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
DEV_BOLD = ["/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"]
DEV_REGULAR = ["/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
               "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"]

# scene gradient palettes (top, bottom)
PALETTES = [
    ((18, 16, 64), (88, 28, 135)),
    ((64, 10, 10), (140, 30, 30)),
    ((8, 47, 73), (14, 116, 144)),
    ((20, 60, 30), (22, 101, 52)),
    ((60, 30, 5), (154, 84, 10)),
    ((30, 10, 60), (109, 40, 160)),
    ((10, 10, 30), (40, 40, 90)),
]


_FONT_CACHE = {}


def _font(size, bold=True, devanagari=False):
    key = (size, bold, devanagari)
    if key not in _FONT_CACHE:
        if devanagari:
            cands = DEV_BOLD if bold else DEV_REGULAR
        else:
            cands = LATIN_BOLD if bold else LATIN_REGULAR
        font = ImageFont.load_default()
        for path in cands:
            if Path(path).exists():
                font = ImageFont.truetype(path, size)
                break
        _FONT_CACHE[key] = font
    return _FONT_CACHE[key]


def _runs(text):
    """Text ko Devanagari / baaki runs mein todo."""
    runs, cur, cur_dev = [], "", None
    for ch in text:
        dev = "\u0900" <= ch <= "\u097f"
        if cur_dev is None or dev == cur_dev or ch == " ":
            cur += ch
            if ch != " ":
                cur_dev = dev
        else:
            runs.append((cur, bool(cur_dev)))
            cur, cur_dev = ch, dev
    if cur:
        runs.append((cur, bool(cur_dev)))
    return runs


def _text_width(text, size, bold=True):
    return sum(_font(size, bold, dev).getlength(run) for run, dev in _runs(text))


def _draw_text(draw, xy, text, size, fill, bold=True, stroke=0):
    x, y = xy
    for run, dev in _runs(text):
        font = _font(size, bold, dev)
        draw.text((x, y), run, font=font, fill=fill,
                  stroke_width=stroke, stroke_fill=(0, 0, 0))
        x += font.getlength(run)
    return x


def probe_duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "json", str(path)],
        capture_output=True, text=True, timeout=60)
    if out.returncode != 0:
        raise RuntimeError(f"ffprobe fail: {out.stderr.strip()[:300]}")
    return float(json.loads(out.stdout)["format"]["duration"])


def _gradient(top, bottom):
    img = Image.new("RGB", (W, H))
    draw = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        draw.line([(0, y), (W, y)],
                  fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    # halke gole (decoration)
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.ellipse([W - 420, -180, W + 180, 420], fill=(255, 255, 255, 28))
    od.ellipse([-260, H - 560, 340, H + 40], fill=(255, 255, 255, 20))
    return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")


def _wrap(text, size, max_width, bold=True):
    words = text.split()
    lines, cur = [], ""
    for word in words:
        trial = (cur + " " + word).strip()
        if _text_width(trial, size, bold) <= max_width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def _draw_centered(draw, lines, size, center_y, fill, line_gap=18, stroke=0,
                   bold=True):
    line_h = int(size * 1.35)
    total = line_h * len(lines) + line_gap * (len(lines) - 1)
    y = center_y - total // 2
    for line in lines:
        w = _text_width(line, size, bold)
        _draw_text(draw, ((W - w) / 2, y), line, size, fill, bold=bold,
                   stroke=stroke)
        y += line_h + line_gap
    return y


def _subtitle_frame(base, line_words, current_idx, progress, channel, topic,
                    scene_no, total_scenes, is_demo):
    img = base.copy()
    draw = ImageDraw.Draw(img, "RGBA")
    # top: channel + scene
    draw.rounded_rectangle([48, 56, W - 48, 150], radius=28, fill=(0, 0, 0, 110))
    _draw_text(draw, (80, 78), (channel or "AUTOMATIC")[:34], 44, (255, 213, 79))
    scene_label = f"Scene {scene_no}/{total_scenes}"
    sw = _text_width(scene_label, 38, bold=False)
    _draw_text(draw, (W - 80 - sw, 84), scene_label, 38, (255, 255, 255),
               bold=False)
    if is_demo:
        draw.rounded_rectangle([48, 176, 300, 246], radius=20, fill=(255, 111, 0, 235))
        _draw_text(draw, (76, 188), "DEMO", 44, (255, 255, 255))
    # topic
    topic_lines = _wrap(topic or "", 52, W - 160)[:2]
    _draw_centered(draw, topic_lines, 52, 360, (255, 255, 255), stroke=2)
    # badi scene line
    line_text = " ".join(line_words)
    big_size = 84
    big_lines = _wrap(line_text, big_size, W - 140)
    if len(big_lines) > 5:
        big_size = 68
        big_lines = _wrap(line_text, big_size, W - 140)
    _draw_centered(draw, big_lines, big_size, 900, (255, 255, 255),
                   line_gap=26, stroke=3)
    # word-by-word subtitle box (current shabd orange)
    wrapped = _wrap(line_text, 56, W - 200)
    box_h = max(150, len(wrapped) * 84 + 56)
    box_y = H - 300 - box_h
    draw.rounded_rectangle([48, box_y, W - 48, box_y + box_h], radius=32,
                           fill=(0, 0, 0, 165))
    # shabdon ko wrapped lines mein baant kar current highlight karo
    word_idx = 0
    y = box_y + 34
    for wl in wrapped:
        words = wl.split()
        widths = [_text_width(wd + " ", 56) for wd in words]
        x = (W - sum(widths)) / 2
        for wd, wd_w in zip(words, widths):
            color = (255, 145, 0) if word_idx == current_idx else (255, 255, 255)
            _draw_text(draw, (x, y), wd, 56, color, stroke=2)
            x += wd_w
            word_idx += 1
        y += 84
    # progress bar
    draw.rounded_rectangle([48, H - 110, W - 48, H - 78], radius=16,
                           fill=(255, 255, 255, 60))
    pw = int((W - 96) * max(0.0, min(1.0, progress)))
    if pw > 8:
        draw.rounded_rectangle([48, H - 110, 48 + pw, H - 78], radius=16,
                               fill=(255, 145, 0))
    return img


def render_video(script, topic, channel, out_path, audio_path=None,
                 is_demo=False):
    """MP4 render karo. Returns dict with path/duration/frames/audio mode."""
    lines = split_lines(script)
    if not lines:
        raise ValueError("Script khaali hai — render nahi ho sakta.")
    words_per_line = [line.split() for line in lines]
    total_words = sum(len(w) for w in words_per_line)
    if audio_path:
        duration = probe_duration(audio_path)
        audio_mode = "voiceover"
    else:
        duration = max(6.0, total_words / 2.4)
        audio_mode = "silent-demo"
        is_demo = True
    # har shabd ka samay uski lambai ke hisaab se
    weights = []
    for words in words_per_line:
        for wd in words:
            weights.append(0.6 + min(len(wd), 10) / 10.0)
    total_weight = sum(weights)

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmpdir = Path(tempfile.mkdtemp(prefix="automatic-render-",
                                    dir=str(out_path.parent)))
    try:
        bases = {}
        entries = []  # (image_path, seconds)
        elapsed_weight = 0.0
        frame_no = 0
        for scene_idx, words in enumerate(words_per_line):
            palette = PALETTES[scene_idx % len(PALETTES)]
            if palette not in bases:
                bases[palette] = _gradient(*palette)
            base = bases[palette]
            for wi, wd in enumerate(words):
                weight = weights[frame_no]
                secs = duration * weight / total_weight
                progress = (elapsed_weight + weight / 2) / total_weight
                img = _subtitle_frame(base, words, wi, progress, channel,
                                      topic, scene_idx + 1, len(lines), is_demo)
                img_path = tmpdir / f"f{frame_no:04d}.png"
                img.save(img_path, optimize=False)
                entries.append((img_path, secs))
                elapsed_weight += weight
                frame_no += 1
        concat_file = tmpdir / "concat.txt"
        with open(concat_file, "w", encoding="utf-8") as fh:
            for img_path, secs in entries:
                fh.write(f"file '{img_path}'\nduration {secs:.3f}\n")
            fh.write(f"file '{entries[-1][0]}'\n")
        cmd = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file)]
        if audio_path:
            cmd += ["-i", str(audio_path)]
        else:
            cmd += ["-f", "lavfi", "-i",
                    f"anullsrc=channel_layout=stereo:sample_rate=44100"]
        cmd += ["-map", "0:v", "-map", "1:a",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-pix_fmt", "yuv420p", "-r", "24",
                "-c:a", "aac", "-b:a", "128k",
                "-t", f"{duration:.3f}", "-movflags", "+faststart",
                str(out_path)]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        if proc.returncode != 0:
            raise RuntimeError("ffmpeg render fail: " + proc.stderr[-800:])
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
    return {"path": str(out_path), "duration": round(duration, 2),
            "frames": total_words, "audio_mode": audio_mode,
            "width": W, "height": H}
