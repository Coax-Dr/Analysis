#!/usr/bin/env python3
"""v2：劲牌「减时不减员」· 新闻调查感（3:53，五镜）

输入：Audio\2026-12-17_劲牌减时加薪\v4min_word\{字幕_v4min.srt, 配音_成品_v4min.wav}
输出：Video\2026-12-17_劲牌减时加薪\劲牌减时加薪_v2.mp4
"""
import argparse, bisect, math, os, pathlib, re, subprocess, sys, time
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
FPS = 25
CASE = "2026-12-17_劲牌减时加薪"
BASE = pathlib.Path(r"D:\Model\Analysis")
AUDIO = BASE / "Audio" / CASE / "v4min_word" / "配音_成品_v4min.wav"
SRT = BASE / "Audio" / CASE / "v4min_word" / "字幕_v4min.srt"
OUTDIR = BASE / "Video" / CASE
ASSET = OUTDIR / "entities"
FFMPEG = os.path.join(os.environ["TEMP"], "fflib", "imageio_ffmpeg", "binaries",
                      "ffmpeg-win-x86_64-v9.0.2.exe")
DUR = 233.59146875

BG_TOP = (10, 13, 18)
BG_BOT = (14, 18, 26)
WHITE = (238, 241, 246)
MUTED = (140, 152, 168)
DIM = (78, 90, 106)
ACCENT = (255, 200, 87)
RED = (214, 76, 58)
RED2 = (255, 110, 90)
LINE = (36, 46, 62)
CARD = (15, 20, 30)
CARD_LINE = (40, 52, 70)
PAPER = (238, 232, 220)
INK = (28, 26, 24)

F_B = "C:/Windows/Fonts/msyhbd.ttc"
F_R = "C:/Windows/Fonts/msyh.ttc"
F_SERIFB = "C:/Windows/Fonts/STZHONGS.TTF"
F_SERIF = "C:/Windows/Fonts/STSONG.TTF"
F_NUM = "C:/Windows/Fonts/bahnschrift.ttf"

_fonts = {}
def font(path, size):
    key = (path, size)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(path, size)
    return _fonts[key]

def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3

# ---------------- SRT ----------------
def parse_srt(p):
    cues = []
    for b in p.read_text(encoding="utf-8").strip().split("\n\n"):
        L = b.splitlines()
        if len(L) < 3:
            continue
        m = re.search(r"(\d+):(\d+):(\d+),(\d+) --> (\d+):(\d+):(\d+),(\d+)", L[1])
        if not m:
            continue
        g = list(map(int, m.groups()))
        s = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
        e = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
        cues.append({"i": int(L[0]), "s": s, "e": e, "t": "".join(L[2:]).strip()})
    return cues

CUES = parse_srt(SRT)

def cue(sub, after=0.0):
    for c in CUES:
        if sub in c["t"] and c["s"] >= after - 0.01:
            return c["s"]
    raise SystemExit("anchor not found: " + sub)

A_QUOTE = cue("可同一场会上")
A_BIG11 = cue("红利还没来，钱先发了")
A_MONEYQ = cue("那这笔钱，是从哪来的")
A2 = cue("先算一笔账")
A_BASE = cue("再看底子")
A_AI = cue("至于 AI 那笔账")
A_AI_HW = cue("跟华为合作的 AI 智能排线")
A_AI_20 = cue("预计能减少两成人力成本")
A_AI_EXP = cue("是预计，不是已经省下")
A_SO = cue("所以这钱")
A_FOUND = cue("是企业的底子，先掏出来的")
A_BRAND = cue("这次宣布，本身就是一次品牌事件")
A3 = cue("那为什么能刷屏")
A_WHY = cue("因为它撞上了你心里")
A_HOT = cue("这两年，AI 上热搜")
A_WORDS = cue("替代、裁员、优化")
A_REVERSE = cue("现在有一家公司反着来")
A_WORK = cue("还减工时")
A_PYQ = cue("员工在朋友圈写")
A_NOTJP = cue("说白了，大家看的不是劲牌")
A_CHOICE = cue("自己老板不会做的选择")
A_ADS = cue("也有人说")
A_HALF = cue("这话我认一半")
A_YES = cue("认的是")
A_NO = cue("不认的是")
A4 = cue("那这样的好事")
A_GATES = cue("三道门槛")
A_GATE1 = cue("钱：")
A_GATE2 = cue("股东：")
A_GATE3 = cue("意愿：")
A_CAN = cue("老板能定，也能改")
A_SPECIAL = cue("所以这更像一个特例")
A5 = cue("那我的判断")
A_J1 = cue("第一条")
A_J1B = cue("是企业底子、自愿")
A_J2 = cue("第二条")
A_J2B = cue("能跟进的")
A_80 = cue("我给这两条")
A_ANTI = cue("反证是什么")
A_IF = cue("如果明年")
A_WRONG = cue("那我判断错了")
A_HOLD = cue("这话搁这儿")
A_LASTQ = cue("最后，还有一个问题")
A_EFF = cue("AI 提高效率", A_LASTQ)
A_WHOSE = cue("省下来的时间和成本，归谁")
A_CONSC = cue("不该靠一个老板的良心")
A_SYSTEM = cue("要靠工时、社保、分配")
A_SAMPLE = cue("劲牌给了一个好样本")
A_NOTANS = cue("但样本，不是答案")
A_NEXT = cue("下次听到")
A_ENDQ = cue("你也可以多问一句")

# ---------------- 背景 / 顶栏 ----------------
def build_bg():
    img = Image.new("RGB", (W, H), BG_TOP)
    d = ImageDraw.Draw(img)
    for y in range(H):
        k = y / H
        d.line([(0, y), (W, y)], fill=(
            int(BG_TOP[0] + (BG_BOT[0] - BG_TOP[0]) * k),
            int(BG_TOP[1] + (BG_BOT[1] - BG_TOP[1]) * k),
            int(BG_TOP[2] + (BG_BOT[2] - BG_TOP[2]) * k)))
    for x in range(0, W + 1, 120):
        d.line([(x, 0), (x, H)], fill=(19, 24, 33))
    for y in range(0, H + 1, 120):
        d.line([(0, y), (W, y)], fill=(19, 24, 33))
    return img

BG = build_bg()
MAIN_TOP = 196
MAIN_BOT = 1460

CHAPTERS = [("例外", 0.0), ("算账", A2), ("对照", A3), ("门槛", A4), ("判断", A5)]
def build_header_layers():
    layers = []
    try:
        logo = Image.open(ASSET / "logo_jinpai.png").convert("RGBA")
        logo.thumbnail((40, 40), Image.LANCZOS)
    except Exception:
        logo = None
    for cur in range(len(CHAPTERS)):
        layer = Image.new("RGBA", (W, 200), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        if logo is not None:
            layer.paste(logo, (84, 56), logo)
        d.rounded_rectangle([132, 58, 210, 94], radius=6, fill=RED + (255,))
        d.text((171, 76), "调查", font=font(F_B, 22), fill=WHITE + (255,), anchor="mm")
        d.text((224, 62), "劲牌「减时不减员」", font=font(F_SERIFB, 30), fill=WHITE + (255,))
        # chapter rail
        x = 84
        for i, (name, _) in enumerate(CHAPTERS):
            lab = f"0{i + 1} {name}"
            f = font(F_B, 22) if i == cur else font(F_R, 22)
            col = ACCENT if i == cur else DIM
            d.text((x, 122), lab, font=f, fill=col + (255,))
            x += d.textlength(lab, font=f) + 26
        d.line([(84, 166), (996, 166)], fill=LINE + (255,), width=2)
        if cur == 0:
            d.line([(84, 166), (84 + 150, 166)], fill=ACCENT + (255,), width=2)
        layer.save  # no-op
        layers.append(layer)
    return layers

HEADERS = build_header_layers()

def chapter_index(t):
    idx = 0
    for i, (_, s) in enumerate(CHAPTERS):
        if t >= s:
            idx = i
    return idx

def reset(img):
    img.paste(BG.crop((0, MAIN_TOP, W, MAIN_BOT)), (0, MAIN_TOP))
    return ImageDraw.Draw(img)

# ---------------- 通用小件 ----------------
def card(d, box, fill=CARD, outline=CARD_LINE, radius=18, width=2):
    d.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)

def src(d, x, y, text, size=20, color=MUTED):
    d.text((x, y), text, font=font(F_R, size), fill=color)

def kicker(d, text):
    d.rectangle([84, 216, 96, 228], fill=ACCENT)
    d.text((108, 204), text, font=font(F_B, 24), fill=MUTED)

def title(d, text, size=46):
    d.text((84, 240), text, font=font(F_SERIFB, size), fill=WHITE)

def para(d, x, y, text, f, fill, maxw=880, lh=None):
    lh = lh or int(f.size * 1.5)
    cur = ""
    yy = y
    for ch in text:
        if f.getlength(cur + ch) > maxw and cur:
            d.text((x, yy), cur, font=f, fill=fill)
            yy += lh
            cur = ch
        else:
            cur += ch
    if cur:
        d.text((x, yy), cur, font=f, fill=fill)
    return yy + lh

def strike(d, x, y, text, f, color):
    d.text((x, y), text, font=f, fill=color)
    w = f.getlength(text)
    d.line([(x - 4, y + f.size * 0.55), (x + w + 4, y + f.size * 0.55)], fill=RED + (255,), width=4)

# ---------------- 镜 01 ----------------
PHOTO = Image.open(ASSET / "现场_早会PPT.jpg").convert("RGB")
PHOTO_W = 940
PHOTO_H = int(PHOTO.height * PHOTO_W / PHOTO.width)
PHOTO = PHOTO.resize((PHOTO_W, PHOTO_H), Image.LANCZOS)

def s1_p1(img, d, t):
    # 现场照片
    if t >= 0.7:
        y = 250
        d.rounded_rectangle([68, y - 4, 68 + PHOTO_W + 4, y + PHOTO_H + 4], radius=10,
                            fill=(32, 38, 50))
        img.paste(PHOTO, (70, y))
        d.line([(70, y + PHOTO_H + 26), (240, y + PHOTO_H + 26)], fill=RED, width=3)
        d.text((256, y + PHOTO_H + 12), "劲牌早会现场 PPT｜图源：极目新闻 · 2026-12-17",
               font=font(F_R, 22), fill=MUTED)
    # 三项决定
    if t >= 3.57:
        d.text((84, 838), "三项决定", font=font(F_SERIFB, 34), fill=WHITE)
        d.line([(84, 890), (996, 890)], fill=LINE, width=2)
    rows = [(5.25, "4.5", "天 / 周", "全员每周四天半"),
            (9.15, "6,000", "元 / 年", "全员涨薪，含退休员工"),
            (11.85, "0", "裁员", "人员总量，只增不减")]
    for i, (t0, num, unit, label) in enumerate(rows):
        if t >= t0:
            y = 908 + i * 108
            d.rectangle([84, y + 10, 90, y + 66], fill=RED)
            fnum = font(F_NUM, 66)
            d.text((104, y), num, font=fnum, fill=ACCENT)
            w = fnum.getlength(num)
            d.text((104 + w + 8, y + 22), unit, font=font(F_B, 28), fill=ACCENT)
            d.text((430, y + 18), label, font=font(F_B, 30), fill=WHITE)
            d.line([(84, y + 88), (996, y + 88)], fill=(28, 36, 50), width=1)
    if t >= 16.32:
        d.text((84, 1270), "劲牌 · 保健酒 · 1.7 万余名员工", font=font(F_SERIFB, 34), fill=WHITE)
        src(d, 84, 1330, "来源：湖北日报 2026-12-17（公告）；极目新闻 2026-12-17（现场 PPT）")

def s1_p2(img, d, t):
    # 深色遮罩＋纸卡
    img.paste(BG.crop((0, MAIN_TOP, W, MAIN_BOT)), (0, MAIN_TOP))
    d.rectangle([0, MAIN_TOP, W, MAIN_BOT], fill=(9, 11, 16))
    d.rounded_rectangle([134, 300, 974, 1304], radius=6, fill=(0, 0, 0))
    d.rounded_rectangle([120, 286, 960, 1290], radius=6, fill=PAPER)
    d.rectangle([120, 286, 960, 300], fill=RED)
    d.text((164, 350), "同一场早会 · 另一句话", font=font(F_B, 26), fill=(120, 80, 60))
    d.rounded_rectangle([790, 330, 926, 392], radius=4, outline=RED, width=3)
    d.text((858, 361), "原话", font=font(F_B, 24), fill=RED, anchor="mm")
    f1 = font(F_SERIFB, 62)
    d.text((164, 460), "公司已应用 AI，", font=f1, fill=INK)
    d.text((164, 560), "但相关红利，", font=f1, fill=INK)
    # 荧光笔
    d.rounded_rectangle([154, 646, 600, 746], radius=8, fill=(255, 205, 165))
    d.text((164, 660), "还没有显现。", font=f1, fill=INK)
    if t >= 26.64:
        d.text((164, 860), "这次，是让员工「提前享受」。", font=font(F_SERIF, 44), fill=(52, 46, 38))
    d.line([(164, 1030), (916, 1030)], fill=(190, 182, 168), width=2)
    d.text((164, 1060), "—— 劲牌 12·17 早会发言人", font=font(F_B, 26), fill=(72, 64, 52))
    d.text((164, 1110), "来源：新黄河 · 2026-12-17", font=font(F_R, 23), fill=(120, 108, 88))
    d.text((164, 1180), "「AI 红利还没来，钱先发了。」", font=font(F_SERIF, 30), fill=(140, 120, 96))

def s1_p3(img, d, t):
    d.text((540, 600), "红利还没来，", font=font(F_SERIFB, 100), fill=WHITE, anchor="mm")
    d.text((540, 760), "钱先发了。", font=font(F_SERIFB, 100), fill=ACCENT, anchor="mm")
    d.line([(300, 852), (780, 852)], fill=RED, width=5)
    if t >= A_MONEYQ:
        d.text((540, 1010), "那这笔钱，是从哪来的？", font=font(F_SERIF, 62), fill=WHITE, anchor="mm")
        d.text((540, 1120), "—— 先别急着感动，先算账", font=font(F_R, 28), fill=MUTED, anchor="mm")

def scene1(img, d, t):
    if t < A_QUOTE:
        d = reset(img); s1_p1(img, d, t)
    elif t < A_BIG11:
        s1_p2(img, d, t)
    else:
        d = reset(img); s1_p3(img, d, t)

# ---------------- 镜 02 算账 ----------------
def s2_p1(img, d, t):
    kicker(d, "02 算账")
    title(d, "一亿零二百万，怎么来的")
    card(d, [84, 330, 996, 620], radius=22)
    if t >= 37.53:
        d.text((540, 440), "1.7 万名员工  ×  6,000 元 / 年", font=font(F_B, 46), fill=WHITE, anchor="mm")
    if t >= 40.98:
        p = ease((t - 40.98) / 1.1)
        val = 1.02 * p
        num = f"{val:.2f}"; cn = " 亿元 / 年"
        f1 = font(F_NUM, 76); f2 = font(F_SERIFB, 52)
        w1 = f1.getlength(num); w2 = f2.getlength(cn)
        x0 = 540 - (w1 + w2) / 2
        d.text((x0, 545), num, font=f1, fill=ACCENT, anchor="lm")
        d.text((x0 + w1, 545), cn, font=f2, fill=ACCENT, anchor="lm")
    # bars
    if t >= 42.78:
        d.text((84, 690), "2025 年营收", font=font(F_B, 26), fill=MUTED)
        num = "137"; cn = " 亿元"
        f1 = font(F_NUM, 40); f2 = font(F_B, 28)
        xr = 996 - f2.getlength(cn)
        d.text((xr, 686), num, font=f1, fill=WHITE, anchor="ra")
        d.text((xr + 4, 694), cn, font=f2, fill=WHITE, anchor="la")
        p = ease((t - 42.78) / 1.0)
        d.rounded_rectangle([84, 736, 84 + int(840 * p), 774], radius=10, fill=(70, 88, 112))
    if t >= 46.74:
        d.text((84, 810), "这次新增支出", font=font(F_B, 26), fill=MUTED)
        num = "1.02"; cn = " 亿元"
        f1 = font(F_NUM, 40); f2 = font(F_B, 28)
        xr = 996 - f2.getlength(cn)
        d.text((xr, 806), num, font=f1, fill=ACCENT, anchor="ra")
        d.text((xr + 4, 814), cn, font=f2, fill=ACCENT, anchor="la")
        d.rounded_rectangle([84, 856, 84 + 8, 894], radius=3, fill=RED)
        d.text((124, 842), "占营收 不到 1%", font=font(F_B, 40), fill=RED2)
    src(d, 84, 1000, "1.02 亿元为记者按人头测算，非公司公告｜来源：新黄河 2026-12-17；137 亿元：金羊网 2026-12-17", 20)

def s2_p2(img, d, t):
    kicker(d, "再看底子")
    title(d, "它凭什么敢")
    cards = [
        (51.78, "非上市", "不用面对资本市场的业绩要求", "21世纪经济报道"),
        (56.64, "民主投票", "减时方案内部投票，四天半票数最高", "极目新闻"),
        (62.07, "保健酒龙头", "2025 销售收入 +10.8% · 员工平均薪资 +10%", "新黄河"),
        (67.56, "老员工多", "二三十年的一大把", "21世纪经济报道"),
    ]
    for i, (t0, head, body, source) in enumerate(cards):
        if t >= t0:
            x0 = 84 if i % 2 == 0 else 556
            y0 = 360 if i < 2 else 760
            card(d, [x0, y0, x0 + 440, y0 + 330], radius=20)
            d.text((x0 + 30, y0 + 34), head, font=font(F_SERIFB, 42), fill=ACCENT)
            para(d, x0 + 30, y0 + 120, body, font(F_R, 28), WHITE, maxw=380, lh=44)
            src(d, x0 + 30, y0 + 280, "来源：" + source, 20, DIM)
    src(d, 84, 1180, "来源：21世纪经济报道、极目新闻、新黄河（均为 2026-12-17）", 20)

def s2_p3(img, d, t):
    kicker(d, "AI 那笔账")
    title(d, "公开材料里，只有一个「预计」")
    if t >= A_AI_HW:
        text = "AI 智能排线 · 与华为合作"
        ft = font(F_B, 32); tw = ft.getlength(text); lw = 44
        x0 = 540 - (lw + 12 + tw) / 2
        try:
            lg = Image.open(ASSET / "logo_huawei.png").convert("RGBA"); lg.thumbnail((44, 44))
            img.paste(lg, (int(x0), 400 - 22), lg)
        except Exception:
            pass
        d.text((x0 + lw + 12, 400), text, font=ft, fill=MUTED, anchor="lm")
    if t >= A_AI_20:
        p = ease((t - A_AI_20) / 0.9)
        d.text((540, 580), "-20%", font=font(F_NUM, 190), fill=ACCENT, anchor="mm")
        d.text((540, 720), "预计减少的人力成本", font=font(F_B, 34), fill=WHITE, anchor="mm")
    if t >= A_AI_EXP:
        d.rounded_rectangle([280, 860, 800, 960], radius=14, fill=(58, 22, 18), outline=RED, width=3)
        d.text((540, 910), "是预计，不是已经省下", font=font(F_SERIFB, 44), fill=RED2, anchor="mm")
    src(d, 84, 1080, "来源：新黄河 2026-12-17（引《劲界》：签约时披露的预期，实际节省未披露）", 20)

def s2_p4(img, d, t):
    d.text((540, 470), "所以这钱，不是 AI 省出来的。", font=font(F_SERIFB, 62), fill=WHITE, anchor="mm")
    if t >= A_FOUND:
        d.text((540, 610), "是企业的底子，先掏出来的。", font=font(F_SERIFB, 72), fill=ACCENT, anchor="mm")
    if t >= A_BRAND:
        d.rounded_rectangle([150, 790, 930, 960], radius=18, fill=(58, 22, 18), outline=RED, width=3)
        d.text((540, 875), "这次宣布，本身就是一次品牌事件。", font=font(F_SERIFB, 46), fill=WHITE, anchor="mm")
        d.text((540, 1030), "—— 品牌算盘，不是坏词；但它不是「AI 红利」", font=font(F_R, 28), fill=MUTED, anchor="mm")

def scene2(img, d, t):
    if t < A_BASE:
        d = reset(img); s2_p1(img, d, t)
    elif t < A_AI:
        d = reset(img); s2_p2(img, d, t)
    elif t < A_SO:
        d = reset(img); s2_p3(img, d, t)
    else:
        d = reset(img); s2_p4(img, d, t)

# ---------------- 镜 03 对照 ----------------
def s3_p1(img, d, t):
    kicker(d, "03 对照 · 为什么能刷屏")
    title(d, "撞上了你心里那根弦")
    # 左：热搜词
    card(d, [84, 360, 520, 1010], radius=20, fill=(17, 22, 32), outline=(40, 52, 70))
    d.text((300, 400), "AI 上热搜", font=font(F_B, 30), fill=MUTED, anchor="ma")
    if t >= A_HOT:
        d.text((300, 458), "跟着来的词", font=font(F_R, 24), fill=DIM, anchor="ma")
    for i, (w, t0) in enumerate([("替代", A_WORDS), ("裁员", A_WORDS), ("优化", A_WORDS)]):
        if t >= t0:
            d.text((300, 560 + i * 130), w, font=font(F_SERIFB, 58), fill=(158, 170, 188), anchor="mm")
    # 右：劲牌动作
    card(d, [560, 360, 996, 1010], radius=20, fill=(30, 22, 16), outline=(96, 70, 36))
    d.text((778, 400), "劲牌的动作", font=font(F_B, 30), fill=ACCENT, anchor="ma")
    acts = [("不减员", A_REVERSE), ("还加薪", A_REVERSE), ("还减工时", A_WORK)]
    for i, (w, t0) in enumerate(acts):
        if t >= t0:
            y = 500 + i * 160
            d.rounded_rectangle([610, y, 946, y + 100], radius=14, fill=(52, 34, 20), outline=ACCENT, width=2)
            d.text((778, y + 50), w, font=font(F_SERIFB, 50), fill=WHITE, anchor="mm")
    if t >= A_PYQ:
        d.text((84, 1090), "员工在朋友圈写：豫有胖东来，鄂有大劲牌。", font=font(F_R, 30), fill=WHITE)
        src(d, 84, 1150, "来源：湖北日报 2026-12-17")

def s3_p2(img, d, t):
    d.text((540, 560), "大家看的不是劲牌。", font=font(F_SERIFB, 78), fill=WHITE, anchor="mm")
    d.text((540, 760), "是自己老板", font=font(F_SERIFB, 92), fill=ACCENT, anchor="mm")
    d.text((540, 900), "不会做的选择。", font=font(F_SERIFB, 92), fill=ACCENT, anchor="mm")
    d.line([(200, 1030), (880, 1030)], fill=RED, width=4)

def s3_p3(img, d, t):
    kicker(d, "反方也得说")
    title(d, "这就是广告，作秀", 44)
    if t >= A_HALF:
        d.text((540, 450), "这话我认一半。", font=font(F_SERIFB, 72), fill=WHITE, anchor="mm")
    if t >= A_YES:
        card(d, [84, 560, 996, 770], radius=16)
        d.text((112, 590), "认的一半", font=font(F_B, 30), fill=ACCENT)
        d.text((112, 650), "确实有营销的意思；做企业考虑口碑，不丢人。", font=font(F_R, 30), fill=WHITE)
    if t >= A_NO:
        card(d, [84, 810, 996, 1120], radius=16)
        d.text((112, 840), "不认的一半", font=font(F_B, 30), fill=RED2)
        d.text((112, 900), "就算它是广告：", font=font(F_R, 30), fill=MUTED)
        d.text((112, 960), "钱是真给了，假是真放了，", font=font(F_R, 32), fill=WHITE)
        d.text((112, 1020), "员工是真少上了半天班。", font=font(F_B, 34), fill=WHITE)

def scene3(img, d, t):
    if t < A_NOTJP:
        d = reset(img); s3_p1(img, d, t)
    elif t < A_ADS:
        d = reset(img); s3_p2(img, d, t)
    else:
        d = reset(img); s3_p3(img, d, t)

# ---------------- 镜 04 门槛 ----------------
def s4_p1(img, d, t):
    kicker(d, "04 门槛")
    title(d, "能不能多来点？")
    if t >= A_GATES:
        d.text((996, 250), "三道门槛", font=font(F_SERIFB, 32), fill=MUTED, anchor="ra")
    rows = [
        (A_GATE1, "01", "钱", "换个净利率薄的行业，这一亿多，可能一年白干。"),
        (A_GATE2, "02", "股东", "上市公司要对股价负责，涨薪、减工时短期就是成本；劲牌不用。"),
        (A_GATE3, "03", "意愿", "不是制度要求，是老板自己定的；老板能定，也能改。"),
    ]
    for i, (t0, num, head, body) in enumerate(rows):
        if t >= t0:
            y0 = 330 + i * 300
            card(d, [84, y0, 996, y0 + 250], radius=20)
            d.text((124, y0 + 28), num, font=font(F_NUM, 76), fill=ACCENT)
            d.text((198, y0 + 36), head, font=font(F_SERIFB, 52), fill=WHITE)
            para(d, 124, y0 + 122, body, font(F_R, 30), (205, 213, 224), maxw=830, lh=46)
            if i == 2 and t >= A_CAN:
                d.rounded_rectangle([650, y0 + 170, 950, y0 + 230], radius=10, fill=(58, 22, 18),
                                    outline=RED, width=2)
                d.text((800, y0 + 200), "老板能定，也能改", font=font(F_B, 26), fill=RED2, anchor="mm")
    if t >= A_GATE1:
        src(d, 84, 1230, "来源：金羊网 2026-12-17；21世纪经济报道 2026-12-17", 20)

def s4_p2(img, d, t):
    d.text((540, 640), "特例", font=font(F_SERIFB, 150), fill=WHITE, anchor="mm")
    d.text((540, 800), "≠", font=font(F_SERIFB, 130), fill=RED2, anchor="mm")
    d.text((540, 980), "通路", font=font(F_SERIFB, 150), fill=MUTED, anchor="mm")
    d.text((540, 1160), "所以这更像一个特例，不是一条路。", font=font(F_R, 34), fill=MUTED, anchor="mm")

def scene4(img, d, t):
    if t < A_SPECIAL:
        d = reset(img); s4_p1(img, d, t)
    else:
        d = reset(img); s4_p2(img, d, t)

# ---------------- 镜 05 判断 ----------------
def s5_p1(img, d, t):
    kicker(d, "05 判断")
    title(d, "我的判断，两条")
    if t >= A_J1:
        card(d, [84, 330, 996, 640], radius=20)
        d.text((116, 356), "第一条 · 主因", font=font(F_B, 28), fill=MUTED)
        d.text((116, 410), "不是 AI 红利已经来了", font=font(F_SERIFB, 40), fill=(150, 163, 182))
        if t >= A_J1B:
            d.text((116, 480), "是企业底子、自愿，再加一笔品牌算盘。", font=font(F_B, 34), fill=ACCENT)
            d.text((116, 556), "它自己都说：红利还没有显现。", font=font(F_R, 26), fill=MUTED)
    if t >= A_J2:
        card(d, [84, 670, 996, 960], radius=20)
        d.text((116, 696), "第二条 · 接下来一年", font=font(F_B, 28), fill=MUTED)
        d.text((116, 750), "不会有很多公司跟进。", font=font(F_SERIFB, 42), fill=WHITE)
        if t >= A_J2B:
            d.text((116, 830), "只会有：高毛利 · 强品牌 · 无股价压力", font=font(F_B, 32), fill=ACCENT)
    if t >= A_80:
        p = ease((t - A_80) / 1.0)
        cx, cy, r = 540, 1180, 86
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(40, 52, 74), width=14)
        if p > 0:
            d.arc([cx - r, cy - r, cx + r, cy + r], start=-90, end=-90 + 360 * 0.8 * p,
                  fill=ACCENT, width=14)
        d.text((cx, cy), "80%", font=font(F_NUM, 52), fill=WHITE, anchor="mm")
        d.text((cx, cy + 140), "我给这两条判断的把握", font=font(F_R, 28), fill=MUTED, anchor="mm")

def s5_p2(img, d, t):
    kicker(d, "反证")
    title(d, "什么情况算我错", 44)
    if t >= A_IF:
        card(d, [84, 360, 996, 900], radius=20, fill=(24, 17, 16), outline=(96, 52, 44))
        d.text((116, 400), "如果明年，", font=font(F_R, 32), fill=MUTED)
        d.text((116, 470), "出现一批利润很薄的中小工厂，", font=font(F_B, 40), fill=WHITE)
        d.text((116, 550), "也公开承诺「因为 AI，不减员还加薪」", font=font(F_B, 40), fill=WHITE)
        d.text((116, 700), "——那我判断错了。", font=font(F_SERIFB, 62), fill=RED2)
    if t >= A_HOLD:
        d.text((540, 1050), "这话搁这儿，到时候回来对。", font=font(F_R, 32), fill=MUTED, anchor="mm")

def s5_p3(img, d, t):
    kicker(d, "最后，还有一个问题")
    if t >= A_EFF:
        d.text((540, 430), "AI 提高效率，", font=font(F_SERIFB, 58), fill=WHITE, anchor="mm")
    if t >= A_WHOSE:
        d.text((540, 600), "省下来的，", font=font(F_SERIFB, 78), fill=WHITE, anchor="mm")
        d.text((540, 760), "归谁？", font=font(F_SERIFB, 150), fill=ACCENT, anchor="mm")
    if t >= A_CONSC:
        d.text((540, 940), "不该靠一个老板的良心来回答。", font=font(F_R, 38), fill=MUTED, anchor="mm")
    if t >= A_SYSTEM:
        d.text((540, 1030), "要靠这些制度：", font=font(F_B, 28), fill=MUTED, anchor="mm")
        for i, w in enumerate(["工时", "社保", "分配"]):
            x0 = 150 + i * 270
            card(d, [x0, 1080, x0 + 240, 1200], radius=16)
            d.text((x0 + 120, 1140), w, font=font(F_SERIFB, 46), fill=ACCENT, anchor="mm")

def s5_p4(img, d, t):
    if t < A_NOTANS:
        d.text((540, 600), "劲牌给了一个好样本。", font=font(F_SERIFB, 56), fill=MUTED, anchor="mm")
    else:
        d.text((540, 520), "劲牌给了一个好样本。", font=font(F_R, 38), fill=MUTED, anchor="mm")
        d.text((540, 680), "但样本，不是答案。", font=font(F_SERIFB, 92), fill=ACCENT, anchor="mm")
    if t >= A_NEXT:
        d.text((540, 980), "下次听到「AI 又提高效率了」，", font=font(F_R, 38), fill=WHITE, anchor="mm")
    if t >= A_ENDQ:
        d.text((540, 1140), "省下来的，归谁？", font=font(F_SERIFB, 86), fill=WHITE, anchor="mm")
    if t >= 231.68:
        d.text((540, 1310), "来源：湖北日报 · 21世纪经济报道 · 新黄河 · 金羊网 · 极目新闻 · 央广网",
               font=font(F_R, 22), fill=DIM, anchor="mm")

def scene5(img, d, t):
    if t < A_ANTI:
        d = reset(img); s5_p1(img, d, t)
    elif t < A_LASTQ:
        d = reset(img); s5_p2(img, d, t)
    elif t < A_SAMPLE:
        d = reset(img); s5_p3(img, d, t)
    else:
        d = reset(img); s5_p4(img, d, t)

# ---------------- 字幕 / 进度 ----------------
def draw_subtitle(d, t):
    starts = [c["s"] for c in CUES]
    idx = bisect.bisect_right(starts, t) - 1
    if idx < 0 or t > CUES[idx]["e"] + 0.5:
        return
    text = CUES[idx]["t"]
    f = font(F_B, 30)
    lines, cur = [], ""
    for ch in text:
        if f.getlength(cur + ch) > 900 and cur:
            lines.append(cur); cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    y = 1496
    for ln in lines[:3]:
        d.text((W // 2, y), ln, font=f, fill=(228, 234, 242), anchor="ma")
        y += 44

def draw_progress(d, t):
    d.line([(84, 1700), (996, 1700)], fill=(28, 36, 50), width=4)
    w = int(912 * min(1.0, t / DUR))
    if w > 0:
        d.line([(84, 1700), (84 + w, 1700)], fill=ACCENT, width=4)

# ---------------- 主循环 ----------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float, default=None)
    ap.add_argument("--out", default=str(OUTDIR / "劲牌减时加薪_v2.mp4"))
    a = ap.parse_args()
    end = a.end if a.end is not None else DUR
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    dur = end - a.start
    cmd = [FFMPEG, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-"]
    if a.start > 0:
        cmd += ["-ss", f"{a.start:.3f}"]
    cmd += ["-i", str(AUDIO), "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-t", f"{dur:.3f}",
            "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    n0 = int(round(a.start * FPS)); n1 = int(math.ceil(end * FPS))
    t0 = time.time()
    for n in range(n0, n1):
        t = n / FPS
        if t >= end:
            break
        img = BG.copy()
        ch = chapter_index(t)
        img.paste(HEADERS[ch], (0, 0), HEADERS[ch])
        d = ImageDraw.Draw(img)
        if t < A2:
            scene1(img, d, t)
        elif t < A3:
            scene2(img, d, t)
        elif t < A4:
            scene3(img, d, t)
        elif t < A5:
            scene4(img, d, t)
        else:
            scene5(img, d, t)
        d = ImageDraw.Draw(img)
        draw_subtitle(d, t)
        draw_progress(d, t)
        try:
            proc.stdin.write(img.tobytes())
        except BrokenPipeError:
            break
        if (n - n0) % 500 == 0:
            print(f"frame {n}/{n1} t={t:.1f}s elapsed={time.time() - t0:.1f}s", flush=True)
    proc.stdin.close()
    rc = proc.wait()
    print("done rc=", rc, "out=", out, "elapsed=", round(time.time() - t0, 1), flush=True)

if __name__ == "__main__":
    main()
