#!/usr/bin/env python3
r"""v3：无情绪标签、单音色连续旁白，画面/字幕按新音轨重排。

画面内容不重新设计：
- 复用 render_full_luigi.py 的 S01–S36 场景与素材；
- 旧 SRT 的 138 条文本原样保留，只重新计算出现时间；
- 用旧画面时间轴逐句映射，保持相同的镜头顺序；
- 音频来自 v2 的单次连续原始旁白，仅按 8 章切分、加章节停顿和片尾，
  不做任何单句 atempo、不按章节换情绪、不再使用情绪/快气/笑声标签。
"""
import argparse
import json
import math
import pathlib
import shutil
import subprocess
import sys

from PIL import Image, ImageDraw

CASE = "2026-12-19_路易吉案判35年"
VID = pathlib.Path(r"D:\Model\Analysis\Video") / CASE
AUD = pathlib.Path(r"D:\Model\Analysis\Audio") / CASE
sys.path.insert(0, str(VID))
sys.path.insert(0, str(VID.parent.parent / "Audio" / "voice"))

import render_sample_1min as R  # noqa: E402
import render_full_luigi as V1  # noqa: E402

TIMELINE_PATH = AUD / "v3_natural/v3_timeline.json"
NEW_AUDIO = AUD / "v3_natural/配音_v3_自然.wav"
NEW_SRT = AUD / "v3_natural/字幕_v3.srt"
OUT = VID / "路易吉案判35年_完整版_v3_无标签自然.mp4"
TMP_FRAMES = VID / "render_full_tmp/v3_frames"

W, H = R.W, R.H
WHITE = R.WHITE
GOLD = R.GOLD
RED = R.RED
MUTED = R.MUTED

TL = json.loads(TIMELINE_PATH.read_text(encoding="utf-8"))
DUR = TL["duration"]
CHAPTERS = TL["chapters"]
PAUSES = TL["pauses"]
TAIL = TL["tail"]
CUES = TL["cues"]


def find_chapter(t):
    for ch in CHAPTERS:
        if ch["new_start"] <= t < ch["new_end"]:
            return ch
    return None


def map_new_to_old(t):
    """新时间 -> 旧场景时间：同一章节、同一条句子的相对进度映射。"""
    ch = find_chapter(t)
    if ch is None:
        return None
    ch_cues = [c for c in CUES if c["new_end"] > ch["new_start"] and c["new_start"] < ch["new_end"]]
    first = ch_cues[0]
    if t <= first["new_start"]:
        return ch["old_start"]
    prev_new_end = ch["new_start"]
    prev_old_end = ch["old_start"]
    for c in ch_cues:
        ns, ne = c["new_start"], c["new_end"]
        os_, oe = c["old_start"], c["old_end"]
        if t < ns:
            if ns > prev_new_end:
                r = (t - prev_new_end) / (ns - prev_new_end)
                return prev_old_end + r * (os_ - prev_old_end)
            return os_
        if t <= ne:
            if ne <= ns:
                return os_
            r = (t - ns) / (ne - ns)
            return os_ + r * (oe - os_)
        prev_new_end, prev_old_end = ne, oe
    return ch["old_end"]


def find_cue(t):
    for c in CUES:
        if c["new_start"] <= t < c["new_end"]:
            return c
    return None


def make_subs():
    cache = {}
    for c in CUES:
        panel = Image.new("RGBA", (W, 300), (0, 0, 0, 0))
        d = ImageDraw.Draw(panel)
        d.rounded_rectangle((22, 14, W - 22, 286), radius=26, fill=(5, 7, 10, 188))
        fnt = R.F_SUB if len(c["text"]) <= 34 else R.F_SUB_SM
        lines = R.wrap_text(c["text"], fnt, 940)
        lh = int(fnt.size * 1.36)
        total_h = len(lines) * lh
        y0 = 14 + (272 - total_h) // 2
        for i, line in enumerate(lines):
            d.text((W // 2, y0 + i * lh), line, font=fnt, fill=(250, 250, 248),
                   anchor="ma", stroke_width=3, stroke_fill=(0, 0, 0))
        cache[c["i"]] = panel
    return cache


def make_end():
    img = R.prepare_base()
    d = ImageDraw.Draw(img)
    total = f"{int(DUR // 60)}:{int(round(DUR % 60)):02d}"
    d.text((W // 2, 700), "判了 35 年", font=R.font(R.FONT_B, 110), fill=WHITE,
           anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0))
    d.text((W // 2, 870), "美国医保还没学会做人", font=R.font(R.FONT_B, 64), fill=GOLD,
           anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0))
    d.line([(280, 960), (800, 960)], fill=RED, width=5)
    d.text((W // 2, 1060),
           "素材来源：DOJ / AP / BBC / CBS / NBC / The Guardian / KFF / UHG / 澎湃·搜狐 / 腾讯 / 凤凰",
           font=R.font(R.FONT_R, 24), fill=MUTED, anchor="mm")
    d.text((W // 2, 1120), f"完整版 · {total}", font=R.font(R.FONT_R, 24), fill=MUTED, anchor="mm")
    return img


def compose(t, subs, end_img):
    # 尾板
    if t >= TAIL["start"]:
        img = end_img.copy()
    else:
        # 章节停顿 / 转场
        pause = None
        for p in PAUSES:
            if p["start"] <= t < p["end"]:
                pause = p
                break
        if pause is not None:
            img = V1.TRANSITIONS[1][pause["next"]].copy()
        else:
            old_t = map_new_to_old(t)
            if old_t is None:
                old_t = 0.0
            img = V1.draw_scene(old_t)
            d = ImageDraw.Draw(img)
            ch = find_chapter(t)
            if ch is not None:
                R.draw_top(d, ch["no"], ch["name"])
            c = find_cue(t)
            if c is not None:
                panel = subs[c["i"]]
                img.paste(panel, (0, 1540), panel)

    # 进度条
    d = ImageDraw.Draw(img)
    y = 1880
    d.line([(76, y), (1004, y)], fill=(49, 54, 63), width=5)
    p = max(0.0, min(1.0, t / DUR))
    d.line([(76, y), (76 + int(928 * p), y)], fill=GOLD, width=5)
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview-only", action="store_true")
    args = ap.parse_args()
    subs = make_subs()
    end_img = make_end()

    # 先用 --preview 触发一次 v1 的素材初始化；compose 暂用占位图。
    dummy = lambda t: Image.new("RGB", (W, H), (10, 12, 16))
    V1.compose = dummy
    old_argv = sys.argv
    sys.argv = ["render_full_luigi.py", "--preview"]
    V1.main()
    sys.argv = old_argv
    # 初始化完成后，V1.BASES / V1.TRANSITIONS 已就绪。

    # 预览 20 个时间点
    preview_dir = VID / "render_full_tmp/v3_preview"
    preview_dir.mkdir(parents=True, exist_ok=True)
    times = [0.3, 5, 12, 18, 24, 30, 36, 42, 50, 60, 75, 90, 110, 130, 150, 170,
             190, 210, 230, 250, 270, 290, 310, 330, 350, 370, 390, 405, 416]
    thumbs = []
    for t in times:
        im = compose(t, subs, end_img)
        im.save(preview_dir / f"t{t:06.3f}.png")
        thumbs.append((t, im))
    cols, tw, th = 4, 270, 480
    rows = math.ceil(len(thumbs) / cols)
    sheet = Image.new("RGB", (cols * tw, rows * (th + 26)), (32, 32, 32))
    sd = ImageDraw.Draw(sheet)
    for i, (t, im) in enumerate(thumbs):
        thumb = im.resize((tw, th), Image.Resampling.LANCZOS)
        x, yy = (i % cols) * tw, (i // cols) * (th + 26)
        sheet.paste(thumb, (x, yy))
        sd.text((x + 4, yy + th + 4), f"{t:.1f}s", fill=(255, 255, 255))
    sheet.save(VID / "render_full_tmp/v3_preview_contact.jpg", quality=90)
    print("preview", VID / "render_full_tmp/v3_preview_contact.jpg", flush=True)
    if args.preview_only:
        return

    if TMP_FRAMES.exists():
        shutil.rmtree(TMP_FRAMES)
    TMP_FRAMES.mkdir()
    total = int(round(DUR * R.FPS))
    for n in range(total):
        t = n / R.FPS
        im = compose(t, subs, end_img)
        im.save(TMP_FRAMES / f"f{n:05d}.jpg", quality=92, subsampling=0)
        if n % 250 == 0:
            print(f"frame {n}/{total}", flush=True)
    print("frames", total, "encoding", flush=True)
    V1sub = TMP_FRAMES / "f%05d.jpg"
    cmd = [
        R.FFMPEG, "-y", "-hide_banner", "-loglevel", "warning",
        "-framerate", str(R.FPS), "-i", str(V1sub),
        "-i", str(NEW_AUDIO), "-t", str(DUR),
        "-vf", "scale=in_range=full:out_range=limited,format=yuv420p",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-color_range", "tv",
        "-crf", "20", "-preset", "medium", "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart", str(OUT),
    ]
    subprocess.run(cmd, check=True)
    print("done", OUT, OUT.stat().st_size)


if __name__ == "__main__":
    main()
