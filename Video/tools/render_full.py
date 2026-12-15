#!/usr/bin/env python3
"""完整成片渲染 v1：深色数据看板 + 文字卡，1080x1920，25fps。

输入：Audio\\2026-12-12_华为终端预警\\字幕.srt + 配音_成品.mp3
输出：Video\\2026-12-12_华为终端预警\\华为终端预警_v1.mp4

用法：
  python render_full.py                # 全片
  python render_full.py --start 0 --end 30 --out 测试.mp4   # 试渲
"""
import argparse, bisect, json, math, os, pathlib, re, subprocess, sys, time
from PIL import Image, ImageDraw, ImageFont

AUDIO_DIR = pathlib.Path(r"D:\Model\Analysis\Audio\2026-12-12_华为终端预警")
OUT_DIR = pathlib.Path(r"D:\Model\Analysis\Video\2026-12-12_华为终端预警")
SRT = AUDIO_DIR / "字幕.srt"
AUDIO = AUDIO_DIR / "配音_成品.mp3"
FFMPEG = os.path.join(os.environ["TEMP"], "fflib", "imageio_ffmpeg", "binaries", "ffmpeg-win-x86_64-v9.0.2.exe")

W, H = 1080, 1920
FPS = 25
DUR = 484.811

BG_TOP = (10, 14, 22)
BG_BOT = (16, 24, 38)
WHITE = (242, 245, 249)
MUTED = (139, 152, 168)
DIM = (72, 86, 106)
ACCENT = (255, 200, 87)
LINE = (34, 45, 62)
CARD = (14, 21, 35)
CARD_LINE = (36, 49, 72)

MSYH_B = "C:/Windows/Fonts/msyhbd.ttc"
MSYH_R = "C:/Windows/Fonts/msyh.ttc"
BAHN = "C:/Windows/Fonts/bahnschrift.ttf"

_fonts = {}
def font(path, size):
    key = (path, size)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(path, size)
    return _fonts[key]

F_TOP_NUM = font(BAHN, 26)
F_TOP = font(MSYH_R, 24)
F_CHAP = font(MSYH_R, 20)
F_CHAP_CUR = font(MSYH_B, 20)
F_KICKER = font(MSYH_B, 24)
F_TITLE = font(MSYH_B, 46)
F_LABEL = font(MSYH_B, 30)
F_NOTE = font(MSYH_R, 26)
F_SUB = font(MSYH_B, 30)
F_SMALL = font(MSYH_R, 20)
SHOW_HEADLINES = False

CHAPTERS = ["开场", "事实", "涨价", "凭啥", "普通人", "判断", "反方", "最后"]
SECTION_STARTS = [0, 37.655, 77.327, 171.539, 272.663, 323.963, 399.419, 436.571, DUR]

KEYWORDS = sorted([
    "暂时困难", "一亿台", "万亿", "时间点", "提前一年", "摔跤", "四倍", "三倍多",
    "九成到九成五", "五成八到六成三", "一成三到一成八", "四成二", "两成二",
    "一成三", "四成三", "七成五", "两成以上", "AI 在吃内存", "供应不足",
    "靠什么活", "量摊", "说给谁听", "八 GB", "错位", "十四家", "一半以上",
    "二零二七", "二零二八", "长期", "机房里", "柜台", "制裁", "涨价",
], key=len, reverse=True)

ALPHA_TABLES = {}
def alpha_table(a):
    k = max(0, min(20, int(round(a * 20))))
    if k not in ALPHA_TABLES:
        ALPHA_TABLES[k] = [int(i * k / 20) for i in range(256)]
    return ALPHA_TABLES[k]

def paste_layer(base, layer, xy, a=1.0):
    if a <= 0:
        return
    if a >= 0.999:
        base.paste(layer, xy, layer)
    else:
        base.paste(layer, xy, layer.getchannel("A").point(alpha_table(a)))

def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3

# ---------- SRT / 屏幕表 ----------
def parse_srt(p):
    cues = []
    for b in p.read_text(encoding="utf-8").strip().split("\n\n"):
        L = b.split("\n")
        if len(L) < 3:
            continue
        m = re.search(r"(\d+):(\d+):(\d+),(\d+) --> (\d+):(\d+):(\d+),(\d+)", L[1])
        if not m:
            continue
        a = int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]) + int(m[4]) / 1000
        e = int(m[5]) * 3600 + int(m[6]) * 60 + int(m[7]) + int(m[8]) / 1000
        cues.append({"i": int(L[0]), "s": a, "e": e, "t": "".join(L[2:]).strip()})
    return cues

DATA_RANGES = [
    (7, 8, "twocount"), (29, 32, "dram4x"), (34, 34, "hundred"),
    (35, 38, "quarters"), (40, 41, "bom"), (42, 44, "memshare"),
    (113, 115, "maincause"), (120, 122, "skhynix"), (131, 131, "gauge"),
    (153, 155, "steps"),
]

def build_screens(cues):
    groups, buf = [], []
    for c in cues:
        buf.append(c)
        if c["t"][-1] in "。！？":
            groups.append(buf); buf = []
    if buf:
        groups.append(buf)

    def kind_of(gr):
        lo, hi = gr[0]["i"], gr[-1]["i"]
        for a, b, k in DATA_RANGES:
            if lo >= a and hi <= b:
                return k
        return None

    screens = []
    for gr in groups:
        if kind_of(gr):
            continue
        screens.append({"s": gr[0]["s"], "e": gr[-1]["e"], "type": "statement",
                        "text": "".join(x["t"] for x in gr)})
    for a, b, k in DATA_RANGES:
        cs = [c for c in cues if a <= c["i"] <= b]
        screens.append({"s": cs[0]["s"], "e": cs[-1]["e"], "type": k, "text": cs[0]["t"]})
    screens.sort(key=lambda x: x["s"])
    for i in range(len(screens) - 1):
        screens[i]["e"] = max(screens[i]["e"], screens[i + 1]["s"])
    screens[-1]["e"] = DUR
    return screens

# ---------- 背景 / 顶栏 / 底栏 ----------
def build_background():
    img = Image.new("RGB", (W, H), BG_TOP)
    d = ImageDraw.Draw(img)
    for y in range(H):
        k = y / H
        d.line([(0, y), (W, y)], fill=(
            int(BG_TOP[0] + (BG_BOT[0] - BG_TOP[0]) * k),
            int(BG_TOP[1] + (BG_BOT[1] - BG_TOP[1]) * k),
            int(BG_TOP[2] + (BG_BOT[2] - BG_TOP[2]) * k)))
    # 细网格
    for x in range(0, W + 1, 120):
        d.line([(x, 0), (x, H)], fill=(23, 32, 48))
    for y in range(0, H + 1, 120):
        d.line([(0, y), (W, y)], fill=(23, 32, 48))
    return img

def build_top_layers():
    layers = []
    for sec in range(8):
        layer = Image.new("RGBA", (W, 250), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.text((84, 82), "CASE C-002", font=F_TOP_NUM, fill=MUTED + (255,))
        d.text((996, 84), "华为终端「明后年困难」", font=F_TOP, fill=MUTED + (255,), anchor="ra")
        d.line([(84, 132), (996, 132)], fill=LINE + (255,), width=2)
        x = 84
        for i, name in enumerate(CHAPTERS):
            lab = f"0{i + 1} {name}"
            f = F_CHAP_CUR if i == sec else F_CHAP
            col = ACCENT if i == sec else DIM
            d.text((x, 158), lab, font=f, fill=col + (255,))
            x += d.textlength(lab, font=f) + 14
        layers.append(layer)
    return layers

def build_bottom_strip():
    layer = Image.new("RGBA", (W, 220), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.text((84, 66), "C-002 ｜ 配音 v02", font=F_SMALL, fill=DIM + (255,))
    d.text((996, 66), "2026.12.12 · v6", font=F_SMALL, fill=DIM + (255,), anchor="ra")
    d.line([(84, 122), (996, 122)], fill=(30, 40, 58, 255), width=4)
    return layer

# ---------- 文字卡 ----------
def wrap_runs(text, f, maxw):
    parts, i = [], 0
    while i < len(text):
        hit = None
        for kw in KEYWORDS:
            if text.startswith(kw, i):
                hit = kw; break
        if hit:
            parts.append((hit, ACCENT)); i += len(hit)
        else:
            parts.append((text[i], WHITE)); i += 1
    lines, cur, curw = [], [], 0
    for tok, col in parts:
        w = f.getlength(tok)
        if curw + w > maxw and cur:
            lines.append(cur); cur = []; curw = 0
        cur.append((tok, col)); curw += w
    if cur:
        lines.append(cur)
    return lines

HEADLINE_OVERRIDES = {
    "十二月十二号，华为“心声社区”": "徐直军的致辞",
    "你想啊，那些云厂商": "数据中心一个接一个砸钱",
    "据公开信息，没见着。": "没见着",
    "所以它比谁都在乎这个“量”。": "它比谁都在乎这个“量”",
    "台下坐的，是供应商。": "台下坐的是供应商",
    "所以这不光是跟外界报个信儿": "其实也是说给上游",
    "所以“困难”这俩字": "卖了也不赚钱",
    "第二条，“暂时”这俩字": "2027–2028 这两年",
    "两年，对一个企业来说，不短了。": "两年，不短了",
    "如果二零二七年 DRAM 合约价明显回落": "什么情况下我错了？",
    "认的那一半是：": "提前说，比捂着强",
    "不认的那一半是：": "能扛，不等于好扛",
    "它自己说的是“供应不足是主要短板”": "供应不足是主要短板",
    "所以差别不在贵不贵，在“靠什么活”。": "靠什么活",
}

def make_headline(text):
    for k, v in HEADLINE_OVERRIDES.items():
        if text.startswith(k):
            return v
    clauses = [c.strip() for c in re.split(r"[，,；;：:。！？!?—]", text) if c.strip()]
    if not clauses:
        return text
    if text.rstrip().endswith(("？", "！")):
        head = clauses[-1]
        if len(head) < 3 and len(clauses) > 1:
            head = clauses[-2] + head
    else:
        best, bs = clauses[-1], -1
        for c in clauses:
            kh = 0
            for k in KEYWORDS:
                if k in c and len(k) > kh:
                    kh = len(k)
            sc = kh * 100 + len(c)
            if sc > bs:
                bs, best = sc, c
        head = best
    if len(head) > 16:
        head = head[:15] + "…"
    if text.rstrip().endswith("？") and not head.endswith("？"):
        head += "？"
    elif text.rstrip().endswith("！") and not head.endswith("！"):
        head += "！"
    return head

def prepare_statement(screen):
    head = make_headline(screen["text"])
    n = len(head)
    base = 128 if n <= 6 else (104 if n <= 10 else (86 if n <= 14 else 72))
    chosen = None
    for size in range(base, 55, -2):
        f = font(MSYH_B, size)
        lines = wrap_runs(head, f, W - 2 * 100)
        last = sum(len(tok) for tok, _ in lines[-1]) if lines else 0
        chosen = (size, f, lines)
        if len(lines) == 1 or (last >= 3 and len(lines) <= 2):
            break
    size, f, lines = chosen
    lh = int(size * 1.36)
    h = len(lines) * lh
    layer = Image.new("RGBA", (W, h + 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    y = 0
    for line in lines:
        lw = sum(f.getlength(tok) for tok, _ in line)
        x = (W - lw) / 2
        for tok, col in line:
            d.text((x, y), tok, font=f, fill=col + (255,))
            x += f.getlength(tok)
        y += lh
    screen["_layer"] = layer
    screen["_top"] = 860 - h // 2

# ---------- 数据屏 ----------
def header(d, kicker, title):
    d.rectangle([84, 386, 96, 398], fill=ACCENT)
    d.text((110, 376), kicker, font=F_KICKER, fill=MUTED)
    d.text((84, 420), title, font=F_TITLE, fill=WHITE)

def d_twocount(img, d, t, ta):
    header(d, "同一场讲话", "前脚刚说的两件事")
    for x0, x1, label, val, foot, delay in [
        (84, 512, "鸿蒙终端", "1 亿台", "破一亿台", 0.15),
        (568, 996, "今年营收", "1 万亿", "有望过万亿", 0.35)]:
        cx = (x0 + x1) // 2
        d.rounded_rectangle([x0, 620, x1, 1150], radius=28, fill=CARD, outline=CARD_LINE, width=2)
        d.text((cx, 700), label, font=F_LABEL, fill=MUTED, anchor="ma")
        d.text((cx, 880), val, font=font(MSYH_B, 88), fill=ACCENT, anchor="mm")
        d.text((cx, 1000), foot, font=F_NOTE, fill=(150, 163, 182), anchor="ma")
        p = ease((t - delay) / 1.1)
        w = int(170 * p)
        if w > 2:
            d.line([(cx - w, 1085), (cx + w, 1085)], fill=ACCENT, width=5)

def d_dram4x(img, d, t, ta):
    header(d, "集邦咨询 · 2026", "一般型 DRAM 合约价")
    p = ease((t - 0.15) / 1.4)
    v = 1 + 3 * p
    d.text((W // 2, 830), f"×{v:.1f}", font=font(BAHN, 230), fill=ACCENT, anchor="mm")
    d.text((W // 2, 1030), "全年 ≈ 年初的 4 倍", font=F_LABEL, fill=WHITE, anchor="ma")
    d.text((W // 2, 1120), "前三季度 +300%     四季度 +10~15%", font=F_NOTE, fill=MUTED, anchor="ma")

def d_hundred(img, d, t, ta):
    header(d, "四倍是个什么概念", "同样一件东西")
    rows = [("年初", "100 块", 1.0, 0.1), ("年底", "400 块", 4.0, 0.35)]
    maxw = 740
    for i, (lab, val, ratio, delay) in enumerate(rows):
        y = 760 + i * 240
        d.text((84, y), lab, font=F_LABEL, fill=MUTED)
        d.text((996, y), val, font=F_NOTE, fill=WHITE, anchor="ra")
        p = ease((t - delay) / 1.1)
        w = int(maxw * (ratio / 4.0) * p)
        if w > 2:
            d.rounded_rectangle([84, y + 46, 84 + w, y + 88], radius=14,
                                fill=ACCENT if i else (63, 79, 104))

def d_quarters(img, d, t, ta):
    header(d, "集邦咨询", "DRAM 合约价 · 分季度环比")
    rows = [("Q1", "90–95%", 0.95, ACCENT), ("Q2", "58–63%", 0.63, ACCENT),
            ("Q3", "13–18%", 0.18, ACCENT), ("Q4", "10–15%", 0.15, (100, 116, 140))]
    for i, (lab, val, ratio, col) in enumerate(rows):
        y = 660 + i * 150
        d.text((84, y), lab, font=F_LABEL, fill=MUTED if i < 3 else (100, 116, 140))
        p = ease((t - 0.15 - i * 0.12) / 1.0)
        w = int(600 * ratio * p)
        if w > 2:
            d.rounded_rectangle([180, y + 4, 180 + w, y + 44], radius=10, fill=col)
        d.text((996, y + 2), val, font=F_NOTE, fill=WHITE, anchor="ra")

def d_bom(img, d, t, ta):
    header(d, "旗舰机物料清单", "内存 vs 处理器")
    p = ease((t - 0.15) / 1.0)
    for cx, label, val, color in [(300, "内存", 42, ACCENT), (780, "处理器", 22, (180, 190, 205))]:
        d.text((cx, 700), label, font=F_LABEL, fill=MUTED, anchor="ma")
        d.text((cx, 900), f"{round(val * p)}%", font=font(BAHN, 200), fill=color, anchor="mm")
        d.text((cx, 1060), "占 BOM", font=F_NOTE, fill=DIM, anchor="ma")

def d_memshare(img, d, t, ta):
    header(d, "两年前 → 现在", "内存＋闪存 占 BOM")
    p = ease((t - 0.15) / 1.0)
    d.text((250, 880), "13%", font=font(BAHN, 150), fill=(120, 134, 155), anchor="mm")
    d.text((540, 880), "→", font=font(MSYH_R, 90), fill=DIM, anchor="mm")
    d.text((800, 880), f"{round(13 + 30 * p)}%", font=font(BAHN, 190), fill=ACCENT, anchor="mm")
    d.text((250, 1020), "两年前", font=F_NOTE, fill=MUTED, anchor="ma")
    d.text((800, 1020), "现在", font=F_NOTE, fill=MUTED, anchor="ma")
    d.text((W // 2, 1120), "三年不到，翻了三倍多", font=F_NOTE, fill=(200, 210, 225), anchor="ma")

def d_skhynix(img, d, t, ta):
    header(d, "SK 海力士", "把两年后的货都锁了")
    cards = [("14", "家", "核心客户", ""), ("5", "年", "长约期限", ""),
             ("50", "%", "两年产能占比", ">")]
    for i, (val, unit, label, prefix) in enumerate(cards):
        x0 = 84 + i * 304; x1 = x0 + 280
        cx = (x0 + x1) // 2
        d.rounded_rectangle([x0, 660, x1, 1140], radius=24, fill=CARD, outline=CARD_LINE, width=2)
        p = ease((t - 0.15 - i * 0.15) / 0.9)
        num = str(round(float(val) * p))
        if unit == "%":
            d.text((cx, 860), f"{prefix}{num}%", font=font(BAHN, 110), fill=ACCENT, anchor="mm")
        else:
            fn = font(BAHN, 110); fu = font(MSYH_B, 52)
            w1 = fn.getlength(num); w2 = fu.getlength(unit)
            x0t = cx - (w1 + 10 + w2) / 2
            d.text((x0t, 860), num, font=fn, fill=ACCENT, anchor="lm")
            d.text((x0t + w1 + 10, 860), unit, font=fu, fill=ACCENT, anchor="lm")
        d.text((cx, 1000), label, font=F_NOTE, fill=MUTED, anchor="ma")

def d_gauge(img, d, t, ta):
    header(d, "这个判断", "我给多少把握")
    p = ease((t - 0.1) / 0.9)
    cx, cy, r = 540, 900, 230
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(30, 40, 58), width=30)
    if p > 0:
        d.arc([cx - r, cy - r, cx + r, cy + r], start=-90, end=-90 + 360 * 0.75 * p,
              fill=ACCENT, width=30)
    d.text((cx, cy), f"{round(75 * p)}%", font=font(BAHN, 150), fill=WHITE, anchor="mm")
    d.text((cx, cy + 270), "七成五", font=F_LABEL, fill=MUTED, anchor="ma")

def d_maincause(img, d, t, ta):
    header(d, "两条判断", "主因是哪个？")
    d.rounded_rectangle([84, 640, 996, 850], radius=24, fill=(17, 24, 38), outline=(44, 56, 78), width=2)
    d.text((120, 700), "消费低迷", font=F_LABEL, fill=(150, 163, 182))
    d.text((120, 758), "火上浇油，不是那个火", font=F_NOTE, fill=DIM)
    d.text((996, 696), "×", font=font(MSYH_B, 54), fill=(120, 132, 150), anchor="ra")
    d.text((540, 900), "↓", font=font(MSYH_R, 70), fill=DIM, anchor="mm")
    d.rounded_rectangle([84, 960, 996, 1170], radius=24, fill=(20, 28, 44), outline=ACCENT, width=3)
    d.text((120, 1020), "AI 吃内存", font=F_LABEL, fill=ACCENT)
    d.text((120, 1078), "成本顶上去了", font=F_NOTE, fill=WHITE)
    d.rounded_rectangle([900, 1000, 1004, 1050], radius=12, fill=ACCENT)
    d.text((952, 1025), "主因", font=font(MSYH_B, 28), fill=(16, 22, 34), anchor="mm")

STEP_CARDS = []
def build_steps():
    for num, label in [("01", "赠品没了"), ("02", "配置缩水"), ("03", "标价往上跳")]:
        layer = Image.new("RGBA", (912, 150), (0, 0, 0, 0))
        dd = ImageDraw.Draw(layer)
        dd.rounded_rectangle([0, 0, 911, 149], radius=22, fill=CARD + (255,), outline=CARD_LINE + (255,), width=2)
        dd.text((36, 38), num, font=font(BAHN, 56), fill=ACCENT + (255,))
        dd.text((130, 42), label, font=font(MSYH_B, 46), fill=WHITE + (255,))
        STEP_CARDS.append(layer)

def d_steps(img, d, t, ta):
    header(d, "涨价这事儿，不会一次到位", "它是慢慢渗进来的")
    for i, layer in enumerate(STEP_CARDS):
        a = min(1.0, max(0.0, (t - 0.1 - i * 0.35) / 0.25))
        if a > 0:
            paste_layer(img, layer, (84, 620 + i * 190), a)

DATA_FUNCS = {"twocount": d_twocount, "dram4x": d_dram4x, "hundred": d_hundred,
              "quarters": d_quarters, "bom": d_bom, "memshare": d_memshare,
              "skhynix": d_skhynix, "gauge": d_gauge, "maincause": d_maincause,
              "steps": d_steps}

# ---------- 字幕 ----------
def draw_subtitle(d, cues, t):
    starts = [c["s"] for c in cues]
    idx = bisect.bisect_right(starts, t) - 1
    if idx < 0 or t > cues[idx]["e"] + 0.4:
        return
    text = cues[idx]["t"]
    f = F_SUB
    # 简单换行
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

# ---------- 新闻截图覆盖层 ----------
NEWS_VIEW = (60, 300, 960, 1100)
NEWS_TRANS = 0.55

# 所有坐标都是原截图上的像素坐标
# whole: 整图裁切；focus: 聚焦区域；boxes: 高亮框；focus_at=None 时只显示整图
NEWS_CLIPS = [
    {"file": "01_news.qq.com.png", "whole": (260, 300, 1180, 2800),
     "source": "腾讯新闻 · 中国电子报", "start": 39.027, "focus_at": 46.085, "end": 65.411,
     "focus": (260, 2300, 1180, 2670),
     "boxes": [(690, 2155, 1160, 2200), (275, 2215, 880, 2255)]},
    {"file": "02_news.qq.com.png", "whole": (230, 140, 1150, 4800),
     "source": "腾讯新闻 · 新京报", "start": 65.411, "focus_at": 68.532, "end": 72.019,
     "focus": (240, 1330, 1150, 1750),
     "boxes": [(260, 1480, 1120, 1545), (260, 1540, 1000, 1605)]},
    {"file": "01_news.qq.com.png", "whole": (260, 300, 1180, 2800),
     "source": "腾讯新闻 · 中国电子报", "start": 72.019, "focus_at": None, "end": 75.690},
    {"file": "03_stcn.com.png", "whole": (20, 230, 1820, 4800),
     "source": "证券时报 · 经济参考报", "start": 88.847, "focus_at": 92.065, "end": 95.641,
     "focus": (20, 580, 1820, 1000),
     "boxes": [(1115, 715, 1480, 780), (1480, 715, 1775, 775), (25, 790, 240, 850)]},
    {"file": "04_news.qq.com.png", "whole": (230, 140, 1150, 4800),
     "source": "腾讯新闻 · 中国电子报", "start": 106.343, "focus_at": 107.0, "end": 110.625,
     "focus": (230, 2520, 1150, 3070),
     "boxes": [(260, 2560, 1100, 3010)]},
    {"file": "03_stcn.com.png", "whole": (20, 230, 1820, 4800),
     "source": "证券时报 · 经济参考报", "start": 117.791, "focus_at": 119.574, "end": 123.362,
     "focus": (20, 580, 1820, 1000),
     "boxes": [(1160, 790, 1490, 850), (1495, 790, 1775, 850), (25, 866, 160, 925)]},
    {"file": "09_m.thepaper.cn_tall.png", "whole": (250, 500, 1900, 8400),
     "source": "澎湃号 · 天津广播", "start": 133.367, "focus_at": 134.951, "end": 152.907,
     "focus": (250, 6880, 1900, 7830),
     "boxes": [(385, 6945, 1710, 7068), (385, 7082, 640, 7205)]},
    {"file": "05_stcn.com.png", "whole": (20, 230, 1820, 4800),
     "source": "证券时报", "start": 153.071, "focus_at": 154.947, "end": 158.073,
     "focus": (20, 2670, 1820, 3050),
     "boxes": [(360, 2825, 700, 2888), (1370, 2825, 1775, 2888), (25, 2900, 95, 2965)]},
    {"file": "08_view.inews.qq.com.png", "whole": (150, 220, 1500, 4800),
     "source": "腾讯新闻 · 经济日报", "start": 158.073, "focus_at": 161.408, "end": 169.871,
     "focus": (150, 3960, 1500, 4720),
     "boxes": [(885, 4262, 1355, 4312), (630, 4322, 1255, 4372)]},
    {"file": "07_www.163.com.png", "whole": (50, 640, 1820, 4800),
     "source": "网易 · 财联社", "start": 281.320, "focus_at": 282.376, "end": 289.978,
     "focus": (50, 1000, 1820, 1760),
     "boxes": [(1545, 1088, 1785, 1150), (430, 1156, 480, 1215), (575, 1563, 1220, 1625)]},
    {"file": "04_news.qq.com.png", "whole": (230, 140, 1150, 4800),
     "source": "腾讯新闻 · 中国电子报", "start": 308.731, "focus_at": 311.552, "end": 314.775,
     "focus": (230, 140, 1150, 900),
     "boxes": [(790, 175, 1040, 280), (250, 287, 555, 392)]},
    {"file": "06_www.163.com.png", "whole": (50, 640, 1820, 4800),
     "source": "网易 · 界面新闻", "start": 346.643, "focus_at": 349.707, "end": 353.792,
     "focus": (50, 1000, 1820, 1490),
     "boxes": [(505, 1160, 745, 1210), (1270, 1160, 1640, 1210), (1175, 1228, 1755, 1280)]},
]

def _news_fit(rect, vw, vh, src_h):
    x0, y0, x1, y1 = rect
    s = min(vw / (x1 - x0), vh / (y1 - y0))
    cy = (y0 + y1) / 2
    half = (vh / 2) / s
    if 2 * half <= src_h:
        cy = min(max(cy, half), src_h - half)
    return (s, (x0 + x1) / 2, cy)

def _news_render(src, params, vw, vh):
    s, cx, cy = params
    x0 = cx - (vw / 2) / s
    y0 = cy - (vh / 2) / s
    return src.transform((vw, vh), Image.AFFINE, (1 / s, 0, x0, 0, 1 / s, y0),
                         resample=Image.BICUBIC, fillcolor=(10, 14, 22))

def _news_annotate(base, params, boxes, vw, vh):
    im = base.convert("RGBA")
    ov = Image.new("RGBA", (vw, vh), (0, 0, 0, 0))
    dd = ImageDraw.Draw(ov)
    s, cx, cy = params
    for b in boxes:
        x0 = vw / 2 + (b[0] - cx) * s; y0 = vh / 2 + (b[1] - cy) * s
        x1 = vw / 2 + (b[2] - cx) * s; y1 = vh / 2 + (b[3] - cy) * s
        dd.rounded_rectangle([x0, y0, x1, y1], radius=10,
                             fill=(255, 200, 87, 60), outline=(255, 200, 87, 230), width=2)
    return Image.alpha_composite(im, ov).convert("RGB")

def news_setup():
    clips = []
    vw, vh = NEWS_VIEW[2], NEWS_VIEW[3]
    for spec in NEWS_CLIPS:
        p = OUT_DIR / "news" / spec["file"]
        if not p.exists():
            print("MISSING NEWS IMAGE:", p)
            continue
        src = Image.open(p).convert("RGB")
        whole = spec["whole"]
        img = src.crop(whole)
        crop_w, crop_h = img.size
        params_w = _news_fit((0, 0, crop_w, crop_h), vw, vh, crop_h)
        base_w = _news_render(img, params_w, vw, vh)
        focus = spec.get("focus")
        params_f = base_f = ann_f = None
        if focus is not None:
            fr = (focus[0] - whole[0], focus[1] - whole[1], focus[2] - whole[0], focus[3] - whole[1])
            params_f = _news_fit(fr, vw, vh, crop_h)
            base_f = _news_render(img, params_f, vw, vh)
            boxes = [(b[0] - whole[0], b[1] - whole[1], b[2] - whole[0], b[3] - whole[1])
                     for b in spec.get("boxes", [])]
            if boxes:
                ann_f = _news_annotate(base_f, params_f, boxes, vw, vh)
        clips.append({**spec, "img": img, "whole_rgba": base_w.convert("RGBA"),
                      "base_w": base_w, "base_f": base_f, "ann_f": ann_f,
                      "params_w": params_w, "params_f": params_f})
    return clips

def draw_news_overlay(img, t, clips):
    if not clips:
        return
    clip = None
    for c in clips:
        if c["start"] <= t < c["end"]:
            clip = c
            break
    if clip is None:
        return
    vx, vy, vw, vh = NEWS_VIEW
    fa = clip.get("focus_at")
    is_focus = fa is not None and t >= fa
    if fa is None or t < fa:
        alpha = min(1.0, (t - clip["start"]) / 0.35)
        paste_layer(img, clip["whole_rgba"], (vx, vy), alpha)
    else:
        dt = t - fa
        if dt < NEWS_TRANS:
            k = ease(dt / NEWS_TRANS)
            p0, p1 = clip["params_w"], clip["params_f"]
            p = tuple(p0[j] + (p1[j] - p0[j]) * k for j in range(3))
            view = _news_render(clip["img"], p, vw, vh)
            img.paste(view, (vx, vy))
        else:
            view = clip["base_f"]
            if clip["ann_f"] is not None:
                a = min(1.0, (dt - NEWS_TRANS) / 0.2)
                view = Image.blend(view, clip["ann_f"], a) if a < 0.999 else clip["ann_f"]
            img.paste(view, (vx, vy))
    d = ImageDraw.Draw(img)
    d.rectangle([vx, 240, vx + 12, 252], fill=ACCENT)
    d.text((vx + 24, 226), "关键原话" if is_focus else "新闻原文", font=F_KICKER,
           fill=ACCENT if is_focus else WHITE)
    d.text((vx + vw, 228), clip["source"], font=F_NOTE, fill=MUTED, anchor="ra")

# ---------- 主渲染 ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float, default=DUR)
    ap.add_argument("--out", default=str(OUT_DIR / "华为终端预警_v1.mp4"))
    ap.add_argument("--fps", type=int, default=FPS)
    a = ap.parse_args()

    cues = parse_srt(SRT)
    screens = build_screens(cues)
    for s in screens:
        if s["type"] == "statement":
            prepare_statement(s)
    build_steps()
    base = build_background()
    top_layers = build_top_layers()
    bottom_strip = build_bottom_strip()
    news = news_setup()
    starts = [s["s"] for s in screens]

    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    dur = a.end - a.start
    cmd = [FFMPEG, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(a.fps), "-i", "-"]
    if a.start > 0:
        cmd += ["-ss", f"{a.start:.3f}"]
    cmd += ["-i", str(AUDIO), "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-t", f"{dur:.3f}",
            "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    n0 = int(round(a.start * a.fps)); n1 = int(math.ceil(a.end * a.fps))
    t0 = time.time()
    for n in range(n0, n1):
        t = n / a.fps
        if t >= a.end:
            break
        img = base.copy()
        sec = bisect.bisect_right(SECTION_STARTS, t) - 1
        img.paste(top_layers[min(7, max(0, sec))], (0, 0), top_layers[min(7, max(0, sec))])
        idx = max(0, bisect.bisect_right(starts, t) - 1)
        sc = screens[idx]
        d = ImageDraw.Draw(img)
        if sc["type"] == "statement":
            if SHOW_HEADLINES:
                local = t - sc["s"]
                alpha = min(1.0, max(0.0, local / 0.18))
                slide = int((1 - alpha) * 26)
                paste_layer(img, sc["_layer"], (0, sc["_top"] + slide), alpha)
        else:
            local = t - sc["s"]
            DATA_FUNCS[sc["type"]](img, d, local, t)
        draw_news_overlay(img, t, news)
        d = ImageDraw.Draw(img)
        d.line([(84, 1452), (996, 1452)], fill=LINE, width=2)
        draw_subtitle(d, cues, t)
        img.paste(bottom_strip, (0, 1700), bottom_strip)
        d = ImageDraw.Draw(img)
        d.line([(84, 1822), (84 + int(912 * min(1.0, t / DUR)), 1822)], fill=ACCENT, width=4)
        try:
            proc.stdin.write(img.tobytes())
        except BrokenPipeError:
            break
        if (n - n0) % 500 == 0:
            el = time.time() - t0
            print(f"frame {n}/{n1} t={t:.1f}s elapsed={el:.1f}s", flush=True)
    proc.stdin.close()
    rc = proc.wait()
    print("done rc=", rc, "out=", out, "elapsed=", round(time.time() - t0, 1), flush=True)

if __name__ == "__main__":
    main()
