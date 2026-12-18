"""Original graphics, optional offline speech, timed subtitles and media QA."""
import hashlib
from functools import lru_cache
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import wave

from imageio_ffmpeg import get_ffmpeg_exe
from PIL import Image, ImageDraw, ImageFont
from pythainlp.tokenize import word_tokenize
from thai_text import ThaiFont

ROOT = Path(__file__).resolve().parent
FONT = ROOT / "assets" / "NotoSansThai.ttf"
W, H, FPS = 1080, 1920, 30
PALETTES = [("#0e1d28", "#193743", "#84f1ce"), ("#23172e", "#423056", "#f8baf1"),
            ("#1d2140", "#343f64", "#c0d0ff"), ("#302219", "#513b2d", "#ffcf8f")]


def ffmpeg():
    return get_ffmpeg_exe()


def run(args, cwd, timeout=120):
    return subprocess.run(
        [str(x) for x in args], cwd=cwd, check=True, capture_output=True,
        timeout=timeout, encoding="utf-8", errors="replace",
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def ff(args, folder, timeout=120):
    return run([ffmpeg(), "-nostdin", "-hide_banner", "-y", *args], folder, timeout)


@lru_cache(maxsize=32)
def font(size, weight):
    f = ImageFont.truetype(str(FONT), size, layout_engine=ImageFont.Layout.BASIC)
    f.set_variation_by_axes([weight, 100])
    return f


@lru_cache(maxsize=48)
def thai_font(size, weight):
    return ThaiFont(FONT, size, weight)


def fit(text, width, max_lines, size, weight):
    tokens = word_tokenize(text, engine="newmm", keep_whitespace=True)
    for pt in range(size, 15, -3):
        f = thai_font(pt, weight)
        lines, line = [], ""
        for token in tokens:
            if f.width(token) > width:
                break
            combined = (line + token).strip()
            if line.strip() and f.width(combined) > width:
                lines.append(line.strip())
                line = token.lstrip()
            else:
                line += token
        else:
            if line.strip():
                lines.append(line.strip())
            if len(lines) <= max_lines:
                return f, lines
    raise ValueError("ข้อความยาวเกินพื้นที่ภาพ")


def card(folder, title, scene, i, total):
    seed = hashlib.sha256(title.encode()).digest()[0]
    bg, panel, accent = PALETTES[(seed + i // 2) % len(PALETTES)]
    image = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(image)
    white = "#f5faf8"
    d.rounded_rectangle((72, 170, 1008, 1740), radius=54, outline=panel, width=4)
    d.text((124, 222), "A I   /   R E E L S", font=font(30, 650), fill=accent)
    d.text((949, 224), f"{i:02d} / {total:02d}", font=font(29, 600), fill=accent, anchor="ra")
    d.line((124, 304, 955, 304), fill=panel, width=3)
    f, lines = fit(title, 824, 3, 82, 750)
    for j, line in enumerate(lines):
        f.draw(image, (124, 362 + j * round(f.size * 1.44)), line, white)
    # All art is made from geometric primitives. No stock media or music.
    cx, cy = 540, 1020
    for j in range(6):
        a = (j * 60 + i * 18 + seed) * math.pi / 180
        x, y = cx + 192 * math.cos(a), cy + 152 * math.sin(a)
        d.line((cx, cy, x, y), fill=panel, width=9)
        d.ellipse((x-19, y-19, x+19, y+19), fill=accent if j < i else panel)
    d.rounded_rectangle((445, 925, 635, 1115), radius=48, fill=panel, outline=accent, width=4)
    d.text((cx, cy), f"{i:02d}", font=font(69, 780), fill=accent, anchor="mm")
    d.rounded_rectangle((110, 1260, 970, 1628), radius=36, fill=panel)
    f, lines = fit(scene["heading"], 740, 1, 45, 760)
    f.draw(image, (160, 1300), lines[0], accent)
    f, lines = fit(scene["line"], 740, 3, 52, 620)
    for j, line in enumerate(lines):
        f.draw(image, (160, 1390 + j * 67), line, white)
    for j in range(total):
        x = 124 + j * 141
        d.rounded_rectangle((x, 1686, x + 122, 1694), radius=4, fill=accent if j < i else panel)
    image.save(folder / f"scene{i}.png")


def voice_exe(settings):
    if settings.get("ESPEAK_EXE"):
        p = Path(settings["ESPEAK_EXE"]).expanduser()
        return str(p) if p.is_absolute() and p.is_file() else None
    found = shutil.which("espeak-ng")
    if found:
        return str(Path(found).resolve())
    for key in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)"):
        if os.getenv(key):
            p = Path(os.environ[key]) / "eSpeak NG" / "espeak-ng.exe"
            if p.is_file():
                return str(p)
    return None


def speech(folder, scenes, settings):
    default = [6 * FPS] * len(scenes)
    exe = voice_exe(settings)
    if not exe:
        return default, "ไม่มีเสียงพากย์: ยังไม่พบ eSpeak NG"
    lengths = []
    try:
        for i, scene in enumerate(scenes, 1):
            (folder / f"line{i}.txt").write_text(scene["line"], encoding="utf-8")
            run([exe, "-v", "th", "-b", "1", "-s", "175", "-f", f"line{i}.txt",
                 "-w", f"voice{i}.wav"], folder, timeout=15)
            with wave.open(str(folder / f"voice{i}.wav"), "rb") as wav:
                length = wav.getnframes() / wav.getframerate()
                if length < 0.4 or not any(wav.readframes(wav.getnframes())):
                    raise ValueError("Invalid speech")
                lengths.append(max(5 * FPS, math.ceil((length + 0.35) * FPS)))
        if not 30 * FPS <= sum(lengths) <= 45 * FPS:
            return default, "ไม่มีเสียงพากย์: เสียงที่อ่านยาวเกินเวลาเป้าหมาย"
    except (OSError, subprocess.SubprocessError, wave.Error, ValueError, EOFError):
        return default, "ไม่มีเสียงพากย์: eSpeak NG สร้างเสียงภาษาไทยไม่สำเร็จ"
    return lengths, None


def timestamp(frame):
    ms = round(frame * 1000 / FPS)
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"


def subtitles(scenes, lengths):
    frame, cues = 0, []
    for i, (scene, duration) in enumerate(zip(scenes, lengths, strict=True), 1):
        cues.append(f"{i}\n{timestamp(frame)} --> {timestamp(frame + duration)}\n{scene['line']}\n")
        frame += duration
    return "\n".join(cues)


def production_agent(folder, title, scenes, settings, progress):
    lengths, note = speech(folder, scenes, settings)
    voiced = note is None
    for i, (scene, frames) in enumerate(zip(scenes, lengths, strict=True), 1):
        card(folder, title, scene, i, len(scenes))
        progress(35 + i * 7, "ผลิตวิดีโอ", f"กำลังเรนเดอร์ฉาก {i}/{len(scenes)}")
        ff(["-loglevel", "error", "-loop", "1", "-framerate", str(FPS), "-i", f"scene{i}.png",
            "-frames:v", str(frames), "-c:v", "libx264", "-preset", "ultrafast",
            "-crf", "19", "-pix_fmt", "yuv420p", "-threads", "4", f"clip{i}.mp4"], folder)
    (folder / "video.txt").write_text("".join(f"file 'clip{i}.mp4'\n" for i in range(1, 7)), encoding="ascii")
    args = ["-loglevel", "error", "-f", "concat", "-safe", "1", "-i", "video.txt"]
    if voiced:
        for i in range(1, 7):
            args += ["-i", f"voice{i}.wav"]
        filters = ";".join(f"[{i}:a]aresample=48000,aformat=channel_layouts=mono,"
                           f"apad,atrim=duration={frames/FPS:.9f},asetpts=N/SR/TB[a{i}]"
                           for i, frames in enumerate(lengths, 1))
        filters += ";" + "".join(f"[a{i}]" for i in range(1, 7)) + "concat=n=6:v=0:a=1[a]"
        args += ["-filter_complex", filters, "-map", "0:v:0", "-map", "[a]", "-c:a", "aac", "-b:a", "96k"]
    else:
        args += ["-map", "0:v:0", "-an"]
    ff([*args, "-c:v", "copy", "-t", f"{sum(lengths)/FPS:.9f}", "-movflags", "+faststart", "reel.mp4"], folder)
    (folder / "reel.srt").write_text(subtitles(scenes, lengths), encoding="utf-8-sig")
    shutil.copyfile(folder / "scene1.png", folder / "poster.png")
    for i in range(1, 7):
        for name in (f"clip{i}.mp4", f"voice{i}.wav", f"line{i}.txt"):
            (folder / name).unlink(missing_ok=True)
    (folder / "video.txt").unlink()
    return lengths, note


def review_agent(folder, scenes, lengths, voiced):
    """Decode the output, check streams, duration, frame count and exact subtitle timing."""
    result = ff(["-xerror", "-i", "reel.mp4", "-progress", "pipe:1", "-f", "null", "-"], folder)
    meta = result.stderr
    duration = re.search(r"Duration: 00:00:(\d+\.\d+)", meta)
    dimensions = re.search(r"Stream #[^\n]+Video: h264[^\n]+1080x1920[^\n]+30 fps", meta)
    frames = re.findall(r"(?m)^frame=(\d+)", result.stdout)
    seconds = sum(lengths) / FPS
    if (not dimensions or not duration or not 30 <= seconds <= 45 or
            abs(float(duration.group(1)) - seconds) > 0.15 or not frames or
            int(frames[-1]) != sum(lengths) or
            bool(re.search(r"Stream #[^\n]+Audio: aac", meta)) != voiced or
            (folder / "reel.srt").read_text(encoding="utf-8-sig") != subtitles(scenes, lengths)):
        raise ValueError("วิดีโอหรือซับไม่ผ่านการตรวจสเปก")
    return round(seconds, 2)
