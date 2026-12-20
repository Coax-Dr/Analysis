#!/usr/bin/env python3
"""生成抖音封面：竖版 3:4 与横版 4:3。

只用既有真实素材：
- 人物：Al Jazeera 2026-08-11 资料图 / The Guardian 2026-12-18 庭审速写
- 机构：UnitedHealthcare 官方 logo
- 背景：KFF 2023 拒赔数据整页（低透明度纸页纹理）
不生成、不补画任何人物或新闻。
"""
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

CASE = "2026-12-19_路易吉案判35年"
ROOT = Path(r"D:\Model\Analysis\Video") / CASE
sys.path.insert(0, str(ROOT))
import render_sample_1min as R

W, H = 1080, 1440
WHITE = (247, 245, 239)
GOLD = (216, 174, 106)
RED = (207, 57, 52)
MUTED = (164, 166, 171)
BG = (10, 12, 16)


def font(path, size):
    return ImageFont.truetype(path, size)


def cover(im, w, h):
    return R.cover(im.convert("RGB"), (w, h))


def background():
    base = Image.new("RGB", (W, H), BG)
    # 深层纸页纹理：KFF 数据整页，低透明度
    src = Image.open(ROOT / "news/full/09_www.kff.org_full.png").convert("RGB")
    page = cover(src, W, H).filter(ImageFilter.GaussianBlur(10))
    page = Image.blend(Image.new("RGB", (W, H), (18, 20, 25)), page, 0.055)
    base = Image.blend(base, page, 0.9)

    # 左上红色晕影、底部压暗
    grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    for y in range(H):
        a = int(165 * (0.15 + 0.85 * (1 - y / H)))
        gd.line([(0, y), (W, y)], fill=(4, 6, 9, a))
    base = Image.alpha_composite(base.convert("RGBA"), grad).convert("RGB")
    return base


def cover_base(im, w, h, title, variant):
    d = ImageDraw.Draw(im)
    # 顶部小标签
    d.rectangle([72, 78, 78, 112], fill=RED)
    d.text((98, 76), "路易吉案 · 2026.12.19", font=font(R.FONT_B, 30), fill=GOLD)

    # UHC 标识卡
    logo = R.make_logo_print(ROOT / "entities/unitedhealthcare_logo.png", width=270, pad=16)
    im.paste(logo, (W - 72 - logo.width, 42), logo)

    # 主标题：判了 35年
    f_pan = font(R.FONT_B, 76)
    f_num = font(R.FONT_NUM, 330)
    f_year = font(R.FONT_B, 210)
    baseline = 530
    d.text((72, baseline), "判了", font=f_pan, fill=GOLD, anchor="ls")
    x = 232
    d.text((x, baseline), "35", font=f_num, fill=WHITE, anchor="ls")
    x += int(d.textlength("35", font=f_num)) - 2
    d.text((x, baseline), "年", font=f_year, fill=RED, anchor="ls")

    # 标题
    f_title = font(R.FONT_B, 92)
    d.text((72, 584), "美国医保", font=f_title, fill=WHITE)
    w1 = d.textlength("美国医保", font=f_title)
    d.text((72 + w1, 584), "还没学会做人", font=f_title, fill=GOLD)

    # 照片卡
    if variant == "photo":
        photo = Image.open(ROOT / "people/luigi_mangione/aljazeera_20260811.jpg").convert("RGB")
        photo = cover(photo, 936, 486)
        card = R.make_print(photo, 936, 486)
        card_y = 746
    else:
        photo = Image.open(ROOT / "people/luigi_mangione/guardian_20261218_sketch.jpg").convert("RGB")
        photo = cover(photo, 936, 486)
        card = R.make_print(photo, 936, 486)
        card_y = 746
    im.paste(card, ((W - card.width) // 2, card_y), card)

    # 照片角标
    tag = "资料图 · Al Jazeera" if variant == "photo" else "庭审速写 · The Guardian"
    ty = card_y + card.height - 64
    d.rounded_rectangle((88, ty, 88 + 330, ty + 42), radius=10, fill=(8, 10, 14, 185))
    d.text((104, ty + 8), tag, font=font(R.FONT_R, 25), fill=(235, 235, 230))

    # 底部金句与来源
    line = "枪手不是英雄。布莱恩不是符号。那套账，还没有受审。"
    d.text((72, 1306), line, font=font(R.FONT_B, 29), fill=(232, 229, 221))
    credit = ("公开报道评论性剪辑 · 图：Al Jazeera（资料图）" if variant == "photo"
              else "公开报道评论性剪辑 · 图：The Guardian（庭审速写）")
    d.text((72, 1366), credit, font=font(R.FONT_R, 22), fill=MUTED)
    return im


def make_vertical(variant, out):
    im = cover_base(background(), W, H, "", variant)
    im.save(out, quality=94)
    return im


def make_horizontal(variant, out):
    """4:3 横版：左侧标题，右侧人物卡。"""
    cw, ch = 1440, 1080
    im = Image.new("RGB", (cw, ch), BG)
    src = Image.open(ROOT / "news/full/09_www.kff.org_full.png").convert("RGB")
    page = cover(src, cw, ch).filter(ImageFilter.GaussianBlur(12))
    page = Image.blend(Image.new("RGB", (cw, ch), (18, 20, 25)), page, 0.05)
    im = Image.blend(im, page, 0.9)
    d = ImageDraw.Draw(im)

    d.rectangle([64, 62, 70, 98], fill=RED)
    d.text((90, 60), "路易吉案 · 2026.12.19", font=font(R.FONT_B, 28), fill=GOLD)
    logo = R.make_logo_print(ROOT / "entities/unitedhealthcare_logo.png", width=250, pad=16)
    im.paste(logo, (cw - 64 - logo.width, 36), logo)

    f_pan = font(R.FONT_B, 66)
    f_num = font(R.FONT_NUM, 250)
    f_year = font(R.FONT_B, 160)
    baseline = 470
    d.text((64, baseline), "判了", font=f_pan, fill=GOLD, anchor="ls")
    x = 188
    d.text((x, baseline), "35", font=f_num, fill=WHITE, anchor="ls")
    x += int(d.textlength("35", font=f_num)) - 2
    d.text((x, baseline), "年", font=f_year, fill=RED, anchor="ls")

    f_title = font(R.FONT_B, 74)
    d.text((64, 520), "美国医保", font=f_title, fill=WHITE)
    w1 = d.textlength("美国医保", font=f_title)
    d.text((64 + w1, 520), "还没学会做人", font=f_title, fill=GOLD)

    if variant == "photo":
        photo = Image.open(ROOT / "people/luigi_mangione/aljazeera_20260811.jpg").convert("RGB")
        card = R.make_print(cover(photo, 450, 690), 450, 690)
    else:
        photo = Image.open(ROOT / "people/luigi_mangione/guardian_20261218_sketch.jpg").convert("RGB")
        card = R.make_print(cover(photo, 450, 690), 450, 690)
    im.paste(card, (900, 170), card)

    tag = "资料图 · Al Jazeera" if variant == "photo" else "庭审速写 · The Guardian"
    d.rounded_rectangle((920, 795, 920 + 285, 837), radius=10, fill=(8, 10, 14, 185))
    d.text((936, 803), tag, font=font(R.FONT_R, 22), fill=(235, 235, 230))

    d.text((64, 760), "枪手不是英雄。", font=font(R.FONT_B, 34), fill=WHITE)
    d.text((64, 806), "布莱恩不是符号。", font=font(R.FONT_B, 34), fill=WHITE)
    d.text((64, 852), "那套账，还没有受审。", font=font(R.FONT_B, 34), fill=GOLD)
    credit = ("公开报道评论性剪辑 · 图：Al Jazeera（资料图）" if variant == "photo"
              else "公开报道评论性剪辑 · 图：The Guardian（庭审速写）")
    d.text((64, 946), credit, font=font(R.FONT_R, 21), fill=MUTED)
    im.save(out, quality=94)
    return im


if __name__ == "__main__":
    outdir = ROOT / "封面"
    outdir.mkdir(exist_ok=True)
    for v in ("photo", "sketch"):
        make_vertical(v, outdir / f"封面_竖版_3x4_{v}.jpg")
        make_horizontal(v, outdir / f"封面_横版_4x3_{v}.jpg")
    print("done", outdir)
