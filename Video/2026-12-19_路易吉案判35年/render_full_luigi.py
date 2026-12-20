#!/usr/bin/env python3
"""C-006 完整版渲染：按分镜稿 S01–S37，使用现有 138 条 SRT + 7:27.2 配音。

输出：Video/2026-12-19_路易吉案判35年/路易吉案判35年_完整版_v1.mp4
画幅：1080x1920 / 25fps
用法：
    python render_full_luigi.py --preview
    python render_full_luigi.py --render
"""
import argparse
import math
import os
import pathlib
import shutil
import subprocess
import sys

from PIL import Image, ImageDraw

CASE = "2026-12-19_路易吉案判35年"
CASE_DIR = pathlib.Path(r"D:\Model\Analysis\Video") / CASE
sys.path.insert(0, str(CASE_DIR))
import render_sample_1min as R  # noqa: E402  (复用样片已验证的字体/卡片/纸卡系统)

DUR = 447.2
TAIL_START = 444.315
TMP = CASE_DIR / "render_full_tmp"
OUT = CASE_DIR / "路易吉案判35年_完整版_v1.mp4"

W, H, FPS = R.W, R.H, R.FPS
WHITE, MUTED, RED, GOLD, DARK = R.WHITE, R.MUTED, R.RED, R.GOLD, R.BG
BLUE = (111, 164, 190)


def f(path, size):
    return R.font(path, size)


F_H2 = f(R.FONT_B, 50)
F_H3 = f(R.FONT_B, 40)
F_H1 = R.F_H1
F_NOTE = R.F_NOTE
F_SOURCE = R.F_SRC
F_BIG_NUM = f(R.FONT_NUM, 190)
F_BIG_CH = f(R.FONT_B, 88)


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def ease(v):
    v = clamp(v)
    return v * v * (3 - 2 * v)


def extract_clip(src, start, dur, outdir):
    if outdir.exists():
        shutil.rmtree(outdir)
    outdir.mkdir(parents=True)
    subprocess.run([
        R.FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-ss", str(start), "-t", str(dur), "-i", str(src),
        "-vf", "fps=25,scale=900:506:flags=lanczos",
        "-q:v", "2", str(outdir / "f_%04d.jpg"),
    ], check=True)
    return sorted(outdir.glob("*.jpg"))


def title_card(path, width=900):
    return R.make_title_print(CASE_DIR / path, width=width)


def image_card(path, w, h):
    return R.make_print(Image.open(CASE_DIR / path).convert("RGB"), w, h)


def small_card(path, size=220):
    im = Image.open(CASE_DIR / path).convert("RGB")
    return R.make_print(im, size, size, margin=8)


def scene(base_key, card=None, caption=None, headline=None, source=None,
          hfont=None, h_y=None, card_y=290, hcolor=WHITE):
    img = BASES[base_key].copy()
    d = ImageDraw.Draw(img)
    if caption:
        R.draw_caption(d, caption)
    if card is not None:
        R.centered_paste(img, card, card_y)
    sy = card_y + (card.height if card is not None else 0) + 18
    if source:
        R.draw_source(d, source, sy)
    if headline:
        hy = h_y if h_y is not None else sy + 88
        R.text_center(d, headline, hy, hfont or R.F_H1, fill=hcolor, stroke=3)
    return img


def bar(d, x, y, w, value, vmax, color, label, p=1.0):
    d.text((80, y - 2), label, font=F_H3, fill=WHITE, stroke_width=2, stroke_fill=(0, 0, 0))
    bx, bw, bh = 250, 600, 30
    d.rounded_rectangle((bx, y, bx + bw, y + bh), radius=8, fill=(32, 36, 44))
    frac = clamp(value / vmax) * p
    if frac > 0:
        d.rounded_rectangle((bx, y, bx + int(bw * frac), y + bh), radius=8, fill=color)
    d.text((bx + bw + 22, y - 3), f"{value}%", font=F_H2, fill=WHITE,
           stroke_width=2, stroke_fill=(0, 0, 0))


def yougov_bars(t, start):
    img = BASES["dark"].copy()
    d = ImageDraw.Draw(img)
    d.text((W // 2, 230), "2024.12 · YouGov", font=R.F_H1, fill=GOLD,
           anchor="ma", stroke_width=3, stroke_fill=(0, 0, 0))
    p = ease((t - start) / 0.9)
    d.text((80, 390), "全部受访者", font=F_H2, fill=WHITE, stroke_width=2, stroke_fill=(0, 0, 0))
    bar(d, 80, 470, 600, 23, 50, GOLD, "好感", p)
    bar(d, 80, 550, 600, 43, 50, RED, "反感", p)
    d.text((80, 700), "18–29 岁", font=F_H2, fill=WHITE, stroke_width=2, stroke_fill=(0, 0, 0))
    bar(d, 80, 780, 600, 39, 50, GOLD, "好感", p)
    bar(d, 80, 860, 600, 30, 50, RED, "反感", p)
    R.draw_source(d, "Al Jazeera 2026-12-05 引 YouGov 2024-12；好感/反感≠支持杀人", 1020)
    if t >= 184.464:
        R.text_center(d, "不是多数", 1160, R.F_H1, fill=WHITE, stroke=3)
    return img


def kff_numbers():
    img = BASES["kff"].copy()
    d = ImageDraw.Draw(img)
    R.draw_caption(d, "KFF 2023：网络内拒赔")
    d.text((W // 2, 430), "19%", font=F_BIG_NUM, fill=GOLD, anchor="ma",
           stroke_width=4, stroke_fill=(0, 0, 0))
    R.text_center(d, "HealthCare.gov 联邦市场 · 网络内", 700, F_H2, fill=WHITE, stroke=2)
    d.text((W // 2, 940), "33%", font=F_BIG_NUM, fill=RED, anchor="ma",
           stroke_width=4, stroke_fill=(0, 0, 0))
    R.text_center(d, "UHG：274个计划 / 20个州", 1200, F_H2, fill=WHITE, stroke=2)
    R.draw_source(d, "KFF 2025-01-27；仅 ACA 市场 2023 计划年，不是所有保单", 1310)
    return img


def ledger(t):
    img = BASES["dark"].copy()
    d = ImageDraw.Draw(img)
    R.draw_caption(d, "简化逻辑链")
    # 三个横向算式框
    y = 480
    boxes = [("收保费", GOLD), ("理赔支出", BLUE), ("利润", RED)]
    for i, (word, color) in enumerate(boxes):
        x0 = 80 + i * 315
        d.rounded_rectangle((x0, y, x0 + 270, y + 150), radius=18,
                            fill=(20, 23, 29), outline=(76, 84, 96), width=3)
        d.text((x0 + 135, y + 76), word, font=F_H2, fill=color, anchor="mm",
               stroke_width=2, stroke_fill=(0, 0, 0))
        if i < 2:
            d.text((x0 + 285, y + 76), "→", font=R.F_H1, fill=MUTED, anchor="mm")
    R.text_center(d, "理赔越少", 770, R.F_H1, fill=WHITE, stroke=3)
    R.text_center(d, "利润越高", 900, R.F_H1, fill=RED, stroke=3)
    R.draw_source(d, "KFF 2023 / UHG 2024 Results · 逻辑链（简化示意，非报表原文）", 1070)
    return img


def big_number_scene(base_key, caption, num, unit, source, color=WHITE):
    img = BASES[base_key].copy()
    d = ImageDraw.Draw(img)
    R.draw_caption(d, caption)
    d.text((W // 2, 760), num, font=F_BIG_NUM, fill=color, anchor="ma",
           stroke_width=4, stroke_fill=(0, 0, 0))
    R.text_center(d, unit, 1060, R.F_H1, fill=GOLD, stroke=3)
    R.draw_source(d, source, 1240)
    return img


def title_wall(big=False):
    img = BASES["dark"].copy()
    d = ImageDraw.Draw(img)
    return img


def cue_at(t):
    for a, b, text in R.SRT_CUES:
        if a <= t < b:
            return (a, b, text)
    return None


def chapter_for(t):
    for a, b, no, name in CHAPTERS:
        if a <= t < b:
            return no, name
    return 8, "镜子"


def video_card(frames, idx):
    im = Image.open(frames[min(len(frames) - 1, max(0, idx))]).convert("RGB")
    return R.make_print(im, 900, 506)


def draw_scene(t):
    if t < 169.896:
        return early_scene(t)
    if t < 276.148:
        return data_scene(t)
    if t < 386.100:
        return late_scene(t)
    return final_scene(t)


def compose(t):
    if t >= TAIL_START:
        img = END_IMG.copy()
    else:
        tr = None
        for a, b, no, name, key in TRANSITIONS[0]:
            if a <= t < b:
                tr = no
                break
        if tr is not None:
            img = TRANSITIONS[1][tr].copy()
        else:
            img = draw_scene(t)
            d = ImageDraw.Draw(img)
            ch_no, ch_name = chapter_for(t)
            R.draw_top(d, ch_no, ch_name)
            c = cue_at(t)
            if c is not None:
                panel = SUBS.get((c[0], c[1]))
                if panel is not None:
                    img.paste(panel, (0, 1540), panel)
    # 进度条
    d = ImageDraw.Draw(img)
    y = 1880
    d.line([(76, y), (1004, y)], fill=(49, 54, 63), width=5)
    p = clamp(t / DUR)
    d.line([(76, y), (76 + int(928 * p), y)], fill=GOLD, width=5)
    return img


def early_scene(t):
    # S01 0–9.638
    if t < 9.638:
        if t < 4.016:
            img = BASES["cbs"].copy()
            d = ImageDraw.Draw(img)
            R.draw_caption(d, "2024.12.04 · 曼哈顿")
            card = video_card(VIDS["cbs"], int(t * 25))
            R.centered_paste(img, card, 290)
            R.draw_source(d, "CBS News · 2025-12-05 / 监控画面（避开枪击瞬间）", 846)
            R.text_center(d, "UnitedHealthcare CEO", 946, F_H2, fill=WHITE, stroke=2)
        else:
            img = BASES["brian"].copy()
            d = ImageDraw.Draw(img)
            R.draw_caption(d, "被从背后开枪打死")
            R.centered_paste(img, CARDS["brian"], 290)
            R.draw_source(d, "AP Photo / UnitedHealth Group via AP · 资料图", 850)
            R.text_center(d, "Brian Thompson", 946, F_H2, fill=WHITE, stroke=2)
            R.text_center(d, "50岁 · 父亲 · UnitedHealthcare CEO", 1012, R.F_NOTE, fill=MUTED, stroke=2)
        return img

    # S02 9.638–19.762
    if t < 19.762:
        if t < 12.048:
            return scene("doj", CARDS["nt02"], "2026.12.18 · 纽约联邦法院",
                         "判刑", "U.S. Attorney's Office, SDNY · 2026-12-18", h_y=870)
        if t < 17.424:
            img = BASES["doj"].copy()
            d = ImageDraw.Draw(img)
            R.draw_caption(d, "联邦法院判刑")
            p = ease((t - 12.048) / 0.85)
            num = int(round(425 * p))
            d.text((W // 2, 780), str(num), font=R.F_NUM_BIG, fill=WHITE,
                   anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0))
            d.text((W // 2, 1020), "个月", font=R.F_H1, fill=GOLD,
                   anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0))
            R.draw_source(d, "U.S. Attorney's Office, SDNY · 2026-12-18 / 两项跟踪致死罪", 1150)
            return img
        img = BASES["doj"].copy()
        d = ImageDraw.Draw(img)
        R.draw_caption(d, "425 个月")
        R.text_center(d, "35年5个月", 860, R.F_NUM_SM, fill=WHITE, stroke=3)
        R.text_center(d, "= 425 个月", 995, R.F_NOTE, fill=MUTED, stroke=2)
        R.draw_source(d, "U.S. Attorney's Office, SDNY · 2026-12-18", 1120)
        return img

    # S03 19.908–33.008
    if t < 33.008:
        if t < 23.427:
            img = BASES["bbc"].copy()
            d = ImageDraw.Draw(img)
            R.draw_caption(d, "法庭外")
            card = video_card(VIDS["bbc"], int(max(0, t - 19.908) * 25))
            R.centered_paste(img, card, 290)
            R.draw_source(d, "BBC News · 2026-12-19 / 法庭外支持者画面", 846)
            R.text_center(d, "“我们爱你，路易吉。”", 946, F_H2, fill=WHITE, stroke=3)
        elif t < 24.405:
            img = BASES["pl5"].copy()
            d = ImageDraw.Draw(img)
            R.draw_caption(d, "法庭上")
            R.centered_paste(img, CARDS["l5"], 290)
            R.draw_source(d, "AP / Elizabeth Williams via The Guardian · 庭审速写（含 Luigi 母亲）", 846)
            R.text_center(d, "庭审速写", 946, F_H2, fill=WHITE, stroke=3)
        elif t < 30.800:
            img = BASES["pp2"].copy()
            d = ImageDraw.Draw(img)
            R.draw_caption(d, "法庭上")
            R.centered_paste(img, CARDS["pp2"], 290)
            R.draw_source(d, "AP / Elizabeth Williams via The Guardian · 庭审速写", 846)
            R.text_center(d, "遗孀陈述", 946, F_H2, fill=WHITE, stroke=3)
        else:
            img = BASES["pb1"].copy()
            d = ImageDraw.Draw(img)
            R.draw_caption(d, "被害人")
            R.centered_paste(img, CARDS["pb1"], 290)
            R.draw_source(d, "AP Photo / UnitedHealth Group via AP · 资料图", 850)
            R.text_center(d, "“他杀的是布莱恩。”", 946, F_H2, fill=WHITE, stroke=3)
        return img

    # S04 33.156–43.435
    if t < 43.435:
        if t < 38.781:
            img = BASES["dark"].copy()
            d = ImageDraw.Draw(img)
            R.draw_caption(d, "被杀的人，被当成符号")
            img.paste(CARDS["l1s"], (64, 290), CARDS["l1s"])
            img.paste(CARDS["b1s"], (552, 290), CARDS["b1s"])
            d.text((290, 900), "杀人犯", font=F_H2, fill=RED, anchor="ma",
                   stroke_width=3, stroke_fill=(0, 0, 0))
            d.text((760, 900), "CEO", font=F_H2, fill=WHITE, anchor="ma",
                   stroke_width=3, stroke_fill=(0, 0, 0))
            R.draw_source(d, "Al Jazeera · 2026-12-05 / AP Photo / UnitedHealth Group via AP", 990)
            R.text_center(d, "谁被喊成英雄？谁被当成符号？", 1080, F_H2, fill=GOLD, stroke=3)
        else:
            img = BASES["dark"].copy()
            d = ImageDraw.Draw(img)
            R.draw_caption(d, "那个把“拒赔”写进利润表的行业")
            img.paste(CARDS["uhc"], ((W - CARDS["uhc"].width) // 2, 360), CARDS["uhc"])
            d.rounded_rectangle((190, 690, 890, 930), radius=20, outline=RED, width=5)
            d.text((540, 760), "被 告 席", font=R.F_H1, fill=WHITE, anchor="mm",
                   stroke_width=3, stroke_fill=(0, 0, 0))
            d.text((540, 850), "行 业 缺 席", font=F_H2, fill=RED, anchor="mm",
                   stroke_width=3, stroke_fill=(0, 0, 0))
            R.draw_source(d, "UnitedHealthcare 官方 logo · 示意；Al Jazeera / AP", 1040)
        return img

    # S05 43.596–51.263
    if t < 51.263:
        img = BASES["sohu"].copy()
        d = ImageDraw.Draw(img)
        if t < 47.430:
            R.draw_caption(d, "恭喜")
            d.rectangle((88, 430, 992, 860), fill=(246, 239, 224))
            d.rectangle((88, 430, 992, 860), outline=RED, width=4)
            d.text((540, 560), "恭喜美国医疗资本", font=f(R.FONT_B, 82), fill=RED,
                   anchor="mm", stroke_width=2, stroke_fill=(255, 255, 255))
            d.text((540, 700), "它又成功把一场审判", font=F_H2, fill=R.INK, anchor="mm")
            d.text((540, 790), "变成一场关于“疯子还是英雄”的辩论", font=F_NOTE,
                   fill=R.INK, anchor="mm")
            R.draw_source(d, "U.S. Attorney's Office, SDNY / 澎湃·搜狐 / BBC News", 930)
        else:
            R.draw_caption(d, "审判，变成辩论")
            d.rounded_rectangle((80, 380, 510, 900), radius=24,
                                fill=(31, 34, 40), outline=(90, 96, 108), width=3)
            d.rounded_rectangle((570, 380, 1000, 900), radius=24,
                                fill=(33, 27, 27), outline=RED, width=4)
            d.text((295, 640), "疯 子", font=f(R.FONT_B, 80), fill=WHITE, anchor="mm")
            d.text((785, 640), "英 雄", font=f(R.FONT_B, 80), fill=RED, anchor="mm")
            R.draw_source(d, "澎湃/搜狐 · 2026-12-19 / U.S. Attorney's Office, SDNY", 990)
            R.text_center(d, "两个故事都很热闹", 1080, F_H2, fill=GOLD, stroke=2)
        return img

    # S06 52.920–67.140
    if t < 67.140:
        if t < 56.370:
            return scene("doj", CARDS["nt02"], "先把判决说清楚", "425个月",
                         "U.S. Attorney's Office, SDNY · 2026-12-18", h_y=860)
        if t < 62.117:
            return scene("doj3", CARDS["nt03"], "联邦法院：两项跟踪致死罪", "不是州案终审",
                         "U.S. Attorney's Office, SDNY · 2026-08-14", hfont=F_H2, h_y=850)
        return scene("tencent", CARDS["nt14"], "州案", "2027.02.09 开庭 / 不认罪",
                     "腾讯新闻 · 2026-12-19", hfont=F_H2, h_y=850)

    # S07 67.140–83.319
    if t < 83.319:
        if t < 73.480:
            return scene("pp2", CARDS["pp2"], "家属", "“深感失望”",
                         "AP / Elizabeth Williams via The Guardian · 庭审速写", hfont=F_H1, h_y=930)
        if t < 76.182:
            return scene("g2", CARDS["pg1"], "联邦法官", "Margaret Garnett",
                         "Brooklyn Paper 2023 · 资料图", hfont=F_H1, h_y=1000)
        if t < 81.123:
            return scene("g2", CARDS["pg2"], "“政治或意识形态的暗杀”", "“深重的道德恶”",
                         "AP / Elizabeth Williams via The Guardian · 庭审速写", hfont=F_H1, h_y=1000)
        return scene("g2", CARDS["pg2"], "但拒绝", "“恐怖主义”定性",
                     "AP / Elizabeth Williams via The Guardian · 庭审速写", hfont=F_H1, h_y=1000)

    # S08 83.484–92.894：量刑尺
    if t < 92.894:
        img = BASES["g2"].copy()
        d = ImageDraw.Draw(img)
        R.draw_caption(d, "量刑指南")
        R.text_center(d, "24年4个月 — 30年5个月", 410, F_H2, fill=WHITE, stroke=3)
        y = 640
        d.rounded_rectangle((140, y, 940, y + 34), radius=16, fill=(36, 40, 48))
        d.rounded_rectangle((140, y, 940, y + 34), radius=16, outline=(115, 123, 135), width=3)
        d.text((140, y + 64), "24年4个月", font=F_NOTE, fill=MUTED)
        d.text((940, y + 64), "30年5个月", font=F_NOTE, fill=MUTED, anchor="ra")
        if t >= 87.695:
            d.line([(960, y - 100), (960, y + 80)], fill=RED, width=5)
            d.text((940, y - 84), "+5年", font=F_H2, fill=RED, anchor="ra",
                   stroke_width=2, stroke_fill=(0, 0, 0))
            R.text_center(d, "425个月 = 35年5个月", 830, R.F_H1, fill=GOLD, stroke=3)
        if t >= 90.324:
            img.paste(CARDS["pd1s"], (110, 1010), CARDS["pd1s"])
            img.paste(CARDS["pk1s"], (750, 1010), CARDS["pk1s"])
            d.text((220, 1260), "检方：终身", font=F_H2, fill=WHITE, anchor="ma",
                   stroke_width=2, stroke_fill=(0, 0, 0))
            d.text((860, 1260), "辩方：25年", font=F_H2, fill=WHITE, anchor="ma",
                   stroke_width=2, stroke_fill=(0, 0, 0))
        R.draw_source(d, "U.S. Attorney's Office, SDNY / The Guardian / NY Post · AP", 1350)
        return img

    # S09 93.060–102.760
    if t < 102.760:
        return scene("doj", CARDS["pg2"], "法院看见了政治动机", "然后： “个人犯罪”",
                     "U.S. Attorney's Office, SDNY / 澎湃·搜狐", hfont=F_H1, h_y=1000)

    # S10 104.400–116.131
    if t < 116.131:
        if t < 112.132:
            img = BASES["body"].copy()
            d = ImageDraw.Draw(img)
            R.draw_caption(d, "现在说这个杀人者")
            card = video_card(VIDS["body"], int(max(0, t - 104.400) * 25))
            R.centered_paste(img, card, 290)
            R.draw_source(d, "Altoona Police Department / AP bodycam", 846)
            R.text_center(d, "他干了什么？", 946, F_H1, fill=WHITE, stroke=3)
        else:
            img = BASES["brian"].copy()
            d = ImageDraw.Draw(img)
            R.draw_caption(d, "开枪：50岁 / 父亲")
            R.centered_paste(img, CARDS["brian"], 290)
            R.draw_source(d, "AP Photo / UnitedHealth Group via AP · 资料图", 850)
            R.text_center(d, "不是革命，不是电影，是杀人", 946, F_H2, fill=WHITE, stroke=3)
        return img

    # S11 116.331–125.774
    if t < 125.774:
        return scene("alj", CARDS["nt10"], "“我绝不是英雄”",
                     "人们对我任何钦佩，都是不恰当、错位的",
                     "Al Jazeera 2026-12-05 / NBC News 2026-12-18", hfont=F_H2, h_y=900)

    # S12 125.928–137.171
    if t < 137.171:
        return scene("ifeng", CARDS["pl1"], "“邪恶的逻辑”",
                     "据美联社报道：他承认自己有不错的医保",
                     "AP / NBC News；凤凰网 · 2026-12-19", hfont=F_H2, h_y=1100)

    # S13 137.340–147.132
    if t < 147.132:
        return scene("ifeng", CARDS["pk1"], "律师说",
                     "不是 UHC 客户；因它是全美最大之一",
                     "Reuters/Star-Advertiser · 2026-12-18 / NY Post / ifeng", hfont=F_H2, h_y=1000)

    # S14 147.276–158.658
    if t < 158.658:
        if t < 152.191:
            img = BASES["nbc"].copy()
            d = ImageDraw.Draw(img)
            R.draw_caption(d, "恨一个行业")
            card = video_card(VIDS["nbc"], int(max(0, t - 147.276) * 25))
            R.centered_paste(img, card, 290)
            R.draw_source(d, "NBC News · 2026-12-18", 846)
            R.text_center(d, "杀一个人", 946, F_H1, fill=WHITE, stroke=3)
        else:
            img = BASES["dark"].copy()
            d = ImageDraw.Draw(img)
            R.draw_caption(d, "这个区别，他后来好像明白了")
            img.paste(CARDS["l1s"], (64, 290), CARDS["l1s"])
            img.paste(CARDS["b1s"], (552, 290), CARDS["b1s"])
            R.draw_source(d, "Al Jazeera / AP · 2026-12", 990)
            R.text_center(d, "喊他英雄的人，还没有", 1090, F_H2, fill=GOLD, stroke=3)
        return img

    # S15 158.796–169.896
    if t < 169.896:
        return scene("pp2", CARDS["pp3"], "遗孀",
                     "“他杀的是布莱恩。”", "BBC / AP / CP24 · 庭审速写", hfont=F_H1, h_y=930)
    return BASES["dark"].copy()


def data_scene(t):
    # S16 171.540–190.761
    if t < 190.761:
        if t < 176.683:
            return scene("alj", CARDS["dyg"], "为什么有人喊他英雄？", "2024.12 YouGov",
                         "Al Jazeera · 2026-12-05 / YouGov 2024-12", hfont=F_H2, h_y=770)
        return yougov_bars(t, 176.683)

    # S17 190.908–210.691
    if t < 210.691:
        if t < 198.460:
            return scene("kff", CARDS["nt09"], "理赔单上的“拒绝”", "KFF 2023",
                         "KFF · 2025-01-27", hfont=R.F_H1, h_y=850)
        return kff_numbers()

    # S18 210.852–220.179
    if t < 220.179:
        return scene("kff", CARDS["dkff"], "先把口径说清楚",
                     "仅 ACA / 2023 / 274计划 / 20州",
                     "KFF · 2025-01-27", hfont=F_H2, h_y=1315)

    # S19 220.320–226.385
    if t < 226.385:
        return ledger(t)

    # S20 226.548–242.732
    if t < 242.732:
        if t < 231.474:
            return big_number_scene("uhg", "UnitedHealth Group · 2024", "4003",
                                    "亿美元营收", "UHG 2024 Results · 集团口径")
        if t < 234.523:
            return big_number_scene("uhg", "UnitedHealth Group · 2024", "323",
                                    "亿美元 营业利润", "UHG 2024 Results · earnings from operations")
        if t < 239.683:
            return big_number_scene("comp", "Brian Thompson · 2023", "1020",
                                    "万美元 总薪酬", "UHG 2024 Proxy · 2023 Summary Compensation Table")
        return scene("dark", CARDS["uhg"], "不是阴谋", "这是商业模式",
                     "UHG 2024 Results / 2024 Proxy · 集团口径")

    # S21 244.368–256.870
    if t < 256.870:
        if t < 250.065:
            return scene("dark", CARDS["uhc"], "美国医保", "不会做人，只会做账",
                         "KFF / UnitedHealthcare 官方 logo")
        img = BASES["dark"].copy()
        d = ImageDraw.Draw(img)
        R.draw_caption(d, "它把健康，写成账")
        rows = [("患者", "消费者"), ("健康", "风险池"), ("不赔", "一行数字")]
        for i, (a, b) in enumerate(rows):
            y = 400 + i * 190
            d.rounded_rectangle((90, y, 990, y + 150), radius=20,
                                fill=(21, 24, 30), outline=(72, 80, 92), width=3)
            d.text((210, y + 76), a, font=F_H2, fill=WHITE, anchor="mm",
                   stroke_width=2, stroke_fill=(0, 0, 0))
            d.text((385, y + 76), "→", font=R.F_H1, fill=MUTED, anchor="mm")
            d.text((540, y + 76), b, font=F_H2, fill=GOLD, anchor="mm",
                   stroke_width=2, stroke_fill=(0, 0, 0))
        R.draw_source(d, "KFF 2023 / UnitedHealthcare 官方 logo / 评论性文字", 1040)
        return img

    # S22 256.870–267.440：快速问答
    if t < 267.440:
        img = BASES["dark"].copy()
        d = ImageDraw.Draw(img)
        R.draw_caption(d, "你问它为什么？")
        if t < 258.571:
            word, color = "为什么不赔？", WHITE
        elif t < 260.084:
            word, color = "条款", GOLD
        elif t < 261.596:
            word, color = "条款谁定的？", WHITE
        elif t < 263.108:
            word, color = "市场", RED
        elif t < 264.027:
            word, color = "监管？", WHITE
        elif t < 264.785:
            word, color = "问责？", WHITE
        else:
            word, color = "那些等消息的人呢？", GOLD
        d.text((W // 2, 700), word, font=f(R.FONT_B, 88), fill=color,
               anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0))
        R.draw_source(d, "KFF / UnitedHealthcare 官网 · 评论性设问", 1250)
        return img

    # S23 267.588–276.148
    if t < 272.288:
        return scene("dark", CARDS["uhctop"], "它最会说的话", "“你自己没选对计划”",
                     "UnitedHealthcare 官网 / KFF", hfont=F_H2, h_y=700)
    return scene("dark", CARDS["uhc"], "一个不为病人服务的医保", "这算什么医保？",
                 "UnitedHealthcare 官方 logo / KFF")


def late_scene(t):
    # S24 277.812–291.332
    if t < 291.332:
        if t < 284.070:
            img = BASES["bbc"].copy()
            d = ImageDraw.Draw(img)
            R.draw_caption(d, "有人把枪手当英雄")
            card = video_card(VIDS["bbc"], int(max(0, t - 277.812) * 25))
            R.centered_paste(img, card, 290)
            R.draw_source(d, "BBC News · 2026-12-19", 846)
            R.text_center(d, "不是支持杀人", 946, F_H2, fill=WHITE, stroke=3)
        else:
            img = BASES["dark"].copy()
            d = ImageDraw.Draw(img)
            R.draw_caption(d, "不是支持杀人：没有说理的地方")
            R.centered_paste(img, CARDS["pl1"], 290)
            R.draw_source(d, "Al Jazeera / BBC / AP", 990)
            R.text_center(d, "≠ 原谅枪声", 1080, F_H1, fill=GOLD, stroke=3)
        return img

    # S25 291.492–305.144
    if t < 305.144:
        if t < 296.412:
            return scene("dark", CARDS["pl4"], "枪手不是英雄", "英雄不是枪法准",
                         "The Guardian · 庭审速写", hfont=F_H2, h_y=940)
        return scene("dark", CARDS["pl7"], "英雄是让普通人不用走到枪口", "一颗子弹 ≠ 一张医保卡",
                     "NBC News / UnitedHealthcare 官方 logo", hfont=F_H2, h_y=940)

    # S26 305.280–319.639
    if t < 319.639:
        if t < 313.380:
            return scene("doj", CARDS["nt02"], "35年5个月", "判的是这个人，不是这套制度",
                         "DOJ / KFF", hfont=F_H2, h_y=900)
        return scene("kff", CARDS["pb1"], "他杀死了一个 CEO", "拒赔，合法地继续",
                     "AP / KFF", hfont=F_H2, h_y=950)

    # S27 319.639–336.579
    if t < 336.579:
        if t < 326.741:
            return scene("g2", CARDS["pg2"], "法官说", "文明社会不能运转",
                         "BBC / The Guardian · 庭审速写", hfont=F_H2, h_y=1000)
        return scene("pp2", CARDS["pp2"], "但另一个问题", "慢性的伤害，谁来审？",
                     "BBC / KFF", hfont=F_H1, h_y=940)

    # S28 338.220–354.077
    if t < 354.077:
        if t < 349.672:
            return scene("uhg", CARDS["uhg"], "不是“文化霸权衰落”", "内部矛盾 / 金融资本阶段的病",
                         "UHG 2024 Results / Proxy / 评论", hfont=F_H2, h_y=900)
        img = BASES["dark"].copy()
        d = ImageDraw.Draw(img)
        R.draw_caption(d, "资本主义进入金融资本阶段后的病")
        words = ["医疗金融化", "健康被定价", "风险个人化"]
        for i, word in enumerate(words):
            d.rounded_rectangle((90, 400 + i * 190, 990, 550 + i * 190), radius=24,
                                fill=(22, 25, 31), outline=(78, 86, 98), width=3)
            d.text((W // 2, 500 + i * 190), word, font=F_H1, fill=WHITE,
                   anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0))
        R.draw_source(d, "UHG 2024 Results / Proxy / 评论性文字", 1050)
        return img

    # S29 354.077–363.115
    if t < 363.115:
        return scene("g2", CARDS["dojheader"], "国家用刑律审判个人暴力", "制度性伤害，留在法庭之外",
                     "U.S. Department of Justice / USAO SDNY / KFF", hfont=F_H2, h_y=760)

    # S30 363.115–375.140
    if t < 369.414:
        img = BASES["dark"].copy()
        d = ImageDraw.Draw(img)
        R.draw_caption(d, "舆论场把它改写成两个故事")
        img.paste(CARDS["nt05s"], (55, 270), CARDS["nt05s"])
        img.paste(CARDS["nt10s"], (555, 270), CARDS["nt10s"])
        img.paste(CARDS["nt11s"], (55, 510), CARDS["nt11s"])
        img.paste(CARDS["nt14s"], (555, 510), CARDS["nt14s"])
        d.rounded_rectangle((90, 850, 500, 1000), radius=20,
                            fill=(28, 30, 36), outline=(95, 100, 110), width=3)
        d.rounded_rectangle((580, 850, 990, 1000), radius=20,
                            fill=(36, 25, 25), outline=RED, width=3)
        d.text((295, 925), "疯子杀人", font=F_H2, fill=WHITE, anchor="mm")
        d.text((785, 925), "英雄复仇", font=F_H2, fill=RED, anchor="mm")
        R.draw_source(d, "澎湃·搜狐 / Al Jazeera / Star-Advertiser / 腾讯新闻", 1090)
        return img

    if t < 375.140:
        return scene("dark", CARDS["uhc"], "但没人问", "拒赔单，为什么不上被告席？",
                     "UnitedHealthcare 官方 logo / 评论", hfont=F_H2, h_y=760)

    # S31 375.300–386.100
    if t < 386.100:
        img = BASES["dark"].copy()
        d = ImageDraw.Draw(img)
        R.draw_caption(d, "真正的答案：不是再出现一个枪手")
        words = ["公共医疗", "监管", "透明", "问责"]
        for i, word in enumerate(words):
            x = 90 + (i % 2) * 470
            y = 380 + (i // 2) * 360
            d.rounded_rectangle((x, y, x + 430, y + 290), radius=24,
                                fill=(22, 25, 31), outline=(95, 102, 114), width=3)
            d.text((x + 215, y + 145), word, font=f(R.FONT_B, 58), fill=WHITE,
                   anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0))
        R.draw_source(d, "评论性文字 / KFF、DOJ 官方标识作来源提示", 1230)
        return img
    return BASES["dark"].copy()


def final_scene(t):
    # S32 387.756–404.152
    if t < 404.152:
        if t < 394.555:
            return scene("sohu", CARDS["nt05"], "不能只当美国笑话", "先看美国，再看镜子",
                         "澎湃/搜狐 · 2026-12-19", hfont=F_H2, h_y=850)
        return scene("tencent", CARDS["nt14"], "拿它当镜子", "市场 vs 公益 / 利润 vs 生命",
                     "腾讯新闻 · 2026-12-19 / 评论", hfont=F_H2, h_y=850)

    # S33 404.152–410.828
    if t < 410.828:
        img = BASES["ifeng"].copy()
        d = ImageDraw.Draw(img)
        R.draw_caption(d, "谁说了算？")
        qs = ["谁说了算？", "谁有权说“不赔”？", "普通人有没有申诉、追问、改变的空间？"]
        for i, q in enumerate(qs):
            d.rounded_rectangle((80, 380 + i * 300, 1000, 620 + i * 300), radius=24,
                                fill=(21, 24, 30), outline=(82, 90, 102), width=3)
            d.text((W // 2, 500 + i * 300), q, font=f(R.FONT_B, 46), fill=WHITE,
                   anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0))
        R.draw_source(d, "凤凰网 / 腾讯新闻 / KFF", 1340)
        return img

    # S34 410.828–421.224
    if t < 421.224:
        if t < 414.089:
            img = BASES["cbs"].copy()
            d = ImageDraw.Draw(img)
            R.draw_caption(d, "今天的纽约")
            card = video_card(VIDS["cbs"], int(max(0, t - 410.828) * 25))
            R.centered_paste(img, card, 290)
            R.draw_source(d, "CBS News · 2025-12-05 / 监控画面（避开枪击瞬间）", 846)
            R.text_center(d, "医疗、教育、养老：可以引入市场", 946, F_H2, fill=WHITE, stroke=3)
        elif t < 416.332:
            img = BASES["dark"].copy()
            d = ImageDraw.Draw(img)
            R.draw_caption(d, "医疗、教育、养老")
            R.text_center(d, "不能交给利润最大化", 700, F_H2, fill=RED, stroke=3)
            R.draw_source(d, "CBS News / 评论性文字", 1100)
        else:
            img = BASES["dark"].copy()
            d = ImageDraw.Draw(img)
            R.draw_caption(d, "否则")
            R.text_center(d, "今天纽约的枪声", 620, F_H1, fill=RED, stroke=4)
            R.text_center(d, "明天，别处的愤怒", 870, F_H1, fill=GOLD, stroke=4)
            R.draw_source(d, "CBS News / 评论性文字", 1120)
        return img

    # S35 421.380–434.167
    if t < 434.167:
        if t < 429.616:
            return scene("g2", CARDS["pg2"], "法官说", "文明社会不能让当街枪杀被叫好",
                         "BBC / AP / The Guardian", hfont=F_H2, h_y=1000)
        return scene("kff", CARDS["pp2"], "但也不能", "让一张“不赔”的纸，把人逼到墙角",
                     "KFF / AP", hfont=F_H2, h_y=950)

    # S36 434.367–444.315
    if t < 439.632:
        img = BASES["dark"].copy()
        d = ImageDraw.Draw(img)
        R.draw_caption(d, "枪手不是英雄；布莱恩不是符号")
        img.paste(CARDS["l1s"], (64, 290), CARDS["l1s"])
        img.paste(CARDS["b1s"], (552, 290), CARDS["b1s"])
        d.text((290, 900), "不是英雄", font=F_H2, fill=RED, anchor="ma",
               stroke_width=3, stroke_fill=(0, 0, 0))
        d.text((760, 900), "不是符号", font=F_H2, fill=WHITE, anchor="ma",
               stroke_width=3, stroke_fill=(0, 0, 0))
        R.draw_source(d, "Al Jazeera / AP / The Guardian", 990)
        R.text_center(d, "那套账，还没有受审", 1090, F_H1, fill=GOLD, stroke=3)
    else:
        img = BASES["dark"].copy()
        d = ImageDraw.Draw(img)
        R.draw_caption(d, "法庭判了一个枪手")
        img.paste(CARDS["uhc"], ((W - CARDS["uhc"].width) // 2, 380), CARDS["uhc"])
        R.text_center(d, "美国医保的账，还在营业", 880, F_H1, fill=WHITE, stroke=4)
        R.draw_source(d, "UnitedHealthcare 官方 logo / 评论", 1080)
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--render", action="store_true")
    args = ap.parse_args()
    if not args.preview and not args.render:
        ap.print_help()
        return

    TMP.mkdir(exist_ok=True)
    preview_dir = TMP / "preview"
    frames_dir = TMP / "frames"
    if args.preview:
        preview_dir.mkdir(exist_ok=True)
    if args.render and frames_dir.exists():
        shutil.rmtree(frames_dir)
    if args.render:
        frames_dir.mkdir()

    # 视频片段
    cbs = extract_clip(CASE_DIR / "videos/04_cbs_surveillance_20251205.mp4", 13.0, 4.0, TMP / "cbs_frames")
    bbc = extract_clip(CASE_DIR / "videos/01_bbc_sentencing_20261219.mp4", 20.0, 6.4, TMP / "bbc_frames")
    nbc = extract_clip(CASE_DIR / "videos/02_nbc_sentencing_20261218.mp4", 0.0, 5.2, TMP / "nbc_frames")
    body = extract_clip(CASE_DIR / "videos/03_arrest_bodycam_2024-12-09.mp4", 0.0, 12.0, TMP / "body_frames")
    globals()["VIDS"] = {"cbs": cbs, "bbc": bbc, "nbc": nbc, "body": body}

    # 背景
    bases = {
        "cbs": R.prepare_base(cbs[0]),
        "bbc": R.prepare_base(bbc[0]),
        "nbc": R.prepare_base(nbc[0]),
        "body": R.prepare_base(body[0]),
        "brian": R.prepare_base(CASE_DIR / "people/brian_thompson/ap_unitedhealth_undated.jpg"),
        "doj": R.prepare_base(CASE_DIR / "news/full/02_www.justice.gov_full.png"),
        "doj3": R.prepare_base(CASE_DIR / "news/full/03_www.justice.gov_full.png"),
        "pl5": R.prepare_base(CASE_DIR / "people/luigi_mangione/guardian_20261218_sketch_mother.jpg"),
        "pp2": R.prepare_base(CASE_DIR / "people/paulette_thompson/guardian_20261218_sketch.jpg"),
        "pb1": R.prepare_base(CASE_DIR / "people/brian_thompson/ap_unitedhealth_undated.jpg"),
        "dark": R.prepare_base(),
        "sohu": R.prepare_base(CASE_DIR / "news/full/05_www.sohu.com_full.png"),
        "g2": R.prepare_base(CASE_DIR / "people/margaret_garnett/guardian_20261218_sketch.jpg"),
        "kff": R.prepare_base(CASE_DIR / "news/full/09_www.kff.org_full.png"),
        "alj": R.prepare_base(CASE_DIR / "news/full/10_www.aljazeera.com_full.png"),
        "ifeng": R.prepare_base(CASE_DIR / "news/full/12_news.ifeng.com_full.png"),
        "tencent": R.prepare_base(CASE_DIR / "news/full/14_news.qq.com_full.png"),
        "uhg": R.prepare_base(CASE_DIR / "data/uhg_2024_revenue_operating.png"),
        "comp": R.prepare_base(CASE_DIR / "data/thompson_2023_compensation.png"),
    }
    globals()["BASES"] = bases

    # 卡片
    cards = {
        "brian": image_card("people/brian_thompson/ap_unitedhealth_undated.jpg", 900, 506),
        "pb1": image_card("people/brian_thompson/ap_unitedhealth_undated.jpg", 900, 506),
        "l5": image_card("people/luigi_mangione/guardian_20261218_sketch_mother.jpg", 900, 506),
        "pp2": image_card("people/paulette_thompson/guardian_20261218_sketch.jpg", 900, 506),
        "pp3": image_card("people/paulette_thompson/cp24_20261218_sketch.jpg", 900, 506),
        "pl1": image_card("people/luigi_mangione/aljazeera_20260811.jpg", 900, 675),
        "pl2": image_card("people/luigi_mangione/sohu_20261219.png", 900, 600),
        "pl4": image_card("people/luigi_mangione/guardian_20261218_sketch.jpg", 900, 600),
        "pl7": image_card("people/luigi_mangione/nbc_20261218_perp_walk.jpg", 900, 506),
        "pg1": image_card("people/margaret_garnett/brooklynpaper_2023_schumer.jpg", 900, 600),
        "pg2": image_card("people/margaret_garnett/guardian_20261218_sketch.jpg", 900, 600),
        "pk1": image_card("people/karen_friedman_agnifilo/nypost_20261218.jpg", 900, 600),
        "pd1": image_card("people/dominic_gentile/guardian_20261218_sketch.jpg", 900, 600),
        "l1s": image_card("people/luigi_mangione/aljazeera_20260811.jpg", 430, 560),
        "b1s": image_card("people/brian_thompson/ap_unitedhealth_undated.jpg", 430, 560),
        "nt02": title_card("news/title/02_www.justice.gov_title.png"),
        "nt03": title_card("news/title/03_www.justice.gov_title.png"),
        "nt05": title_card("news/title/05_www.sohu.com_title.png"),
        "nt09": title_card("news/title/09_www.kff.org_title.png"),
        "nt10": title_card("news/title/10_www.aljazeera.com_title.png"),
        "nt11": title_card("news/title/11_www.staradvertiser.com_title.png"),
        "nt14": title_card("news/title/14_news.qq.com_title.png"),
        "nt05s": title_card("news/title/05_www.sohu.com_title.png", width=440),
        "nt10s": title_card("news/title/10_www.aljazeera.com_title.png", width=440),
        "nt11s": title_card("news/title/11_www.staradvertiser.com_title.png", width=440),
        "nt14s": title_card("news/title/14_news.qq.com_title.png", width=440),
        "dyg": image_card("data/yougov_2024_poll.png", 900, 367),
        "dkff": image_card("data/kff_2023_denial_data.png", 900, 917),
        "uhc": R.make_logo_print(CASE_DIR / "entities/unitedhealthcare_logo.png", width=560, pad=22),
        "uhg": R.make_logo_print(CASE_DIR / "entities/unitedhealth_group_logo_only.png", width=560, pad=22),
        "kfflogo": R.make_logo_print(CASE_DIR / "entities/kff_logo.png", width=420, pad=18),
        "dojheader": image_card("entities/doj_sdny_header.png", 900, 313),
        "pd1s": small_card("people/dominic_gentile/guardian_20261218_sketch.jpg", 220),
        "pk1s": small_card("people/karen_friedman_agnifilo/nypost_20261218.jpg", 220),
    }
    # UHC 官网顶部无弹窗区
    uhc_site = Image.open(CASE_DIR / "entities/uhc_website.png").convert("RGB").crop((0, 0, 2160, 650))
    cards["uhctop"] = R.make_print(uhc_site, 900, 271)
    globals()["CARDS"] = cards

    # 字幕缓存（138 条）
    sub_cache = {}
    for a, b, text in R.SRT_CUES:
        panel = Image.new("RGBA", (W, 300), (0, 0, 0, 0))
        d = ImageDraw.Draw(panel)
        d.rounded_rectangle((22, 14, W - 22, 286), radius=26, fill=(5, 7, 10, 188))
        fnt = R.F_SUB if len(text) <= 34 else R.F_SUB_SM
        lines = R.wrap_text(text, fnt, 940)
        lh = int(fnt.size * 1.36)
        total_h = len(lines) * lh
        y0 = 14 + (272 - total_h) // 2
        for i, line in enumerate(lines):
            d.text((W // 2, y0 + i * lh), line, font=fnt, fill=(250, 250, 248),
                   anchor="ma", stroke_width=3, stroke_fill=(0, 0, 0))
        sub_cache[(a, b)] = panel
    globals()["SUBS"] = sub_cache

    # 章节
    chapters = [
        (0.000000, 51.263000, 1, "法庭"),
        (51.263000, 102.760000, 2, "先把判决说清楚"),
        (102.760000, 169.896000, 3, "这个杀人者"),
        (169.896000, 242.732000, 4, "为什么有人喊英雄"),
        (242.732000, 276.148000, 5, "只会做账"),
        (276.148000, 336.579000, 6, "不是英雄"),
        (336.579000, 386.100000, 7, "内部矛盾"),
        (386.100000, 447.200000, 8, "镜子"),
    ]
    transitions = [
        (51.263, 52.920, 2, "先把判决说清楚", "doj"),
        (102.760, 104.400, 3, "这个杀人者", "bbc"),
        (169.896, 171.540, 4, "为什么有人喊英雄", "alj"),
        (242.732, 244.368, 5, "只会做账", "sohu"),
        (276.148, 277.812, 6, "不是英雄", "g2"),
        (336.579, 338.220, 7, "内部矛盾", "doj"),
        (386.100, 387.756, 8, "镜子", "tencent"),
    ]
    transition_images = {}
    for a, b, no, name, key in transitions:
        img = bases[key].copy()
        d = ImageDraw.Draw(img)
        d.text((W // 2, 700), f"{no:02d}", font=f(R.FONT_NUM, 230), fill=RED,
               anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0))
        d.text((W // 2, 950), name, font=f(R.FONT_B, 76), fill=WHITE,
               anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0))
        d.line([(260, 1050), (820, 1050)], fill=GOLD, width=6)
        transition_images[no] = img
    globals()["TRANSITIONS"] = (transitions, transition_images)
    globals()["CHAPTERS"] = chapters

    # 结束卡
    end_img = bases["dark"].copy()
    ed = ImageDraw.Draw(end_img)
    ed.text((W // 2, 700), "判了 35 年", font=f(R.FONT_B, 110), fill=WHITE,
            anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0))
    ed.text((W // 2, 870), "美国医保还没学会做人", font=f(R.FONT_B, 64), fill=GOLD,
            anchor="mm", stroke_width=3, stroke_fill=(0, 0, 0))
    ed.line([(280, 960), (800, 960)], fill=RED, width=5)
    ed.text((W // 2, 1060), "素材来源：DOJ / AP / BBC / CBS / NBC / The Guardian / KFF / UHG / 澎湃·搜狐 / 腾讯 / 凤凰",
            font=f(R.FONT_R, 24), fill=MUTED, anchor="mm")
    ed.text((W // 2, 1120), "完整版 · 7:27", font=f(R.FONT_R, 24), fill=MUTED, anchor="mm")
    globals()["END_IMG"] = end_img

    # 预览
    if args.preview:
        times = [0.5, 6, 10, 14.5, 18, 21, 24, 27, 31.5, 36, 40, 45, 49, 53, 57, 61,
                 66, 70, 74, 78, 81, 84, 88, 94, 100, 106, 112, 118, 124, 130, 136,
                 142, 147, 153, 159, 165, 171, 177, 183, 189, 195, 202, 208, 214,
                 220, 226, 232, 238, 245, 251, 258, 264, 270, 276, 282, 288, 294,
                 300, 306, 312, 318, 324, 330, 336, 342, 348, 354, 360, 366, 372,
                 378, 384, 390, 396, 402, 408, 414, 415, 420, 426, 432, 438, 444, 446]
        thumbs = []
        for t in times:
            im = compose(t)
            im.save(preview_dir / f"t{t:06.3f}.png")
            thumbs.append((t, im))
        cols = 4
        rows = math.ceil(len(thumbs) / cols)
        tw, th = 270, 480
        sheet = Image.new("RGB", (cols * tw, rows * (th + 26)), (32, 32, 32))
        sd = ImageDraw.Draw(sheet)
        for i, (t, im) in enumerate(thumbs):
            thumb = im.resize((tw, th), Image.Resampling.LANCZOS)
            x, yy = (i % cols) * tw, (i // cols) * (th + 26)
            sheet.paste(thumb, (x, yy))
            sd.text((x + 4, yy + th + 4), f"{t:.1f}s", fill=(255, 255, 255))
        sheet.save(TMP / "preview_contact.jpg", quality=90)
        print("preview", TMP / "preview_contact.jpg")
        return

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
    print("frames", total, "encoding", flush=True)
    cmd = [
        R.FFMPEG, "-y", "-hide_banner", "-loglevel", "warning",
        "-framerate", str(FPS), "-i", str(frames_dir / "f%05d.jpg"),
        "-i", str(R.AUDIO), "-t", str(DUR),
        "-vf", "scale=in_range=full:out_range=limited,format=yuv420p",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-color_range", "tv",
        "-crf", "20", "-preset", "medium", "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart", str(OUT),
    ]
    subprocess.run(cmd, check=True)
    print("done", OUT, OUT.stat().st_size)


if __name__ == "__main__":
    main()
