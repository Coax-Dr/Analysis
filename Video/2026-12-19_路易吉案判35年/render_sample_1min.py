#!/usr/bin/env python3
"""C-006 1分钟样片渲染：取 SRT 第 1–20 条（0:00–1:02.117）与现有配音。

输出：Video/2026-12-19_路易吉案判35年/样片_1分钟_v1.mp4
画幅：1080x1920 / 25fps
用法：
    python render_sample_1min.py --preview
    python render_sample_1min.py --render
"""
import argparse
import math
import os
import pathlib
import re
import shutil
import subprocess
import sys

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

CASE = "2026-12-19_路易吉案判35年"
BASE = pathlib.Path(r"D:\Model\Analysis")
CASE_DIR = BASE / "Video" / CASE
AUDIO_DIR = BASE / "Audio" / CASE
SRT = AUDIO_DIR / "字幕.srt"
AUDIO = AUDIO_DIR / "配音_成品.mp3"
OUT = CASE_DIR / "样片_1分钟_v1.mp4"
TMP = CASE_DIR / "render_tmp"

FFMPEG = os.path.join(
    os.environ["TEMP"], "fflib", "imageio_ffmpeg", "binaries",
    "ffmpeg-win-x86_64-v9.0.2.exe"
)

W, H = 1080, 1920
FPS = 25
DUR = 63.2
S06_START = 52.920
END_CARD_START = 62.117

# 视觉
BG = (9, 11, 15)
PAPER = (246, 241, 231)
INK = (18, 18, 20)
WHITE = (246, 246, 242)
MUTED = (162, 169, 178)
DIM = (105, 113, 124)
RED = (198, 49, 49)
GOLD = (214, 171, 83)
BLUE = (111, 164, 190)

FONT_B = "C:/Windows/Fonts/msyhbd.ttc"
FONT_R = "C:/Windows/Fonts/msyh.ttc"
FONT_NUM = "C:/Windows/Fonts/bahnschrift.ttf"


def font(path, size, index=0):
    return ImageFont.truetype(path, size, index=index)


F_CHAP = font(FONT_B, 34)
F_TOP = font(FONT_R, 27)
F_KICK = font(FONT_B, 35)
F_H1 = font(FONT_B, 62)
F_H2 = font(FONT_B, 46)
F_NOTE = font(FONT_R, 27)
F_SRC = font(FONT_R, 24)
F_SUB = font(FONT_B, 42)
F_SUB_SM = font(FONT_B, 38)
F_NUM_BIG = font(FONT_NUM, 330)
F_NUM_MID = font(FONT_NUM, 150)
F_NUM_SM = font(FONT_B, 82)
F_END = font(FONT_B, 54)


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def ease(v):
    v = clamp(v)
    return v * v * (3 - 2 * v)


def parse_srt(path):
    text = path.read_text(encoding="utf-8")
    cues = []
    for block in text.strip().split("\n\n"):
        lines = block.splitlines()
        if len(lines) < 3:
            continue
        m = re.match(
            r"(\d+):(\d+):(\d+),(\d+) --> (\d+):(\d+):(\d+),(\d+)",
            lines[1].strip()
        )
        if not m:
            continue
        a = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) + int(m.group(4)) / 1000
        b = int(m.group(5)) * 3600 + int(m.group(6)) * 60 + int(m.group(7)) + int(m.group(8)) / 1000
        cues.append((a, b, " ".join(x.strip() for x in lines[2:])))
    return cues


SRT_CUES = parse_srt(SRT)


def make_gradient_base():
    """深色底，顶部/底部压暗。"""
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    # 轻微纵向渐变
    for y in range(H):
        k = y / H
        r = int(9 + 8 * k)
        g = int(11 + 11 * k)
        b = int(15 + 18 * k)
        d.line([(0, y), (W, y)], fill=(r, g, b))
    return im


def cover(im, size):
    return ImageOps.fit(im, size, method=Image.Resampling.LANCZOS)


def blur_bg(path, darkness=0.60, blur=42):
    im = Image.open(path).convert("RGB")
    bg = cover(im, (W, H))
    bg = bg.filter(ImageFilter.GaussianBlur(blur))
    dark = Image.new("RGB", (W, H), BG)
    bg = Image.blend(bg, dark, darkness)
    # 进一步压暗
    bg = ImageEnhance.Brightness(bg).enhance(0.70)
    return bg


def add_reading_gradient(im):
    """底部/顶部加黑渐变，保证标题、字幕可读。"""
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for y in range(0, 280):
        a = int(150 * (1 - y / 280))
        if a:
            d.line([(0, y), (W, y)], fill=(5, 7, 10, a))
    for y in range(1280, H):
        a = int(225 * ((y - 1280) / (H - 1280)))
        if a:
            d.line([(0, y), (W, y)], fill=(5, 7, 10, a))
    return Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")


def prepare_base(path=None):
    if path:
        base = blur_bg(path)
    else:
        base = make_gradient_base()
    return add_reading_gradient(base)


def wrap_text(text, f, max_width):
    lines = []
    cur = ""
    for ch in text:
        if cur and f.getlength(cur + ch) > max_width:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines or [""]


def text_center(d, text, y, f, fill=WHITE, stroke=4, max_width=980):
    lines = wrap_text(text, f, max_width)
    lh = int(f.size * 1.35)
    for i, line in enumerate(lines):
        d.text(
            (W // 2, y + i * lh),
            line,
            font=f,
            fill=fill,
            anchor="ma",
            stroke_width=stroke,
            stroke_fill=(0, 0, 0),
        )
    return y + len(lines) * lh


def text_left(d, text, x, y, f, fill=WHITE, stroke=3, max_width=960):
    lines = wrap_text(text, f, max_width)
    lh = int(f.size * 1.35)
    for i, line in enumerate(lines):
        d.text(
            (x, y + i * lh),
            line,
            font=f,
            fill=fill,
            anchor="la",
            stroke_width=stroke,
            stroke_fill=(0, 0, 0),
        )
    return y + len(lines) * lh


def make_print(im, inner_w, inner_h, margin=14):
    """把图片裁成内框，加白色 paper 边。"""
    inner = cover(im.convert("RGB"), (inner_w, inner_h))
    out = Image.new("RGBA", (inner_w + margin * 2, inner_h + margin * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    d.rectangle([0, 0, out.width - 1, out.height - 1], fill=PAPER)
    d.rectangle([margin - 2, margin - 2, margin + inner_w + 1, margin + inner_h + 1],
                outline=(200, 191, 175), width=2)
    out.paste(inner, (margin, margin))
    return out


def make_print_from_image(im, inner_w, inner_h, margin=14):
    return make_print(im, inner_w, inner_h, margin)


def make_title_print(path, width=900, margin=14):
    im = Image.open(path).convert("RGB")
    im.thumbnail((width, 10000), Image.Resampling.LANCZOS)
    out = Image.new("RGBA", (im.width + margin * 2, im.height + margin * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    d.rectangle([0, 0, out.width - 1, out.height - 1], fill=PAPER)
    d.rectangle([margin - 2, margin - 2, margin + im.width + 1, margin + im.height + 1],
                outline=(200, 191, 175), width=2)
    out.paste(im, (margin, margin))
    return out


def make_logo_print(path, width=640, pad=28):
    im = Image.open(path).convert("RGB")
    im.thumbnail((width, 1000), Image.Resampling.LANCZOS)
    out = Image.new("RGBA", (im.width + pad * 2, im.height + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    d.rectangle([0, 0, out.width - 1, out.height - 1], fill=PAPER)
    out.paste(im, (pad, pad))
    return out


def draw_top(d, chapter_no, chapter_name):
    d.text((76, 68), f"{chapter_no:02d}  {chapter_name}", font=F_CHAP, fill=GOLD)
    d.text((1004, 72), "2026.12.19 · 判了35年", font=F_TOP, fill=MUTED, anchor="ra")
    d.line([(76, 128), (1004, 128)], fill=(50, 55, 64), width=2)
    d.line([(76, 128), (76 + 86, 128)], fill=RED, width=4)


def draw_source(d, text, y, x=76, max_width=930):
    lines = wrap_text(text, F_SRC, max_width)
    for i, line in enumerate(lines):
        d.text((x, y + i * 34), line, font=F_SRC, fill=MUTED,
               stroke_width=2, stroke_fill=(0, 0, 0))
    return y + len(lines) * 34


def draw_caption(d, text, y=206, color=GOLD, f=None):
    f = f or F_KICK
    d.text((76, y), text, font=f, fill=color, stroke_width=2, stroke_fill=(0, 0, 0))


def centered_paste(base, card, y, slide=0):
    x = (W - card.width) // 2 + slide
    base.paste(card, (x, y), card)


def with_slide(t, start, duration=0.35, dist=60):
    p = ease((t - start) / duration)
    return int(round((1 - p) * dist))


def chapter_base():
    return prepare_base(CASE_DIR / "news/full/02_www.justice.gov_full.png")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--render", action="store_true")
    args = ap.parse_args()
    if not args.preview and not args.render:
        ap.print_help()
        return

    TMP.mkdir(exist_ok=True)
    frames_dir = TMP / "frames"
    preview_dir = TMP / "preview"
    if args.render:
        if frames_dir.exists():
            shutil.rmtree(frames_dir)
        frames_dir.mkdir()
    if args.preview:
        preview_dir.mkdir(exist_ok=True)

    # ---- 视频卡片帧 ----
    cbs_dir = TMP / "cbs_frames"
    bbc_dir = TMP / "bbc_frames"
    for d in (cbs_dir, bbc_dir):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir()

    subprocess.run([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-ss", "13.0", "-t", "4.2",
        "-i", str(CASE_DIR / "videos/04_cbs_surveillance_20251205.mp4"),
        "-vf", "fps=25,scale=900:506:flags=lanczos",
        "-q:v", "2", str(cbs_dir / "f_%04d.jpg"),
    ], check=True)
    subprocess.run([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-ss", "20.0", "-t", "3.7",
        "-i", str(CASE_DIR / "videos/01_bbc_sentencing_20261219.mp4"),
        "-vf", "fps=25,scale=900:506:flags=lanczos",
        "-q:v", "2", str(bbc_dir / "f_%04d.jpg"),
    ], check=True)
    cbs_frames = sorted(cbs_dir.glob("*.jpg"))
    bbc_frames = sorted(bbc_dir.glob("*.jpg"))

    # ---- 背景 ----
    bases = {
        "cbs": prepare_base(cbs_frames[0]),
        "bbc": prepare_base(bbc_frames[0]),
        "brian": prepare_base(CASE_DIR / "people/brian_thompson/ap_unitedhealth_undated.jpg"),
        "doj": prepare_base(CASE_DIR / "news/full/02_www.justice.gov_full.png"),
        "pl5": prepare_base(CASE_DIR / "people/luigi_mangione/guardian_20261218_sketch_mother.jpg"),
        "pp2": prepare_base(CASE_DIR / "people/paulette_thompson/guardian_20261218_sketch.jpg"),
        "pb1": prepare_base(CASE_DIR / "people/brian_thompson/ap_unitedhealth_undated.jpg"),
        "dark": prepare_base(),
        "sohu": prepare_base(CASE_DIR / "news/full/05_www.sohu.com_full.png"),
        "doj3": prepare_base(CASE_DIR / "news/full/03_www.justice.gov_full.png"),
        "g2": prepare_base(CASE_DIR / "people/margaret_garnett/guardian_20261218_sketch.jpg"),
    }

    # ---- 图片卡 ----
    brian_card = make_print(
        Image.open(CASE_DIR / "people/brian_thompson/ap_unitedhealth_undated.jpg"),
        900, 506
    )
    l5_card = make_print(
        Image.open(CASE_DIR / "people/luigi_mangione/guardian_20261218_sketch_mother.jpg"),
        900, 506
    )
    pp2_card = make_print(
        Image.open(CASE_DIR / "people/paulette_thompson/guardian_20261218_sketch.jpg"),
        900, 506
    )
    pg2_card = make_print(
        Image.open(CASE_DIR / "people/margaret_garnett/guardian_20261218_sketch.jpg"),
        900, 600
    )
    l1_split = make_print(
        Image.open(CASE_DIR / "people/luigi_mangione/aljazeera_20260811.jpg"),
        430, 560, margin=10
    )
    b1_split = make_print(
        Image.open(CASE_DIR / "people/brian_thompson/ap_unitedhealth_undated.jpg"),
        430, 560, margin=10
    )
    uhc_card = make_logo_print(CASE_DIR / "entities/unitedhealthcare_logo.png", width=560, pad=22)
    doj2_card = make_title_print(CASE_DIR / "news/title/02_www.justice.gov_title.png")
    doj3_card = make_title_print(CASE_DIR / "news/title/03_www.justice.gov_title.png")

    # ---- 素材卡缓存 ----
    sub_cache = {}
    for a, b, text in SRT_CUES:
        if a >= DUR:
            continue
        panel = Image.new("RGBA", (W, 300), (0, 0, 0, 0))
        d = ImageDraw.Draw(panel)
        d.rounded_rectangle((22, 14, W - 22, 286), radius=26, fill=(5, 7, 10, 188))
        f = F_SUB if len(text) <= 34 else F_SUB_SM
        lines = wrap_text(text, f, 940)
        lh = int(f.size * 1.36)
        total_h = len(lines) * lh
        y0 = 14 + (272 - total_h) // 2
        for i, line in enumerate(lines):
            d.text(
                (W // 2, y0 + i * lh), line, font=f, fill=(250, 250, 248),
                anchor="ma", stroke_width=3, stroke_fill=(0, 0, 0)
            )
        sub_cache[(a, b)] = panel

    def cue_at(t):
        for a, b, text in SRT_CUES:
            if a <= t < b:
                return (a, b, text)
        return None

    # ---- 场景绘制 ----
    def draw_scene(t):
        """返回 RGB 画面（不含字幕、顶栏）。"""
        img = None
        d = None

        def use(key):
            nonlocal img, d
            img = bases[key].copy()
            d = ImageDraw.Draw(img)

        # S01 0–4.016：CBS 街景/监控，避开枪击瞬间
        if t < 4.016:
            use("cbs")
            draw_caption(d, "2024.12.04 · 曼哈顿")
            idx = min(len(cbs_frames) - 1, int(t * FPS))
            vid = Image.open(cbs_frames[idx]).convert("RGB")
            card = make_print(vid, 900, 506)
            centered_paste(img, card, 290, slide=with_slide(t, 0, 0.35, 50))
            draw_source(
                d,
                "CBS News · 2025-12-05 / 监控画面（只取案发前街道，避开枪击瞬间）",
                846,
            )
            text_center(
                d, "UnitedHealthcare CEO", 946, F_H2, fill=WHITE, stroke=2, max_width=950
            )
            return img

        # S01 4.016–9.638：Brian 照片
        if t < 9.638:
            use("brian")
            draw_caption(d, "被从背后开枪打死")
            centered_paste(img, brian_card, 290)
            draw_source(d, "AP Photo / UnitedHealth Group via AP · 资料图", 850)
            text_center(d, "Brian Thompson", 946, F_H2, fill=WHITE, stroke=2)
            text_center(d, "50岁 · 父亲 · UnitedHealthcare CEO", 1012, F_NOTE, fill=MUTED, stroke=2)
            return img

        # S02 9.638–19.762：DOJ 标题卡 → 425 → 35年5个月
        if t < 19.762:
            use("doj")
            if t < 12.048:
                draw_caption(d, "2026.12.18 · 纽约联邦法院")
                centered_paste(img, doj2_card, 290)
                draw_source(d, "U.S. Attorney's Office, SDNY · 2026-12-18", 760)
                text_center(d, "判刑", 870, F_H1, fill=WHITE, stroke=3)
            elif t < 17.424:
                draw_caption(d, "联邦法院判刑")
                p = ease((t - 12.048) / 0.85)
                num = int(round(425 * p))
                d.text((W // 2, 780), str(num), font=F_NUM_BIG, fill=WHITE,
                       anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0))
                d.text((W // 2, 1020), "个月", font=F_H1, fill=GOLD,
                       anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0))
                draw_source(
                    d,
                    "U.S. Attorney's Office, SDNY · 2026-12-18 / 两项跟踪致死罪",
                    1150,
                )
            else:
                draw_caption(d, "425 个月")
                text_center(d, "35年零5个月", 860, F_NUM_SM, fill=WHITE, stroke=3)
                d.text((W // 2, 985), "= 425 个月", font=F_NOTE, fill=MUTED,
                       anchor="mm", stroke_width=2, stroke_fill=(0, 0, 0))
                draw_source(d, "U.S. Attorney's Office, SDNY · 2026-12-18", 1120)
            return img

        # S03 19.908–33.008：BBC 支持者 → 庭审速写（母亲）→ 遗孀 → Brian
        if t < 24.405:
            if t < 23.427:
                use("bbc")
                draw_caption(d, "法庭里")
                idx = min(len(bbc_frames) - 1, max(0, int((t - 19.908) * FPS)))
                vid = Image.open(bbc_frames[idx]).convert("RGB")
                card = make_print(vid, 900, 506)
                centered_paste(img, card, 290)
                draw_source(d, "BBC News · 2026-12-19 / 法庭外支持者画面", 846)
                text_center(d, "“我们爱你，路易吉。”", 946, F_H2, fill=WHITE, stroke=3)
            else:
                use("pl5")
                draw_caption(d, "法庭里")
                centered_paste(img, l5_card, 290)
                draw_source(
                    d,
                    "AP / Elizabeth Williams via The Guardian · 庭审速写（含 Luigi 母亲）",
                    846,
                )
                text_center(d, "庭审速写", 946, F_H2, fill=WHITE, stroke=3)
            return img

        if t < 30.800:
            use("pp2")
            draw_caption(d, "法庭上")
            centered_paste(img, pp2_card, 290)
            draw_source(d, "AP / Elizabeth Williams via The Guardian · 庭审速写", 846)
            text_center(d, "遗孀陈述", 946, F_H2, fill=WHITE, stroke=3)
            return img

        if t < 33.008:
            use("pb1")
            draw_caption(d, "法庭上")
            centered_paste(img, brian_card, 290)
            draw_source(d, "AP Photo / UnitedHealth Group via AP · 资料图", 850)
            text_center(d, "“他杀的是布莱恩。”", 946, F_H2, fill=WHITE, stroke=3)
            return img

        # S04 33.156–43.435：分屏 → UHC 缺席
        if t < 43.435:
            use("dark")
            if t < 38.781:
                draw_caption(d, "被杀的人，被当成符号")
                # 左右卡片
                left = Image.open(CASE_DIR / "people/luigi_mangione/aljazeera_20260811.jpg")
                right = Image.open(CASE_DIR / "people/brian_thompson/ap_unitedhealth_undated.jpg")
                # 使用预裁卡片
                img.paste(l1_split, (64, 290), l1_split)
                img.paste(b1_split, (552, 290), b1_split)
                d.text((290, 900), "杀人犯", font=F_H2, fill=RED, anchor="ma",
                       stroke_width=3, stroke_fill=(0, 0, 0))
                d.text((760, 900), "CEO", font=F_H2, fill=WHITE, anchor="ma",
                       stroke_width=3, stroke_fill=(0, 0, 0))
                draw_source(d, "Al Jazeera · 2026-12-05 / AP Photo / UnitedHealth Group via AP", 990)
                text_center(d, "谁被喊成英雄？谁被当成符号？", 1080, F_H2, fill=GOLD, stroke=3)
            else:
                draw_caption(d, "那个把“拒赔”写进利润表的行业")
                img.paste(uhc_card, ((W - uhc_card.width) // 2, 360), uhc_card)
                # 空被告席示意框
                d.rounded_rectangle((190, 690, 890, 930), radius=20,
                                    outline=RED, width=5)
                # 虚线效果（简单用文字+短线）
                d.text((540, 760), "被 告 席", font=F_H1, fill=WHITE, anchor="mm",
                       stroke_width=3, stroke_fill=(0, 0, 0))
                d.text((540, 850), "行 业 缺 席", font=F_H2, fill=RED, anchor="mm",
                       stroke_width=3, stroke_fill=(0, 0, 0))
                draw_source(d, "UnitedHealthcare 官方 logo · 示意；Al Jazeera / AP", 1040)
            return img

        # S05 43.596–51.263：恭喜美国医疗资本 → 疯子/英雄
        if t < 51.263:
            use("sohu")
            if t < 47.430:
                draw_caption(d, "恭喜")
                # 倾斜纸片感
                d.rectangle((88, 430, 992, 860), fill=(246, 239, 224))
                d.rectangle((88, 430, 992, 860), outline=(198, 49, 49), width=4)
                d.text((540, 560), "恭喜美国医疗资本", font=font(FONT_B, 82),
                       fill=RED, anchor="mm", stroke_width=2, stroke_fill=(255, 255, 255))
                d.text((540, 700), "它又成功把一场审判", font=F_H2, fill=INK, anchor="mm")
                d.text((540, 790), "变成一场关于“疯子还是英雄”的辩论", font=F_NOTE,
                       fill=INK, anchor="mm")
                draw_source(d, "U.S. Attorney's Office, SDNY / 澎湃·搜狐 / BBC News", 930)
            else:
                draw_caption(d, "审判，变成辩论")
                t1 = "疯 子"
                t2 = "英 雄"
                d.rounded_rectangle((80, 380, 510, 900), radius=24,
                                    fill=(31, 34, 40), outline=(90, 96, 108), width=3)
                d.rounded_rectangle((570, 380, 1000, 900), radius=24,
                                    fill=(33, 27, 27), outline=RED, width=4)
                d.text((295, 640), t1, font=font(FONT_B, 80), fill=WHITE, anchor="mm")
                d.text((785, 640), t2, font=font(FONT_B, 80), fill=RED, anchor="mm")
                draw_source(d, "澎湃/搜狐 · 2026-12-19 / U.S. Attorney's Office, SDNY", 990)
                text_center(d, "两个故事都很热闹", 1080, F_H2, fill=GOLD, stroke=2)
            return img

        # S06 52.920–1:02.117：DOJ 标题卡 → 两项跟踪致死 → 不是州案终审
        if t < END_CARD_START:
            if t < 56.370:
                use("doj")
                draw_caption(d, "先把判决说清楚")
                centered_paste(img, doj2_card, 290)
                draw_source(d, "U.S. Attorney's Office, SDNY · 2026-12-18", 760)
                text_center(d, "425个月", 870, F_H1, fill=WHITE, stroke=3)
            elif t < 59.976:
                use("doj3")
                draw_caption(d, "联邦法院：两项跟踪致死罪")
                centered_paste(img, doj3_card, 290)
                draw_source(d, "U.S. Attorney's Office, SDNY · 2026-08-14", 760)
                text_center(d, "先看清楚：判的是联邦罪", 860, F_H2, fill=GOLD, stroke=3)
            else:
                use("g2")
                draw_caption(d, "不是纽约州谋杀案终审")
                centered_paste(img, pg2_card, 290)
                draw_source(
                    d,
                    "AP / Elizabeth Williams via The Guardian · 庭审速写；州案另审",
                    930,
                )
                text_center(d, "州案：尚未审结", 1010, F_H1, fill=WHITE, stroke=3)
            return img

        # 结尾卡
        use("dark")
        d.text((W // 2, 700), "判了 35 年", font=font(FONT_B, 110), fill=WHITE,
               anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0))
        d.text((W // 2, 870), "美国医保还没学会做人", font=font(FONT_B, 64), fill=GOLD,
               anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0))
        d.line([(280, 960), (800, 960)], fill=RED, width=5)
        d.text((W // 2, 1060), "样片 · 按分镜稿 S01–S06", font=F_NOTE, fill=MUTED, anchor="mm")
        d.text((W // 2, 1120), "素材来源：DOJ / AP / BBC / CBS / The Guardian / UnitedHealth Group / 澎湃·搜狐",
               font=font(FONT_R, 22), fill=DIM, anchor="mm")
        return img

    # ---- 章节标签 ----
    def chapter_for(t):
        if t < 51.263:
            return 1, "法庭"
        return 2, "先把判决说清楚"

    # ---- 字幕 ----
    def subtitle_panel_at(t):
        c = cue_at(t)
        return sub_cache.get((c[0], c[1])) if c else None

    # ---- 过渡章卡 ----
    def transition_img():
        img = chapter_base().copy()
        d = ImageDraw.Draw(img)
        d.text((W // 2, 700), "02", font=font(FONT_NUM, 220), fill=RED,
               anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0))
        d.text((W // 2, 930), "先把判决说清楚", font=font(FONT_B, 76), fill=WHITE,
               anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0))
        d.line([(260, 1040), (820, 1040)], fill=GOLD, width=5)
        return img

    def compose(t):
        if 51.263 <= t < S06_START:
            img = transition_img()
            # 过渡卡暂不画顶栏
        else:
            img = draw_scene(t)
            d = ImageDraw.Draw(img)
            ch_no, ch_name = chapter_for(t)
            draw_top(d, ch_no, ch_name)
        # 字幕
        panel = subtitle_panel_at(t) if t < END_CARD_START else None
        if panel is not None:
            img.paste(panel, (0, 1540), panel)
        # 进度条
        d = ImageDraw.Draw(img)
        y = 1880
        d.line([(76, y), (1004, y)], fill=(49, 54, 63), width=5)
        p = clamp(t / DUR)
        d.line([(76, y), (76 + int(928 * p), y)], fill=GOLD, width=5)
        if t >= END_CARD_START:
            # 尾板不显示进度条以外的字
            pass
        return img

    # ---- 预览 ----
    if args.preview:
        times = [0.4, 2.5, 6.0, 10.5, 14.5, 18.0, 21.0, 24.0, 27.0, 31.5,
                 35.0, 40.0, 45.0, 49.0, 53.5, 57.5, 61.0, 62.8]
        thumbs = []
        for t in times:
            im = compose(t)
            p = preview_dir / f"t{t:06.3f}.png"
            im.save(p)
            thumbs.append((t, im))
        cols, rows = 3, math.ceil(len(thumbs) / 3)
        tw, th = 360, 640
        sheet = Image.new("RGB", (cols * tw, rows * (th + 28)), (40, 40, 40))
        sd = ImageDraw.Draw(sheet)
        for i, (t, im) in enumerate(thumbs):
            thumb = im.resize((tw, th), Image.Resampling.LANCZOS)
            x = (i % cols) * tw
            y = (i // cols) * (th + 28)
            sheet.paste(thumb, (x, y))
            sd.text((x + 6, y + th + 4), f"t={t:.1f}s", fill=(255, 255, 255))
        sheet.save(TMP / "preview_contact.jpg", quality=90)
        print("preview:", TMP / "preview_contact.jpg")
        return

    # ---- 全片渲染 ----
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir()
    total = int(round(DUR * FPS))
    for n in range(total):
        t = n / FPS
        im = compose(t)
        im.save(frames_dir / f"f{n:05d}.jpg", quality=92, subsampling=0)
        if n % 250 == 0:
            print(f"frame {n}/{total}", flush=True)

    print("frames done", total, "encoding...", flush=True)
    cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "warning",
        "-framerate", str(FPS), "-i", str(frames_dir / "f%05d.jpg"),
        "-i", str(AUDIO),
        "-t", str(DUR),
        "-af", "atrim=end=62.117,apad=pad_dur=1.083",
        "-vf", "scale=in_range=full:out_range=limited,format=yuv420p",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-color_range", "tv", "-crf", "20",
        "-preset", "medium", "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart", str(OUT),
    ]
    subprocess.run(cmd, check=True)
    print("done:", OUT, OUT.stat().st_size)


if __name__ == "__main__":
    main()
