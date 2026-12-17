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
import fill_scenes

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

# ---------- 新旧时间轴映射 ----------
def build_time_warp(old_cues, new_cues, old_dur, new_dur):
    """把旧 SRT 时间映射到新 SRT 时间，用于复用原有画面卡点。

    新旧字幕按顺序一一对应（实际使用时文字必须一致）。画面事件一般落在
    字幕 cue 的起点/终点，因此按 cue 区间逐段线性映射；cue 之间的空隙和
    片尾同样映射到新时间轴。旧时间为 0 的事件保持 0，避免片头空白。
    """
    if len(old_cues) != len(new_cues):
        raise SystemExit(f"新旧字幕数量不一致: {len(old_cues)} vs {len(new_cues)}")
    for i, (o, n) in enumerate(zip(old_cues, new_cues), 1):
        if o["t"] != n["t"]:
            raise SystemExit(f"字幕第 {i} 条文字不一致，不能按序号映射")

    def warp(t):
        if t <= 0:
            return 0.0
        for i, (o, n) in enumerate(zip(old_cues, new_cues)):
            if o["s"] <= t <= o["e"]:
                return n["s"] + (t - o["s"]) / (o["e"] - o["s"]) * (n["e"] - n["s"])
            if i + 1 < len(old_cues):
                no = old_cues[i + 1]
                if o["e"] < t < no["s"]:
                    return n["e"] + (t - o["e"]) / (no["s"] - o["e"]) * (
                        new_cues[i + 1]["s"] - n["e"])
        if old_cues and t >= old_cues[-1]["e"]:
            os = old_cues[-1]["e"]
            ns = new_cues[-1]["e"]
            if old_dur > os:
                return ns + (t - os) / (old_dur - os) * (new_dur - ns)
        return min(max(t, 0.0), new_dur)
    return warp


def apply_visual_retime(warp, new_dur):
    """按新字幕时间重排不用 cue 序号直接驱动的旧画面卡点。"""
    global DUR, SECTION_STARTS
    DUR = new_dur
    SECTION_STARTS = [warp(t) for t in SECTION_STARTS[:-1]] + [DUR]
    for clip in NEWS_CLIPS:
        clip["start"] = warp(clip["start"])
        if clip.get("focus_at") is not None:
            clip["focus_at"] = warp(clip["focus_at"])
        clip["end"] = warp(clip["end"])
        for chip in clip.get("chips", []):
            chip["start"] = warp(chip["start"])
            chip["end"] = warp(chip["end"])
    for clip in PERSON_CLIPS:
        clip["start"] = warp(clip["start"])
        clip["end"] = warp(clip["end"])
    for i, (s, e) in enumerate(PERSON_TAG_RANGES):
        PERSON_TAG_RANGES[i] = (warp(s), warp(e))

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
    try:
        top_logo = Image.open(ENTITY_DIR / "logo_huawei.png").convert("RGBA")
        top_logo.thumbnail((54, 54), Image.LANCZOS)
    except Exception:
        top_logo = None
    for sec in range(8):
        layer = Image.new("RGBA", (W, 250), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.text((996, 84), "华为终端「明后年困难」", font=F_TOP, fill=MUTED + (255,), anchor="ra")
        if top_logo is not None:
            cap_w = d.textlength("华为终端「明后年困难」", font=F_TOP)
            layer.paste(top_logo, (int(996 - cap_w - top_logo.width - 14), 74), top_logo)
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
        if x0 == 84:
            paste_asset(img, "logo_harmonyos.png", cx, 660, 160, 36)
        else:
            paste_asset(img, "logo_huawei.png", cx, 656, 54, 54)
        d.text((cx, 700), label, font=F_LABEL, fill=MUTED, anchor="ma")
        d.text((cx, 880), val, font=font(MSYH_B, 88), fill=ACCENT, anchor="mm")
        d.text((cx, 1000), foot, font=F_NOTE, fill=(150, 163, 182), anchor="ma")
        p = ease((t - delay) / 1.1)
        w = int(170 * p)
        if w > 2:
            d.line([(cx - w, 1085), (cx + w, 1085)], fill=ACCENT, width=5)

def d_dram4x(img, d, t, ta):
    header(d, "集邦咨询 · 2026", "一般型 DRAM 合约价")
    paste_asset_right(img, "logo_trendforce.png", 996, 392, 168, 34)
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
    paste_asset_right(img, "logo_trendforce.png", 996, 392, 168, 34)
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
    paste_asset_right(img, "logo_skhynix.png", 996, 395, 92, 52)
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
ENTITY_DIR = OUT_DIR / "entities"
PEOPLE_DIR = OUT_DIR / "people"

# 新闻来源文字旁的标准媒体标识；只有在全部来源都有官方标识时才合成整条来源行。
SOURCE_LOGO_FILES = {
    "腾讯新闻": "source_tencent_news_icon.png",
    "中国电子报": "source_china_electronics_news_icon.png",
    "新京报": "source_bjnews.png",
    "证券时报": "source_stcn.png",
    "经济参考报": "source_jjckb.png",
    "界面新闻": "source_jiemian.png",
    "财联社": "source_cls.png",
    "经济日报": "source_economic_daily.png",
    "澎湃号": "source_thepaper.png",
    "天津广播": "source_tianjin_radio.png",
    "网易": "source_netease.png",
}


_asset_cache = {}


def asset_image(filename):
    if filename not in _asset_cache:
        _asset_cache[filename] = Image.open(ENTITY_DIR / filename).convert("RGBA")
    return _asset_cache[filename]


def paste_asset(base, filename, cx, cy, max_w, max_h):
    img = asset_image(filename)
    w, h = img.size
    k = min(max_w / w, max_h / h)
    nw, nh = max(1, int(round(w * k))), max(1, int(round(h * k)))
    img = img.resize((nw, nh), Image.LANCZOS)
    base.paste(img, (int(round(cx - nw / 2)), int(round(cy - nh / 2))), img)


def paste_asset_right(base, filename, right, cy, max_w, max_h):
    img = asset_image(filename)
    w, h = img.size
    k = min(max_w / w, max_h / h)
    nw, nh = max(1, int(round(w * k))), max(1, int(round(h * k)))
    img = img.resize((nw, nh), Image.LANCZOS)
    base.paste(img, (int(round(right - nw)), int(round(cy - nh / 2))), img)

# 所有坐标都是原截图上的像素坐标
# whole: 整图裁切；focus: 聚焦区域；boxes: 高亮框；focus_at=None 时只显示整图
NEWS_CLIPS = [
    {"file": "01_news.qq.com.png",
     "crop": (230, 140, 1180, 4800), "whole": (230, 140, 1180, 600),
     "source": "腾讯新闻 · 中国电子报", "start": 39.027, "focus_at": 46.085, "end": 65.411,
     "person_tag": True,
     "chips": [
         {"start": 39.027, "end": 46.085, "logo": "logo_xinsheng.png", "text": "心声社区"},
         {"start": 46.085, "end": 65.411, "logo": "logo_harmonyos.png", "text": "鸿蒙"},
     ],
     "focus": (260, 2300, 1180, 2670),
     "boxes": [(690, 2155, 1160, 2200), (275, 2215, 880, 2255)]},
    {"file": "02_news.qq.com.png",
     "crop": (230, 140, 1150, 4800), "whole": (230, 140, 1150, 600),
     "source": "腾讯新闻 · 新京报", "start": 65.411, "focus_at": 68.532, "end": 72.019,
     "person_tag": True,
     "focus": (240, 1330, 1150, 1750),
     "boxes": [(260, 1480, 1120, 1545), (260, 1540, 1000, 1605)]},
    {"file": "01_news.qq.com.png",
     "crop": (230, 140, 1180, 4800), "whole": (230, 140, 1180, 600),
     "source": "腾讯新闻 · 中国电子报", "start": 72.019, "focus_at": None, "end": 75.690},
    {"file": "03_stcn.com.png",
     "crop": (20, 230, 1820, 4800), "whole": (20, 230, 1820, 450),
     "source": "证券时报 · 经济参考报", "start": 88.847, "focus_at": 92.065, "end": 95.641,
     "chips": [{"start": 88.847, "end": 95.641, "logo": "logo_trendforce.png", "text": "集邦咨询"}],
     "focus": (20, 580, 1820, 1000),
     "boxes": [(1115, 715, 1480, 780), (1480, 715, 1775, 775), (25, 790, 240, 850)]},
    {"file": "04_news.qq.com.png",
     "crop": (230, 140, 1150, 4800), "whole": (230, 140, 1150, 520),
     "source": "腾讯新闻 · 中国电子报", "start": 106.343, "focus_at": 107.0, "end": 110.625,
     "focus": (230, 2520, 1150, 3070),
     "boxes": [(260, 2560, 1100, 3010)]},
    {"file": "03_stcn.com.png",
     "crop": (20, 230, 1820, 4800), "whole": (20, 230, 1820, 450),
     "source": "证券时报 · 经济参考报", "start": 117.791, "focus_at": 119.574, "end": 123.362,
     "focus": (20, 580, 1820, 1000),
     "boxes": [(1160, 790, 1490, 850), (1495, 790, 1775, 850), (25, 866, 160, 925)]},
    {"file": "09_m.thepaper.cn_tall.png",
     "crop": (250, 520, 1900, 8400), "whole": (250, 520, 1900, 1200),
     "source": "澎湃号 · 天津广播", "start": 133.367, "focus_at": 134.951, "end": 152.907,
     "focus": (250, 6880, 1900, 7830),
     "boxes": [(385, 6945, 1710, 7068), (385, 7082, 640, 7205)]},
    {"file": "05_stcn.com.png",
     "crop": (20, 230, 1820, 4800), "whole": (20, 230, 1820, 450),
     "source": "证券时报", "start": 153.071, "focus_at": 154.947, "end": 158.073,
     "chips": [{"start": 153.071, "end": 158.073, "logo": "logo_goldmansachs.png", "text": "高盛"}],
     "focus": (20, 2670, 1820, 3050),
     "boxes": [(360, 2825, 700, 2888), (1370, 2825, 1775, 2888), (25, 2900, 95, 2965)]},
    {"file": "08_view.inews.qq.com.png",
     "crop": (180, 220, 1400, 4800), "whole": (180, 220, 1400, 480),
     "source": "腾讯新闻 · 经济日报", "start": 158.073, "focus_at": 161.408, "end": 169.871,
     "focus": (200, 3960, 1400, 4720),
     "boxes": [(885, 4262, 1355, 4312), (630, 4322, 1255, 4372)]},
    {"file": "07_www.163.com.png",
     "crop": (50, 650, 1800, 4800), "whole": (50, 650, 1800, 980),
     "source": "网易 · 财联社", "start": 281.320, "focus_at": 282.376, "end": 289.978,
     "focus": (300, 1000, 1800, 1760),
     "boxes": [(1545, 1088, 1785, 1150), (430, 1156, 480, 1215), (575, 1563, 1220, 1625)]},
    {"file": "04_news.qq.com.png",
     "crop": (230, 140, 1150, 4800), "whole": (230, 140, 1150, 520),
     "source": "腾讯新闻 · 中国电子报", "start": 308.731, "focus_at": 311.552, "end": 314.775,
     "focus": (230, 140, 1150, 900),
     "boxes": [(790, 175, 1040, 280), (250, 287, 555, 392)]},
    {"file": "06_www.163.com.png",
     "crop": (50, 650, 1800, 4800), "whole": (50, 650, 1800, 980),
     "source": "网易 · 界面新闻", "start": 346.643, "focus_at": 349.707, "end": 353.792,
     "chips": [{"start": 346.643, "end": 353.792, "logo": "logo_skhynix.png", "text": "SK海力士"}],
     "focus": (300, 1000, 1800, 1490),
     "boxes": [(505, 1160, 745, 1210), (1270, 1160, 1640, 1210), (1175, 1228, 1755, 1280)]},
]


def _news_banner(src, rect, target_w):
    x0, y0, x1, y1 = rect
    sub = src.crop((x0, y0, x1, y1))
    h = max(1, int(round(sub.height * target_w / sub.width)))
    return sub.resize((target_w, h), Image.LANCZOS)

def _news_contain(src, rect, vw, vh):
    x0, y0, x1, y1 = rect
    sub = src.crop((x0, y0, x1, y1))
    sw, sh = sub.size
    s = min(vw / sw, vh / sh)
    nw, nh = max(1, int(round(sw * s))), max(1, int(round(sh * s)))
    sub = sub.resize((nw, nh), Image.LANCZOS)
    view = Image.new("RGB", (vw, vh), (10, 14, 22))
    view.paste(sub, ((vw - nw) // 2, (vh - nh) // 2))
    return view

def _news_zoom(img, s):
    if s <= 1.0001:
        return img
    w, h = img.size
    cw, ch = int(w / s), int(h / s)
    x0, y0 = (w - cw) // 2, (h - ch) // 2
    return img.crop((x0, y0, x0 + cw, y0 + ch)).resize((w, h), Image.LANCZOS)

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
    person_chip = None
    for spec in NEWS_CLIPS:
        p = OUT_DIR / "news" / spec["file"]
        if not p.exists():
            print("MISSING NEWS IMAGE:", p)
            continue
        src = Image.open(p).convert("RGB")
        crop = spec["crop"]
        art = src.crop(crop)
        # 整图阶段：只展示绿框标题+来源；底图已经裁到红框文章列
        wr = (spec["whole"][0] - crop[0], spec["whole"][1] - crop[1],
              spec["whole"][2] - crop[0], spec["whole"][3] - crop[1])
        banner = _news_banner(art, wr, vw)
        banner_pos = (NEWS_VIEW[0], NEWS_VIEW[1] + (NEWS_VIEW[3] - banner.height) // 2)
        params_f = base_f = ann_f = None
        focus = spec.get("focus")
        if focus is not None:
            fr = (focus[0] - crop[0], focus[1] - crop[1], focus[2] - crop[0], focus[3] - crop[1])
            params_f = _news_fit(fr, vw, vh, art.height)
            base_f = _news_render(art, params_f, vw, vh)
            boxes = [(b[0] - crop[0], b[1] - crop[1], b[2] - crop[0], b[3] - crop[1])
                     for b in spec.get("boxes", [])]
            if boxes:
                ann_f = _news_annotate(base_f, params_f, boxes, vw, vh)
        source_img = _source_line(spec["source"])
        source_pos = None
        if source_img is not None:
            source_pos = (NEWS_VIEW[0] + vw - source_img.width, 222)
        if spec.get("person_tag"):
            hp = PEOPLE_DIR / "徐直军" / "徐直军_头像.png"
            if hp.exists():
                if person_chip is None:
                    person_chip = _make_chip(hp, "徐直军", person=True)
            else:
                print("MISSING PERSON HEADSHOT:", hp)
        chip_imgs = []
        for ch in spec.get("chips", []):
            lp = ENTITY_DIR / ch["logo"]
            if lp.exists():
                chip_imgs.append({**ch, "img": _make_chip(lp, ch["text"])})
            else:
                print("MISSING CHIP LOGO:", lp)
        clips.append({**spec, "banner": banner, "banner_rgba": banner.convert("RGBA"),
                      "banner_pos": banner_pos, "base_f": base_f, "ann_f": ann_f,
                      "focus_rgba": base_f.convert("RGBA") if base_f is not None else None,
                      "params_f": params_f, "source_img": source_img, "source_pos": source_pos,
                      "person_chip": person_chip if spec.get("person_tag") else None,
                      "chip_imgs": chip_imgs})
    return clips


def _source_line(source):
    """Return an RGBA source-label strip with official media marks, or None."""
    parts = [p.strip() for p in source.split(" · ")]
    if not parts or any(p not in SOURCE_LOGO_FILES for p in parts):
        return None
    probe = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    sep = " · "
    sep_w = probe.textlength(sep, font=F_NOTE)
    logos, text_ws = [], []
    for p in parts:
        img = Image.open(ENTITY_DIR / SOURCE_LOGO_FILES[p]).convert("RGBA")
        bbox = img.getchannel("A").getbbox()
        if bbox:
            img = img.crop(bbox)
        if img.height != 30:
            img = img.resize((max(1, round(img.width * 30 / img.height)), 30), Image.LANCZOS)
        logos.append(img)
        text_ws.append(probe.textlength(p, font=F_NOTE))
    total_w = sum(logo.width + 7 + tw for logo, tw in zip(logos, text_ws)) + sep_w * (len(parts) - 1)
    strip = Image.new("RGBA", (max(1, int(round(total_w))), 36), (0, 0, 0, 0))
    ds = ImageDraw.Draw(strip)
    x = 0
    for i, (p, logo, tw) in enumerate(zip(parts, logos, text_ws)):
        strip.paste(logo, (int(round(x)), 3), logo)
        x += logo.width + 7
        ds.text((int(round(x)), 18), p, font=F_NOTE, fill=MUTED, anchor="lm")
        x += tw
        if i < len(parts) - 1:
            ds.text((int(round(x)), 18), sep, font=F_NOTE, fill=DIM, anchor="lm")
            x += sep_w
    return strip


CHIP_FONT = font(MSYH_R, 22)
CHIP_BOLD = font(MSYH_B, 22)
_chip_cache = {}


def _make_chip(logo_path, label, person=False, height=34):
    key = (str(logo_path), label, person, height)
    if key in _chip_cache:
        return _chip_cache[key]
    pad = 10
    logo_h = 24
    logo = Image.open(logo_path).convert("RGBA")
    bbox = logo.getchannel("A").getbbox()
    if bbox:
        logo = logo.crop(bbox)
    k = min(100 / logo.width, logo_h / logo.height)
    logo = logo.resize((max(1, int(round(logo.width * k))),
                        max(1, int(round(logo.height * k)))), Image.LANCZOS)
    probe = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    tw = probe.textlength(label, font=CHIP_BOLD)
    width = int(round(pad * 2 + logo.width + (6 if label else 0) + tw))
    chip = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    dc = ImageDraw.Draw(chip)
    dc.rounded_rectangle([0, 0, width - 1, height - 1], radius=height // 2,
                         fill=(13, 20, 33, 242),
                         outline=(255, 200, 87, 235) if person else (46, 60, 84, 255), width=2)
    ly = (height - logo.height) // 2
    chip.paste(logo, (pad, ly), logo)
    if label:
        dc.text((pad + logo.width + 6, height / 2), label, font=CHIP_BOLD, fill=WHITE, anchor="lm")
    _chip_cache[key] = chip
    return chip


def _news_source_end(clip, vw):
    if clip.get("source_img") is not None:
        return clip["source_pos"][0]
    return NEWS_VIEW[0] + vw


def _draw_news_tag(img, t, clip, vx, vw):
    x = vx + 170
    y = 220
    if clip.get("person_chip") is not None:
        paste_layer(img, clip["person_chip"], (x, y), 1.0)
        x += clip["person_chip"].width + 8
    active_chip = None
    for chip in clip.get("chip_imgs", []):
        if chip["start"] <= t < chip["end"]:
            active_chip = chip
            break
    if active_chip is not None:
        if x + active_chip["img"].width > _news_source_end(clip, vw) - 12:
            print("WARN news chip overflow:", clip["source"], active_chip["text"])
        paste_layer(img, active_chip["img"], (x, y), 1.0)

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
        paste_layer(img, clip["banner_rgba"], clip["banner_pos"], alpha)
    else:
        dt = t - fa
        if dt < NEWS_TRANS:
            k = ease(dt / NEWS_TRANS)
            paste_layer(img, clip["banner_rgba"], clip["banner_pos"], 1.0 - k)
            paste_layer(img, clip["focus_rgba"], (vx, vy), k)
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
    if clip.get("source_img") is not None:
        paste_layer(img, clip["source_img"], clip["source_pos"], 1.0)
    else:
        d.text((vx + vw, 228), clip["source"], font=F_NOTE, fill=MUTED, anchor="ra")
    _draw_news_tag(img, t, clip, vx, vw)


# ---------- 关键人物讲话画面 ----------
PERSON_PHOTO = (60, 300, 960, 640)
PERSON_CAPTION = (60, 960, 960, 428)

PERSON_CLIPS = [
    {
        "start": 0.0,
        "end": 18.680,
        "name": "徐直军",
        "role": "华为轮值董事长",
        "quote": "明后年，华为终端，可能遇到暂时困难。",
        "speech": "2026.12.12｜2026 全球核心供应伙伴大会致辞",
        "note": "照片为公开活动资料图，非本次大会现场",
        "shots": [
            {"file": "people/徐直军/徐直军_2022世界互联网大会.jpg",
             "label": "资料图 · 2022 世界互联网大会"},
            {"file": "people/徐直军/徐直军_2024华为分析师大会.jpg",
             "label": "资料图 · 2024 华为分析师大会"},
            {"file": "people/徐直军/徐直军_2025华为全联接大会.jpg",
             "label": "资料图 · 2025 华为全联接大会"},
        ],
    },
    {
        "start": 235.657,
        "end": 242.410,
        "name": "徐直军",
        "role": "华为轮值董事长",
        "quote": "主要短板还是供应不足。",
        "speech": "2026.12.12｜2026 全球核心供应伙伴大会致辞",
        "note": "照片为公开活动资料图，非本次大会现场",
        "shots": [
            {"file": "people/徐直军/徐直军_2021华为分析师大会.jpg",
             "label": "资料图 · 2021 华为分析师大会"},
            {"file": "people/徐直军/徐直军_2025华为全联接大会.jpg",
             "label": "资料图 · 2025 华为全联接大会"},
        ],
    },
    {
        "start": 428.507,
        "end": 436.571,
        "name": "徐直军",
        "role": "华为轮值董事长",
        "quote": "供应不足是主要短板。",
        "speech": "2026.12.12｜2026 全球核心供应伙伴大会致辞",
        "note": "照片为公开活动资料图，非本次大会现场",
        "shots": [
            {"file": "people/徐直军/徐直军_2022世界互联网大会.jpg",
             "label": "资料图 · 2022 世界互联网大会"},
            {"file": "people/徐直军/徐直军_2024华为分析师大会.jpg",
             "label": "资料图 · 2024 华为分析师大会"},
        ],
    },
]

# 没有整屏人物卡、但字幕在转述其原话时，在顶部显示人物标签。
PERSON_TAG_RANGES = [
    (18.684, 26.184),  # “他前脚刚说：鸿蒙终端破一亿台，今年营收有望过万亿”
]


def _photo_fit(path, size):
    im = Image.open(path).convert("RGB")
    sw, sh = im.size
    tw, th = size
    k = max(tw / sw, th / sh)
    nw, nh = max(1, round(sw * k)), max(1, round(sh * k))
    im = im.resize((nw, nh), Image.LANCZOS)
    x0, y0 = (nw - tw) // 2, (nh - th) // 2
    return im.crop((x0, y0, x0 + tw, y0 + th)).convert("RGBA")


def _person_caption(clip):
    w, h = PERSON_CAPTION[2], PERSON_CAPTION[3]
    cap = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(cap)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=24, fill=CARD + (255,),
                        outline=CARD_LINE + (255,), width=2)
    d.rectangle([28, 38, 36, 152], fill=ACCENT + (255,))
    d.text((58, 26), clip["name"], font=F_TITLE, fill=WHITE)
    d.text((58, 96), clip["role"], font=F_NOTE, fill=MUTED)
    # 公司标识和公司名同时出现
    hp = ENTITY_DIR / "logo_huawei.png"
    if hp.exists():
        logo = Image.open(hp).convert("RGBA")
        logo.thumbnail((64, 64), Image.LANCZOS)
        cap.paste(logo, (w - 86 - logo.width // 2, 30), logo)
        d.text((w - 86, 104), "华为", font=F_NOTE, fill=WHITE, anchor="ma")
    quote_font = font(MSYH_B, 38)
    d.text((58, 166), "“" + clip["quote"] + "”", font=quote_font, fill=WHITE)
    d.line([(58, 230), (w - 58, 230)], fill=LINE + (255,), width=2)
    d.text((58, 242), clip["speech"], font=F_NOTE, fill=ACCENT)
    d.text((58, 322), clip["note"], font=F_SMALL, fill=DIM)
    return cap


def person_setup():
    out = []
    for clip in PERSON_CLIPS:
        shots = []
        for s in clip["shots"]:
            p = OUT_DIR / s["file"]
            if not p.exists():
                print("MISSING PERSON IMAGE:", p)
                continue
            shots.append({**s, "photo": _photo_fit(p, (PERSON_PHOTO[2], PERSON_PHOTO[3]))})
        if not shots:
            continue
        out.append({**clip, "shots": shots, "caption": _person_caption(clip)})
    return out


def _person_at(t, clips):
    for c in clips:
        if c["start"] <= t < c["end"]:
            return c
    return None


def draw_person_overlay(img, t, clips):
    clip = _person_at(t, clips)
    if clip is None:
        return
    px, py, pw, ph = PERSON_PHOTO
    cx, cy, cw, ch = PERSON_CAPTION
    local = t - clip["start"]
    dur = clip["end"] - clip["start"]
    n = len(clip["shots"])
    slot = dur / n
    idx = min(n - 1, int(local / slot))
    shot = clip["shots"][idx]
    photo = shot["photo"]
    # 照片之间 0.4 秒交叉淡入淡出
    rem = slot - (local - idx * slot)
    if rem < 0.4 and idx + 1 < n:
        photo = Image.blend(photo, clip["shots"][idx + 1]["photo"], 1.0 - rem / 0.4)
    a = min(1.0, local / 0.35)
    paste_layer(img, photo, (px, py), a)
    paste_layer(img, clip["caption"], (cx, cy), a)
    d = ImageDraw.Draw(img)
    d.rectangle([px, 240, px + 12, 252], fill=ACCENT)
    d.text((px + 24, 226), "关键人物讲话", font=F_KICKER, fill=WHITE)
    d.text((px + pw, 228), shot["label"], font=F_NOTE, fill=MUTED, anchor="ra")

# ---------- 主渲染 ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--srt", default=str(SRT))
    ap.add_argument("--old-srt", default=str(SRT))
    ap.add_argument("--audio", default=str(AUDIO))
    ap.add_argument("--old-dur", type=float, default=DUR)
    ap.add_argument("--dur", type=float, default=None,
                    help="新时间轴时长；省略时沿用旧时长")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float, default=None)
    ap.add_argument("--out", default=str(OUT_DIR / "华为终端预警_v1.mp4"))
    ap.add_argument("--fps", type=int, default=FPS)
    a = ap.parse_args()

    old_cues = parse_srt(pathlib.Path(a.old_srt))
    cues = parse_srt(pathlib.Path(a.srt))
    new_dur = a.dur if a.dur is not None else a.old_dur
    warp = build_time_warp(old_cues, cues, a.old_dur, new_dur)
    if a.old_srt != a.srt or new_dur != a.old_dur:
        apply_visual_retime(warp, new_dur)
    else:
        globals()["DUR"] = new_dur
    if a.end is None:
        a.end = DUR

    screens = build_screens(cues)
    for s in screens:
        if s["type"] == "statement":
            prepare_statement(s)
    build_steps()
    base = build_background()
    top_layers = build_top_layers()
    bottom_strip = build_bottom_strip()
    news = news_setup()
    persons = person_setup()
    person_tag_img = None
    hp = PEOPLE_DIR / "徐直军" / "徐直军_头像.png"
    if hp.exists():
        person_tag_img = _make_chip(hp, "徐直军", person=True)
    fills = fill_scenes.build_fill_scenes()
    for fc in fills:
        fc["s"] = warp(fc["s"])
        fc["e"] = warp(fc["e"])
    starts = [s["s"] for s in screens]

    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    dur = a.end - a.start
    cmd = [FFMPEG, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(a.fps), "-i", "-"]
    if a.start > 0:
        cmd += ["-ss", f"{a.start:.3f}"]
    cmd += ["-i", str(a.audio), "-map", "0:v:0", "-map", "1:a:0",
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
        if sc["type"] == "statement":
            for fc in fills:
                if fc["s"] <= t < fc["e"]:
                    if _person_at(t, persons) is None:
                        local = t - fc["s"]
                        fa = min(1.0, local / 0.35, (fc["e"] - t) / 0.25)
                        if fa > 0:
                            paste_layer(img, fc["layer"], (0, 0), fa)
                    break
        draw_person_overlay(img, t, persons)
        draw_news_overlay(img, t, news)
        if person_tag_img is not None and any(s <= t < e for s, e in PERSON_TAG_RANGES):
            paste_layer(img, person_tag_img, (84, 220), 1.0)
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
