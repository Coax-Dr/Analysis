#!/usr/bin/env python3
"""30秒样片渲染：SRT + 配音 → 1080x1920 竖屏图文视频。
依赖：Pillow、ffmpeg（imageio-ffmpeg 自带）。
用法：python render_sample.py
输入：Audio\\2026-12-12_华为终端预警\\{字幕.srt, 配音_成品.mp3}
输出：Video\\2026-12-12_华为终端预警\\样片_30秒.mp4
"""
import os, re, subprocess, sys, pathlib
from PIL import Image, ImageDraw, ImageFont

AUDIO_DIR = pathlib.Path(r"D:\Model\Analysis\Audio\2026-12-12_华为终端预警")
OUT_DIR = pathlib.Path(r"D:\Model\Analysis\Video\2026-12-12_华为终端预警")
SRT = AUDIO_DIR / "字幕.srt"
AUDIO = AUDIO_DIR / "配音_成品.mp3"
OUT = OUT_DIR / "样片_30秒.mp4"
FFMPEG = os.path.join(os.environ["TEMP"], "fflib", "imageio_ffmpeg", "binaries", "ffmpeg-win-x86_64-v9.0.2.exe")

W, H = 1080, 1920
FPS = 25
DUR = 30.0
BOLD = "C:/Windows/Fonts/msyhbd.ttc"
REG = "C:/Windows/Fonts/msyh.ttc"

BG_TOP = (11, 15, 20)
BG_BOT = (17, 24, 39)
WHITE = (240, 243, 247)
MUTED = (139, 152, 168)
ACCENT = (255, 200, 87)
LINE = (42, 51, 64)

KEYWORDS = ["暂时困难", "一亿台", "万亿", "时间点", "提前一年", "摔跤", "正在往上冲"]


def parse_srt(p):
    txt = p.read_text(encoding="utf-8")
    cues = []
    for block in txt.strip().split("\n\n"):
        lines = block.split("\n")
        if len(lines) < 3:
            continue
        m = re.search(r"(\d+):(\d+):(\d+),(\d+) --> (\d+):(\d+):(\d+),(\d+)", lines[1])
        if not m:
            continue
        a = int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]) + int(m[4]) / 1000
        b = int(m[5]) * 3600 + int(m[6]) * 60 + int(m[7]) + int(m[8]) / 1000
        text = "".join(lines[2:]).strip()
        cues.append((a, b, text))
    return cues


def gradient():
    img = Image.new("RGB", (W, H), BG_TOP)
    d = ImageDraw.Draw(img)
    for y in range(H):
        k = y / H
        d.line([(0, y), (W, y)], fill=(
            int(BG_TOP[0] + (BG_BOT[0] - BG_TOP[0]) * k),
            int(BG_TOP[1] + (BG_BOT[1] - BG_TOP[1]) * k),
            int(BG_TOP[2] + (BG_BOT[2] - BG_TOP[2]) * k)))
    return img


def wrap_runs(text, font, maxw):
    parts = []
    i = 0
    while i < len(text):
        hit = None
        for kw in KEYWORDS:
            if text.startswith(kw, i):
                hit = kw
                break
        if hit:
            parts.append((hit, ACCENT))
            i += len(hit)
        else:
            parts.append((text[i], WHITE))
            i += 1
    lines, cur, curw = [], [], 0
    for tok, col in parts:
        w = font.getlength(tok)
        if curw + w > maxw and cur:
            lines.append(cur); cur = []; curw = 0
        cur.append((tok, col)); curw += w
    if cur:
        lines.append(cur)
    return lines


def main():
    cues = [c for c in parse_srt(SRT) if c[0] < DUR]
    print("cues:", len(cues))

    f_kicker = ImageFont.truetype(BOLD, 34)
    f_main = ImageFont.truetype(BOLD, 70)
    f_small = ImageFont.truetype(REG, 26)

    frames_dir = pathlib.Path(os.environ["TEMP"]) / "frames_sample"
    frames_dir.mkdir(exist_ok=True)
    for f in frames_dir.glob("*.png"):
        f.unlink()

    base = gradient()
    total = int(DUR * FPS)
    margins = 96
    maxw = W - margins * 2

    for n in range(total):
        t = n / FPS
        cur = None
        for c in cues:
            if c[0] <= t < c[1]:
                cur = c
                break
        img = base.copy()
        d = ImageDraw.Draw(img)

        d.text((margins, 120), "CASE C-002", font=f_small, fill=MUTED)
        d.text((W - margins, 120), "华为终端「明后年困难」", font=f_small, fill=MUTED, anchor="ra")
        d.line([(margins, 180), (W - margins, 180)], fill=LINE, width=2)
        d.text((margins, 240), "01 · 开场", font=f_kicker, fill=ACCENT)

        if cur:
            lines = wrap_runs(cur[2], f_main, maxw)
            lh = 96
            block_h = len(lines) * lh
            top = (H - block_h) // 2 - 80
            a = min(1.0, max(0.0, (t - cur[0]) / 0.18))
            slide = int((1 - a) * 26)
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            dl = ImageDraw.Draw(layer)
            y = top + slide
            for line in lines:
                x = margins
                for tok, col in line:
                    dl.text((x, y), tok, font=f_main, fill=col + (int(255 * a),))
                    x += f_main.getlength(tok)
                y += lh
            img = Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")
            d = ImageDraw.Draw(img)

        y = 1750
        d.line([(margins, y), (W - margins, y)], fill=LINE, width=6)
        p = t / DUR
        d.line([(margins, y), (margins + int((W - margins * 2) * p), y)], fill=ACCENT, width=6)
        d.text((margins, 1790), "配音：克隆音色 v02 ｜ 字幕：自动对齐", font=f_small, fill=MUTED)
        d.text((W - margins, 1790), "30s 样片", font=f_small, fill=MUTED, anchor="ra")

        img.save(frames_dir / f"f{n:04d}.png")

    print("frames:", total)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cmd = [FFMPEG, "-y", "-framerate", str(FPS), "-i", str(frames_dir / "f%04d.png"),
           "-i", str(AUDIO), "-t", str(DUR), "-c:v", "libx264", "-pix_fmt", "yuv420p",
           "-crf", "20", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(OUT)]
    subprocess.run(cmd, check=True)
    print("done:", OUT, OUT.stat().st_size)


if __name__ == "__main__":
    main()
